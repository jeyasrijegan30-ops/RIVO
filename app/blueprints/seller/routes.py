import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import render_template, redirect, url_for, flash, request, abort, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models import (
    User,
    SellerProfile,
    Product,
    ProductImage,
    ProductVariant,
    Category,
    Subcategory,
    Brand,
    Order,
    OrderItem,
    OrderTrackingEvent,
    Notification,
)
from app.blueprints.seller import seller_bp

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
COMMISSION_RATE = 0.10


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or uuid.uuid4().hex[:8]


def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _save_upload(file, subfolder: str) -> str | None:
    if not file or not getattr(file, "filename", None) or not _allowed_file(file.filename):
        return None
    try:
        from PIL import Image
        file.stream.seek(0)
        img = Image.open(file.stream)
        img.verify()
        file.stream.seek(0)
    except Exception:
        return None
    upload_dir = os.path.join(current_app.root_path, "static", "uploads", subfolder)
    os.makedirs(upload_dir, exist_ok=True)
    ext = file.filename.rsplit(".", 1)[1].lower()
    fname = f"{uuid.uuid4().hex}_{secure_filename(file.filename.rsplit('.', 1)[0])}.{ext}"
    file.save(os.path.join(upload_dir, fname))
    return f"uploads/{subfolder}/{fname}"


def seller_required(f):
    """Restrict access to approved sellers (or admins)."""
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role not in ("seller", "admin"):
            abort(403)
        if current_user.role == "seller":
            prof = current_user.seller_profile
            if not prof or prof.approval_status != "approved":
                flash("Your seller account is pending admin approval.", "error")
                return redirect(url_for("seller.login"))
        return f(*args, **kwargs)
    return decorated


@seller_bp.route("/portal")
def portal():
    if session.get("seller_user_id"):
        return redirect(url_for("seller.dashboard"))
    return render_template("seller/portal.html")


@seller_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        mobile = (request.form.get("mobile_number") or "").strip()
        password = request.form.get("password") or ""
        shop_name = (request.form.get("shop_name") or "").strip()
        shop_description = (request.form.get("shop_description") or "").strip()
        business_address = (request.form.get("business_address") or "").strip()
        pin_code = (request.form.get("pin_code") or "").strip()

        if not all([full_name, email, mobile, password, shop_name, business_address, pin_code]):
            flash("Please fill in all required fields.", "error")
            return render_template("seller/register.html"), 400
        if not re.match(r"^[6-9]\d{9}$", mobile):
            flash("Enter a valid 10-digit Indian mobile number.", "error")
            return render_template("seller/register.html"), 400
        if not re.match(r"^[1-9]\d{5}$", pin_code):
            flash("Enter a valid 6-digit Indian PIN code.", "error")
            return render_template("seller/register.html"), 400
        if current_user.is_authenticated and email == current_user.email.lower():
            if current_user.seller_profile:
                flash(f"Your seller application is already '{current_user.seller_profile.approval_status}'.", "info")
                return redirect(url_for("seller.portal"))
            user = current_user
            if len(password) >= 8:
                user.set_password(password)
        else:
            if len(password) < 8:
                flash("Password must be at least 8 characters.", "error")
                return render_template("seller/register.html"), 400
            if User.query.filter_by(email=email).first():
                flash("An account with this email already exists.", "error")
                return render_template("seller/register.html"), 409
            user = User(full_name=full_name, email=email, mobile_number=mobile, role="seller")
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

        logo_path = _save_upload(request.files.get("shop_logo"), "shops")
        profile = SellerProfile(
            user_id=user.id,
            shop_name=shop_name,
            shop_description=shop_description,
            shop_logo=logo_path,
            business_address=business_address,
            pin_code=pin_code,
            approval_status="pending",
        )
        db.session.add(profile)
        db.session.commit()
        flash("Seller registration submitted! Your account is pending admin approval.", "info")
        return redirect(url_for("seller.login"))

    return render_template("seller/register.html")


@seller_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET" and session.get("seller_user_id"):
        return redirect(url_for("seller.dashboard"))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()
        prof = user.seller_profile if user else None
        current_app.logger.info(
            "SELLER_LOGIN_DIAG | db=%s | email_received=%s | user_found=%s | user_id=%s | hash_present=%s | pw_valid=%s | approval_status=%s",
            db.engine.url.database,
            bool(email),
            user is not None,
            user.id if user else None,
            "YES" if (user and user.password_hash) else "NO",
            user.check_password(password) if user else False,
            prof.approval_status if prof else None,
        )
        if not user or not user.check_password(password) or (user.role not in ("seller", "admin") and not user.seller_profile):
            flash("Invalid seller credentials.", "error")
            return render_template("seller/login.html"), 401

        prof = user.seller_profile
        if user.role != "admin":
            status = prof.approval_status if prof else "pending"
            if status == "pending":
                flash("Your seller account is awaiting admin approval.", "error")
                return render_template("seller/login.html"), 403
            if status == "rejected":
                flash("Your seller application was rejected. Please contact support.", "error")
                return render_template("seller/login.html"), 403
            if user.role != "seller":
                user.role = "seller"
                db.session.commit()

        login_user(user)
        session["seller_user_id"] = user.id
        session["auth_portal"] = "seller"
        return redirect(url_for("seller.dashboard"))
    return render_template("seller/login.html")


@seller_bp.route("/logout")
def logout():
    session.pop("seller_user_id", None)
    if session.get("auth_portal") == "seller":
        session.pop("auth_portal", None)
    if not session.get("customer_user_id"):
        logout_user()
    flash("Signed out of Seller Portal.", "info")
    return redirect(url_for("seller.login"))


def _seller_order_items_query():
    return OrderItem.query.join(Product, OrderItem.product_id == Product.id).filter(Product.seller_id == current_user.id)


@seller_bp.route("/")
@seller_required
def dashboard():
    products = Product.query.filter_by(seller_id=current_user.id).all()
    total_products = len(products)
    active_products = sum(1 for p in products if p.is_active and p.approval_status == "approved")
    out_of_stock = sum(1 for p in products if p.stock_quantity == 0)
    low_stock = [p for p in products if 0 < p.stock_quantity < 5]

    seller_items = _seller_order_items_query().all()
    order_ids = {i.order_id for i in seller_items}
    orders = Order.query.filter(Order.id.in_(order_ids)).all() if order_ids else []
    total_orders = len(orders)
    pending_orders = sum(1 for o in orders if o.order_status in ("Order Placed", "Order Confirmed", "Processing", "Packed"))
    completed_orders = sum(1 for o in orders if o.order_status == "Delivered")

    completed_ids = {o.id for o in orders if o.order_status == "Delivered"}
    total_sales = sum(float(i.total_price) for i in seller_items if i.order_id in completed_ids)
    net_earnings = round(total_sales * (1 - COMMISSION_RATE), 2)

    notifications = []
    if out_of_stock:
        notifications.append(f"{out_of_stock} product(s) are out of stock.")
    if low_stock:
        notifications.append(f"{len(low_stock)} product(s) have low stock (< 5 units).")
    if pending_orders:
        notifications.append(f"You have {pending_orders} pending order(s) to fulfil.")

    return render_template(
        "seller/dashboard.html",
        total_products=total_products,
        active_products=active_products,
        out_of_stock=out_of_stock,
        total_orders=total_orders,
        pending_orders=pending_orders,
        completed_orders=completed_orders,
        total_sales=total_sales,
        net_earnings=net_earnings,
        notifications=notifications,
    )


@seller_bp.route("/shop", methods=["GET", "POST"])
@seller_required
def shop():
    prof = current_user.seller_profile
    if request.method == "POST" and prof:
        prof.shop_name = (request.form.get("shop_name") or prof.shop_name).strip()
        prof.shop_description = (request.form.get("shop_description") or "").strip()
        prof.business_address = (request.form.get("business_address") or prof.business_address).strip()
        prof.pin_code = (request.form.get("pin_code") or prof.pin_code).strip()
        current_user.mobile_number = (request.form.get("mobile_number") or current_user.mobile_number).strip()
        logo = _save_upload(request.files.get("shop_logo"), "shops")
        if logo:
            prof.shop_logo = logo
        db.session.commit()
        flash("Shop profile updated.", "info")
        return redirect(url_for("seller.shop"))
    return render_template("seller/shop.html", profile=prof)


@seller_bp.route("/products")
@seller_required
def products():
    prods = Product.query.filter_by(seller_id=current_user.id).order_by(Product.created_at.desc()).all()
    return render_template("seller/products.html", products=prods)


@seller_bp.route("/products/new", methods=["GET", "POST"])
@seller_required
def create_product():
    categories = Category.query.filter_by(is_active=True).order_by(Category.name.asc()).all()
    subcategories = Subcategory.query.filter_by(is_active=True).order_by(Subcategory.name.asc()).all()
    brands = Brand.query.filter_by(is_active=True).order_by(Brand.name.asc()).all()

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        sku = (request.form.get("sku") or "").strip() or f"SEL-{uuid.uuid4().hex[:6].upper()}"
        description = (request.form.get("description") or "").strip()
        specifications = (request.form.get("specifications") or "").strip()
        price = request.form.get("price", type=float)
        discounted_price = request.form.get("discounted_price", type=float)
        stock_quantity = request.form.get("stock_quantity", 0, type=int)
        category_id = request.form.get("category_id", type=int)
        subcategory_id = request.form.get("subcategory_id", type=int) or None
        brand_id = request.form.get("brand_id", type=int)

        if not name or price is None or not category_id or not brand_id:
            flash("Please fill in all required product fields.", "error")
            return render_template("seller/product_form.html", product=None, categories=categories, subcategories=subcategories, brands=brands), 400

        prod = Product(
            name=name,
            slug=f"{_slugify(name)}-{uuid.uuid4().hex[:4]}",
            sku=sku,
            description=description,
            specifications=specifications,
            price=price,
            discounted_price=discounted_price,
            stock_quantity=stock_quantity,
            category_id=category_id,
            subcategory_id=subcategory_id,
            brand_id=brand_id,
            seller_id=current_user.id,
            approval_status="pending",
            listing_source="pending",
            is_active=True,
        )
        db.session.add(prod)
        db.session.flush()

        for idx, f in enumerate(request.files.getlist("images")):
            path = _save_upload(f, "products")
            if path:
                db.session.add(ProductImage(product_id=prod.id, image_url=path, is_primary=(idx == 0), sort_order=idx))

        color = (request.form.get("variant_color") or "").strip()
        size = (request.form.get("variant_size") or "").strip()
        if color or size:
            db.session.add(ProductVariant(product_id=prod.id, color=color or "Default", size=size or "Standard", stock_quantity=stock_quantity))

        db.session.commit()
        flash(f"Product '{prod.name}' submitted for admin approval.", "info")
        return redirect(url_for("seller.products"))

    return render_template("seller/product_form.html", product=None, categories=categories, subcategories=subcategories, brands=brands)


@seller_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@seller_required
def edit_product(product_id: int):
    prod = db.session.get(Product, product_id)
    if not prod:
        abort(404)
    if prod.seller_id != current_user.id and current_user.role != "admin":
        abort(403)

    categories = Category.query.filter_by(is_active=True).order_by(Category.name.asc()).all()
    subcategories = Subcategory.query.filter_by(is_active=True).order_by(Subcategory.name.asc()).all()
    brands = Brand.query.filter_by(is_active=True).order_by(Brand.name.asc()).all()

    if request.method == "POST":
        prod.name = (request.form.get("name") or prod.name).strip()
        prod.description = (request.form.get("description") or prod.description).strip()
        prod.specifications = (request.form.get("specifications") or "").strip()
        prod.price = request.form.get("price", type=float) or prod.price
        prod.discounted_price = request.form.get("discounted_price", type=float)
        prod.stock_quantity = request.form.get("stock_quantity", 0, type=int)
        prod.category_id = request.form.get("category_id", type=int) or prod.category_id
        prod.subcategory_id = request.form.get("subcategory_id", type=int) or None
        prod.brand_id = request.form.get("brand_id", type=int) or prod.brand_id

        for idx, f in enumerate(request.files.getlist("images")):
            path = _save_upload(f, "products")
            if path:
                db.session.add(ProductImage(product_id=prod.id, image_url=path, is_primary=(len(prod.images) == 0 and idx == 0), sort_order=len(prod.images) + idx))

        db.session.commit()
        flash("Product updated.", "info")
        return redirect(url_for("seller.products"))

    return render_template("seller/product_form.html", product=prod, categories=categories, subcategories=subcategories, brands=brands)


@seller_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@seller_required
def delete_product(product_id: int):
    prod = db.session.get(Product, product_id)
    if not prod:
        abort(404)
    if prod.seller_id != current_user.id and current_user.role != "admin":
        abort(403)
    db.session.delete(prod)
    db.session.commit()
    flash("Product deleted.", "info")
    return redirect(url_for("seller.products"))


@seller_bp.route("/inventory", methods=["GET", "POST"])
@seller_required
def inventory():
    if request.method == "POST":
        pid = request.form.get("product_id", type=int)
        qty = request.form.get("stock_quantity", type=int)
        prod = db.session.get(Product, pid)
        if not prod or (prod.seller_id != current_user.id and current_user.role != "admin"):
            abort(403)
        if qty is not None and qty >= 0:
            prod.stock_quantity = qty
            db.session.commit()
            flash(f"Updated stock for '{prod.name}' to {qty}.", "info")
        return redirect(url_for("seller.inventory"))

    prods = Product.query.filter_by(seller_id=current_user.id).order_by(Product.stock_quantity.asc()).all()
    return render_template("seller/inventory.html", products=prods)


@seller_bp.route("/orders")
@seller_required
def orders():
    seller_items = _seller_order_items_query().all()
    order_ids = {i.order_id for i in seller_items}
    orders_list = Order.query.filter(Order.id.in_(order_ids)).order_by(Order.created_at.desc()).all() if order_ids else []
    return render_template("seller/orders.html", orders=orders_list)


@seller_bp.route("/orders/<order_number>", methods=["GET", "POST"])
@seller_required
def order_detail(order_number: str):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    seller_items = [i for i in order.items if i.product and i.product.seller_id == current_user.id]
    if not seller_items and current_user.role != "admin":
        abort(403)

    if request.method == "POST":
        new_status = request.form.get("order_status")
        courier = (request.form.get("courier_partner") or order.courier_partner).strip()
        if new_status in ("Order Confirmed", "Processing", "Packed", "Shipped", "Out for Delivery", "Delivered"):
            if new_status != order.order_status or courier != order.courier_partner:
                prev_status = order.order_status
                order.order_status = new_status
                order.courier_partner = courier
                if new_status != prev_status:
                    db.session.add(
                        OrderTrackingEvent(
                            order_id=order.id,
                            status=new_status,
                            location=current_user.seller_profile.shop_name if current_user.seller_profile else "Seller Hub",
                            description=f"Status changed from {prev_status} to {new_status} via {courier}.",
                        )
                    )
                    notif_title = f"Order {order.order_number}: {new_status}"
                    if not Notification.query.filter_by(user_id=order.user_id, portal="customer", title=notif_title).first():
                        db.session.add(Notification(
                            user_id=order.user_id,
                            portal="customer",
                            title=notif_title,
                            message=f"Your order status has been updated to {new_status}.",
                            link=url_for("main.track_order", order_number=order.order_number),
                        ))
                db.session.commit()
                flash(f"Order {order.order_number} updated to '{new_status}'.", "info")
        return redirect(url_for("seller.order_detail", order_number=order.order_number))

    return render_template("seller/order_detail.html", order=order, seller_items=seller_items)


@seller_bp.route("/sales")
@seller_required
def sales():
    seller_items = _seller_order_items_query().all()
    order_ids = {i.order_id for i in seller_items}
    delivered_orders = {
        o.id: o for o in (Order.query.filter(Order.id.in_(order_ids), Order.order_status == "Delivered").all() if order_ids else [])
    }
    now = datetime.now(timezone.utc)
    daily = weekly = monthly = 0.0
    units_sold = 0
    by_product = {}

    for item in seller_items:
        o = delivered_orders.get(item.order_id)
        if not o:
            continue
        amt = float(item.total_price)
        units_sold += item.quantity
        by_product[item.product_name] = by_product.get(item.product_name, 0.0) + amt
        created = o.created_at.replace(tzinfo=timezone.utc) if o.created_at.tzinfo is None else o.created_at
        if created >= now - timedelta(days=1):
            daily += amt
        if created >= now - timedelta(days=7):
            weekly += amt
        if created >= now - timedelta(days=30):
            monthly += amt

    gross = sum(by_product.values())
    commission = round(gross * COMMISSION_RATE, 2)
    net = round(gross - commission, 2)
    return render_template(
        "seller/sales.html",
        daily=daily,
        weekly=weekly,
        monthly=monthly,
        units_sold=units_sold,
        gross=gross,
        commission=commission,
        net=net,
        by_product=by_product,
    )


@seller_bp.route("/returns")
@seller_required
def returns():
    seller_items = _seller_order_items_query().all()
    order_ids = {i.order_id for i in seller_items}
    return_orders = (
        Order.query.filter(Order.id.in_(order_ids), Order.return_status.isnot(None))
        .order_by(Order.return_requested_at.desc())
        .all()
        if order_ids
        else []
    )
    return render_template("seller/returns.html", orders=return_orders)


@seller_bp.route("/returns/<order_number>/approve", methods=["POST"])
@seller_required
def approve_return(order_number: str):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    seller_items = [i for i in order.items if i.product and i.product.seller_id == current_user.id]
    if not seller_items and current_user.role != "admin":
        abort(403)
    order.return_status = "Return Approved"
    if order.payment_method in ("UPI_DEMO", "CARD_DEMO", "NETBANKING_DEMO", "DEMO_ONLINE"):
        order.refund_status = "Simulated Refund Approved by Seller (Demo Mode)"
    db.session.add(
        OrderTrackingEvent(
            order_id=order.id,
            status="Return Approved",
            location=current_user.seller_profile.shop_name if current_user.seller_profile else "Seller",
            description="Seller approved the return request.",
        )
    )
    db.session.add(Notification(
        user_id=order.user_id,
        portal="customer",
        title=f"Return Approved: {order.order_number}",
        message="Your return request has been approved by the seller.",
        link=url_for("main.order_detail", order_number=order.order_number),
    ))
    db.session.commit()
    flash(f"Return approved for {order.order_number}.", "info")
    return redirect(url_for("seller.returns"))


@seller_bp.route("/returns/<order_number>/reject", methods=["POST"])
@seller_required
def reject_return(order_number: str):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    seller_items = [i for i in order.items if i.product and i.product.seller_id == current_user.id]
    if not seller_items and current_user.role != "admin":
        abort(403)
    reason = (request.form.get("reason") or "Does not meet return policy.").strip()
    order.return_status = f"Return Rejected: {reason}"
    db.session.add(
        OrderTrackingEvent(
            order_id=order.id,
            status="Return Rejected",
            location=current_user.seller_profile.shop_name if current_user.seller_profile else "Seller",
            description=f"Seller rejected return. Reason: {reason}",
        )
    )
    db.session.add(Notification(
        user_id=order.user_id,
        portal="customer",
        title=f"Return Rejected: {order.order_number}",
        message=f"Your return request was rejected. Reason: {reason}",
        link=url_for("main.order_detail", order_number=order.order_number),
    ))
    db.session.commit()
    flash(f"Return rejected for {order.order_number}.", "info")
    return redirect(url_for("seller.returns"))

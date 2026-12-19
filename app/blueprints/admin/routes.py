import os
import re
import uuid
from functools import wraps
from flask import render_template, redirect, url_for, flash, request, abort, current_app
from flask_login import login_required, login_user, logout_user, current_user
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models import Product, Category, Brand, ProductImage
from app.blueprints.admin import admin_bp

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def admin_required(f):
    """Restrict access to authenticated users with the 'admin' role."""
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or uuid.uuid4().hex[:8]


def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _save_product_images(product: Product, files) -> None:
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    has_primary = any(img.is_primary for img in product.images)
    next_order = len(product.images)

    for file in files:
        if file and file.filename and _allowed_file(file.filename):
            ext = file.filename.rsplit(".", 1)[1].lower()
            unique_name = f"{uuid.uuid4().hex}_{secure_filename(file.filename.rsplit('.', 1)[0])}.{ext}"
            file.save(os.path.join(upload_dir, unique_name))
            img = ProductImage(
                product_id=product.id,
                image_url=f"uploads/products/{unique_name}",
                is_primary=not has_primary,
                sort_order=next_order,
            )
            db.session.add(img)
            has_primary = True
            next_order += 1


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email, role="admin").first()
        if not user or not user.check_password(password):
            flash("Invalid administrator credentials.", "error")
            return render_template("admin/login.html"), 401
        login_user(user)
        from flask import session
        session["auth_portal"] = "admin"
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/login.html")


@admin_bp.route("/logout")
@login_required
def logout():
    from flask import session
    session.pop("auth_portal", None)
    logout_user()
    flash("Signed out of Admin Portal.", "info")
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@admin_required
def dashboard():
    from sqlalchemy import func
    from app.models import Order

    total_revenue = db.session.query(func.coalesce(func.sum(Order.total_amount), 0)).filter(Order.order_status != "Cancelled").scalar() or 0
    total_orders = Order.query.count()
    total_customers = User.query.filter_by(role="customer").count()
    total_sellers = SellerProfile.query.count()
    pending_sellers = SellerProfile.query.filter_by(approval_status="pending").count()
    total_products = Product.query.count()
    pending_products = Product.query.filter_by(approval_status="pending").count()
    cancelled_orders = Order.query.filter_by(order_status="Cancelled").count()
    pending_returns = Order.query.filter_by(return_status="Return Requested").count()

    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    recent_customers = User.query.filter_by(role="customer").order_by(User.created_at.desc()).limit(5).all()
    recent_sellers = SellerProfile.query.order_by(SellerProfile.created_at.desc()).limit(5).all()
    low_stock_products = Product.query.filter(Product.stock_quantity < 5).order_by(Product.stock_quantity.asc()).limit(6).all()

    return render_template(
        "admin/dashboard.html",
        total_revenue=float(total_revenue),
        total_orders=total_orders,
        total_customers=total_customers,
        total_sellers=total_sellers,
        pending_sellers=pending_sellers,
        total_products=total_products,
        pending_products=pending_products,
        cancelled_orders=cancelled_orders,
        pending_returns=pending_returns,
        recent_orders=recent_orders,
        recent_customers=recent_customers,
        recent_sellers=recent_sellers,
        low_stock_products=low_stock_products,
    )


@admin_bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def create_product():
    categories = Category.query.filter_by(is_active=True).order_by(Category.name.asc()).all()
    brands = Brand.query.filter_by(is_active=True).order_by(Brand.name.asc()).all()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        sku = request.form.get("sku", "").strip()
        description = request.form.get("description", "").strip()
        specifications = request.form.get("specifications", "").strip()
        price = request.form.get("price", type=float)
        discounted_price = request.form.get("discounted_price", type=float)
        stock_quantity = request.form.get("stock_quantity", 0, type=int)
        category_id = request.form.get("category_id", type=int)
        brand_id = request.form.get("brand_id", type=int)
        is_active = request.form.get("is_active") == "on"

        if not name or not sku or price is None or not category_id or not brand_id:
            flash("Please fill in all required product fields.", "info")
            return render_template("admin/product_form.html", product=None, categories=categories, brands=brands)

        slug = _slugify(name)
        if Product.query.filter_by(slug=slug).first():
            slug = f"{slug}-{uuid.uuid4().hex[:4]}"

        product = Product(
            name=name,
            slug=slug,
            sku=sku,
            description=description,
            specifications=specifications,
            price=price,
            discounted_price=discounted_price,
            stock_quantity=stock_quantity,
            category_id=category_id,
            brand_id=brand_id,
            is_active=is_active,
        )
        db.session.add(product)
        db.session.flush()

        _save_product_images(product, request.files.getlist("images"))
        db.session.commit()
        flash(f"Product '{product.name}' created successfully.", "info")
        return redirect(url_for("admin.dashboard"))

    return render_template("admin/product_form.html", product=None, categories=categories, brands=brands)


@admin_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    if product.seller_id == 20 and product.listing_source is None:
        flash("Legacy seller ID 20 products are protected from modification.", "error")
        return redirect(url_for("admin.manage_products")), 403

    categories = Category.query.order_by(Category.name.asc()).all()
    brands = Brand.query.order_by(Brand.name.asc()).all()

    if request.method == "POST":
        product.name = request.form.get("name", product.name).strip()
        product.sku = request.form.get("sku", product.sku).strip()
        product.description = request.form.get("description", product.description).strip()
        product.specifications = request.form.get("specifications", "").strip()
        product.price = request.form.get("price", type=float) or product.price
        product.discounted_price = request.form.get("discounted_price", type=float)
        product.stock_quantity = request.form.get("stock_quantity", 0, type=int)
        product.category_id = request.form.get("category_id", type=int) or product.category_id
        product.brand_id = request.form.get("brand_id", type=int) or product.brand_id
        product.is_active = request.form.get("is_active") == "on"

        _save_product_images(product, request.files.getlist("images"))
        db.session.commit()
        flash(f"Product '{product.name}' updated.", "info")
        return redirect(url_for("admin.dashboard"))

    return render_template("admin/product_form.html", product=product, categories=categories, brands=brands)


@admin_bp.route("/products/<int:product_id>/stock", methods=["POST"])
@admin_required
def update_stock(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    if product.seller_id == 20 and product.listing_source is None:
        flash("Legacy seller ID 20 products are protected from modification.", "error")
        return redirect(url_for("admin.manage_products")), 403
    new_stock = request.form.get("stock_quantity", type=int)
    if new_stock is not None and new_stock >= 0:
        product.stock_quantity = new_stock
        db.session.commit()
        flash(f"Stock updated for '{product.name}'.", "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def delete_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    if product.seller_id == 20 and product.listing_source is None:
        flash("Legacy seller ID 20 products are protected from modification.", "error")
        return redirect(url_for("admin.manage_products")), 403
    db.session.delete(product)
    db.session.commit()
    flash(f"Product '{product.name}' deleted.", "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/products/import-csv", methods=["POST"])
@admin_required
def import_csv():
    import csv, io
    file = request.files.get("csv_file")
    if not file or not file.filename.endswith(".csv"):
        flash("Please upload a valid .csv file.", "error")
        return redirect(url_for("admin.dashboard"))
    stream = io.StringIO(file.stream.read().decode("utf-8"), newline=None)
    reader = csv.DictReader(stream)
    count = 0
    for row in reader:
        sku = (row.get("sku") or "").strip()
        name = (row.get("name") or "").strip()
        if not sku or not name or Product.query.filter_by(sku=sku).first():
            continue
        cat = Category.query.filter_by(slug=(row.get("category_slug") or "").strip()).first() or Category.query.first()
        brand = Brand.query.filter_by(slug=(row.get("brand_slug") or "").strip()).first() or Brand.query.first()
        if cat and brand:
            db.session.add(Product(
                name=name,
                slug=_slugify(f"{name}-{sku}"),
                sku=sku,
                description=(row.get("description") or name).strip(),
                price=float(row.get("price") or 999),
                discounted_price=float(row.get("discounted_price")) if row.get("discounted_price") else None,
                stock_quantity=int(row.get("stock_quantity") or 10),
                category_id=cat.id,
                brand_id=brand.id,
            ))
            count += 1
    db.session.commit()
    flash(f"Imported {count} products from CSV.", "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/catalog-meta", methods=["GET", "POST"])
@admin_required
def manage_categories_brands():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add_category":
            name = request.form.get("name", "").strip()
            icon = request.form.get("icon", "tag").strip() or "tag"
            if name and not Category.query.filter_by(name=name).first():
                db.session.add(Category(name=name, slug=_slugify(name), icon=icon))
                db.session.commit()
                flash(f"Category '{name}' added.", "info")
        elif action == "add_brand":
            name = request.form.get("name", "").strip()
            if name and not Brand.query.filter_by(name=name).first():
                db.session.add(Brand(name=name, slug=_slugify(name)))
                db.session.commit()
                flash(f"Brand '{name}' added.", "info")
        return redirect(url_for("admin.manage_categories_brands"))

    categories = Category.query.order_by(Category.name.asc()).all()
    brands = Brand.query.order_by(Brand.name.asc()).all()
    return render_template("admin/categories_brands.html", categories=categories, brands=brands)


# --- Admin Seller Management ---
from sqlalchemy import or_
from app.models import User, SellerProfile


@admin_bp.route("/sellers")
@admin_required
def manage_sellers():
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "all").strip().lower()

    query = SellerProfile.query.join(User, SellerProfile.user_id == User.id)
    if q:
        like_term = f"%{q}%"
        query = query.filter(
            or_(
                User.full_name.ilike(like_term),
                User.email.ilike(like_term),
                SellerProfile.shop_name.ilike(like_term),
            )
        )
    if status in ("pending", "approved", "rejected"):
        query = query.filter(SellerProfile.approval_status == status)

    sellers = query.order_by(SellerProfile.created_at.desc()).all()
    total_sellers = SellerProfile.query.count()
    pending_sellers = SellerProfile.query.filter_by(approval_status="pending").count()
    approved_sellers = SellerProfile.query.filter_by(approval_status="approved").count()
    rejected_sellers = SellerProfile.query.filter_by(approval_status="rejected").count()

    return render_template(
        "admin/sellers.html",
        sellers=sellers,
        q=q,
        status=status,
        total_sellers=total_sellers,
        pending_sellers=pending_sellers,
        approved_sellers=approved_sellers,
        rejected_sellers=rejected_sellers,
    )


@admin_bp.route("/sellers/<int:seller_id>")
@admin_required
def seller_detail(seller_id: int):
    seller = db.session.get(SellerProfile, seller_id)
    if not seller:
        abort(404)
    return render_template("admin/seller_detail.html", seller=seller)


@admin_bp.route("/sellers/<int:seller_id>/approve", methods=["POST"])
@admin_required
def approve_seller(seller_id: int):
    seller = db.session.get(SellerProfile, seller_id)
    if not seller:
        abort(404)
    seller.approval_status = "approved"
    seller.rejection_reason = None
    seller.user.role = "seller"
    db.session.commit()
    flash(f"Seller '{seller.shop_name}' has been approved.", "info")
    return redirect(url_for("admin.manage_sellers"))


@admin_bp.route("/sellers/<int:seller_id>/reject", methods=["POST"])
@admin_required
def reject_seller(seller_id: int):
    seller = db.session.get(SellerProfile, seller_id)
    if not seller:
        abort(404)
    reason = (request.form.get("reason") or "Application did not meet marketplace requirements.").strip()
    seller.approval_status = "rejected"
    seller.rejection_reason = reason
    db.session.commit()
    flash(f"Seller '{seller.shop_name}' has been rejected.", "info")
    return redirect(url_for("admin.manage_sellers"))


# --- Admin Products, Customers, Orders, Coupons, Banners & Reports ---
from app.models import Order, Coupon, Banner


@admin_bp.route("/products")
@admin_required
def manage_products():
    q = (request.args.get("q") or "").strip()
    source = (request.args.get("source") or "all").strip().lower()
    cat_id = request.args.get("category_id", type=int)

    query = Product.query
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%"))
    if source == "preview":
        query = query.filter((Product.listing_source.is_(None)) | (Product.listing_source == "preview"))
    elif source in ("pending", "verified", "rejected"):
        query = query.filter(Product.listing_source == source)
    if cat_id:
        query = query.filter(Product.category_id == cat_id)

    products = query.order_by(Product.created_at.desc()).limit(100).all()
    categories = Category.query.order_by(Category.name.asc()).all()
    return render_template("admin/products.html", products=products, categories=categories, q=q, source=source, cat_id=cat_id)


@admin_bp.route("/products/<int:product_id>/approve", methods=["POST"])
@admin_required
def approve_product(product_id: int):
    p = db.session.get(Product, product_id)
    if not p:
        abort(404)
    if p.seller_id == 20 and p.listing_source is None:
        flash("Legacy seller ID 20 products cannot be modified.", "error")
        return redirect(url_for("admin.manage_products")), 403
    if p.listing_source != "pending":
        flash("Only pending products can be approved.", "error")
        return redirect(url_for("admin.manage_products")), 400
    p.approval_status = "approved"
    p.listing_source = "verified"
    p.is_active = True
    db.session.commit()
    flash(f"Product '{p.name}' verified and approved.", "info")
    return redirect(url_for("admin.manage_products"))


@admin_bp.route("/products/<int:product_id>/reject", methods=["POST"])
@admin_required
def reject_product(product_id: int):
    p = db.session.get(Product, product_id)
    if not p:
        abort(404)
    if p.seller_id == 20 and p.listing_source is None:
        flash("Legacy seller ID 20 products cannot be modified.", "error")
        return redirect(url_for("admin.manage_products")), 403
    if p.listing_source != "pending":
        flash("Only pending products can be rejected.", "error")
        return redirect(url_for("admin.manage_products")), 400
    p.approval_status = "rejected"
    p.listing_source = "rejected"
    p.is_active = False
    db.session.commit()
    flash(f"Product '{p.name}' rejected.", "info")
    return redirect(url_for("admin.manage_products"))


@admin_bp.route("/sellers/<int:seller_id>/suspend", methods=["POST"])
@admin_required
def suspend_seller(seller_id: int):
    s = db.session.get(SellerProfile, seller_id)
    if not s:
        abort(404)
    s.user.is_active = not s.user.is_active
    db.session.commit()
    flash(f"Seller '{s.shop_name}' {'reactivated' if s.user.is_active else 'suspended'}.", "info")
    return redirect(url_for("admin.manage_sellers"))


@admin_bp.route("/customers")
@admin_required
def manage_customers():
    q = (request.args.get("q") or "").strip()
    query = User.query.filter_by(role="customer")
    if q:
        like_term = f"%{q}%"
        query = query.filter(or_(User.full_name.ilike(like_term), User.email.ilike(like_term)))
    customers = query.order_by(User.created_at.desc()).limit(100).all()
    return render_template("admin/customers.html", customers=customers, q=q)


@admin_bp.route("/customers/<int:user_id>/toggle-active", methods=["POST"])
@admin_required
def toggle_customer_active(user_id: int):
    u = db.session.get(User, user_id)
    if not u or u.role != "customer":
        abort(404)
    u.is_active = not u.is_active
    db.session.commit()
    flash(f"Customer '{u.full_name}' {'reactivated' if u.is_active else 'suspended'}.", "info")
    return redirect(url_for("admin.manage_customers"))


@admin_bp.route("/orders")
@admin_required
def manage_orders():
    status = (request.args.get("status") or "all").strip()
    query = Order.query
    if status != "all":
        query = query.filter(Order.order_status == status)
    orders = query.order_by(Order.created_at.desc()).limit(100).all()
    return render_template("admin/orders.html", orders=orders, status=status)


@admin_bp.route("/orders/<order_number>/refund", methods=["POST"])
@admin_required
def manage_refund(order_number: str):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    action = request.form.get("action")
    if action == "approve":
        order.refund_status = "Simulated Refund Approved (Demo Mode)"
    elif action == "reject":
        order.refund_status = "Refund Rejected by Admin"
    db.session.commit()
    flash(f"Refund status updated for {order.order_number}.", "info")
    return redirect(url_for("admin.manage_orders"))


@admin_bp.route("/coupons", methods=["GET", "POST"])
@admin_required
def manage_coupons():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "create":
            code = (request.form.get("code") or "").strip().upper()
            dtype = request.form.get("discount_type", "percent")
            dval = request.form.get("discount_value", type=float) or 10
            min_ord = request.form.get("min_order_amount", type=float) or 0
            limit = request.form.get("usage_limit", type=int)
            if code and not Coupon.query.filter_by(code=code).first():
                db.session.add(Coupon(code=code, discount_type=dtype, discount_value=dval, min_order_amount=min_ord, usage_limit=limit))
                db.session.commit()
                flash(f"Coupon '{code}' created.", "info")
        elif action == "toggle":
            cid = request.form.get("coupon_id", type=int)
            c = db.session.get(Coupon, cid)
            if c:
                c.is_active = not c.is_active
                db.session.commit()
        return redirect(url_for("admin.manage_coupons"))

    coupons = Coupon.query.order_by(Coupon.created_at.desc()).all()
    return render_template("admin/coupons.html", coupons=coupons)


@admin_bp.route("/banners", methods=["GET", "POST"])
@admin_required
def manage_banners():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "create":
            title = (request.form.get("title") or "").strip()
            desc = (request.form.get("description") or "").strip()
            target = (request.form.get("target_url") or "/products").strip()
            if title:
                db.session.add(Banner(title=title, description=desc, target_url=target))
                db.session.commit()
                flash(f"Banner '{title}' added.", "info")
        elif action == "delete":
            bid = request.form.get("banner_id", type=int)
            b = db.session.get(Banner, bid)
            if b:
                db.session.delete(b)
                db.session.commit()
        return redirect(url_for("admin.manage_banners"))

    banners = Banner.query.order_by(Banner.created_at.desc()).all()
    return render_template("admin/banners.html", banners=banners)


@admin_bp.route("/reports")
@admin_required
def reports():
    from sqlalchemy import func
    total_orders = Order.query.count()
    total_rev = db.session.query(func.coalesce(func.sum(Order.total_amount), 0)).filter(Order.order_status != "Cancelled").scalar() or 0
    cat_counts = db.session.query(Category.name, func.count(Product.id)).outerjoin(Product).group_by(Category.name).all()
    return render_template("admin/reports.html", total_orders=total_orders, total_rev=float(total_rev), cat_counts=cat_counts)


@admin_bp.route("/reports/export-csv")
@admin_required
def export_reports_csv():
    import csv, io
    from flask import Response
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Order Number", "Date", "Status", "Payment Status", "Total (INR)"])
    for o in Order.query.order_by(Order.created_at.desc()).all():
        writer.writerow([o.order_number, o.created_at.strftime("%Y-%m-%d"), o.order_status, o.payment_status, float(o.total_amount)])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=rivo_orders_report.csv"})


# --- Bulk Product Image Importer ---
import csv
import io
import json
import shutil
import zipfile
from PIL import Image
from flask import send_from_directory


def _staging_root() -> str:
    path = os.path.join(current_app.instance_path, "bulk_staging")
    os.makedirs(path, exist_ok=True)
    return path


def _backup_root() -> str:
    path = os.path.join(current_app.instance_path, "image_backups")
    os.makedirs(path, exist_ok=True)
    return path


@admin_bp.route("/bulk-image-import", methods=["GET", "POST"])
@admin_required
def bulk_image_import():
    batches = sorted(
        [f[:-5] for f in os.listdir(_backup_root()) if f.endswith(".json")],
        reverse=True,
    )
    if request.method == "GET":
        return render_template("admin/bulk_image_import.html", rows=None, batch_id=None, backups=batches)

    csv_file = request.files.get("csv_file")
    zip_file = request.files.get("zip_file")
    if not csv_file or not csv_file.filename.lower().endswith(".csv") or not zip_file or not zip_file.filename.lower().endswith(".zip"):
        flash("Please upload both a valid .csv mapping file and a .zip image archive.", "error")
        return render_template("admin/bulk_image_import.html", rows=None, batch_id=None, backups=batches), 400

    batch_id = uuid.uuid4().hex[:12]
    stage_dir = os.path.join(_staging_root(), batch_id)
    os.makedirs(stage_dir, exist_ok=True)

    extracted_files = {}
    try:
        with zipfile.ZipFile(zip_file.stream) as zf:
            infos = [i for i in zf.infolist() if not i.is_dir()]
            if len(infos) > 200:
                raise ValueError("ZIP archive exceeds maximum of 200 files.")
            total_size = 0
            for info in infos:
                if ".." in info.filename or info.filename.startswith("/") or "\\" in info.filename and ".." in info.filename:
                    continue
                base = os.path.basename(info.filename)
                if not base or not _allowed_file(base):
                    continue
                total_size += info.file_size
                if total_size > 50 * 1024 * 1024:
                    raise ValueError("ZIP archive uncompressed size exceeds 50 MB.")
                raw = zf.read(info)
                try:
                    im = Image.open(io.BytesIO(raw))
                    im.verify()
                except Exception:
                    continue
                safe_base = secure_filename(base)
                with open(os.path.join(stage_dir, safe_base), "wb") as out_f:
                    out_f.write(raw)
                extracted_files[base] = safe_base
    except Exception as exc:
        shutil.rmtree(stage_dir, ignore_errors=True)
        flash(f"ZIP error: {exc}", "error")
        return render_template("admin/bulk_image_import.html", rows=None, batch_id=None, backups=batches), 400

    stream = io.StringIO(csv_file.stream.read().decode("utf-8-sig"), newline=None)
    reader = csv.DictReader(stream)
    seen_skus = set()
    rows = []
    for r in reader:
        sku = (r.get("sku") or r.get("SKU") or "").strip()
        img_name = (r.get("image_filename") or "").strip()
        prod = Product.query.filter_by(sku=sku).first() if sku else None
        staged_name = extracted_files.get(img_name)

        if not sku:
            status = "Missing SKU"
            valid = False
        elif sku in seen_skus:
            status = "Duplicate SKU in CSV"
            valid = False
        elif not prod:
            status = "Unmatched SKU"
            valid = False
        elif not staged_name:
            status = "Missing or Invalid Image in ZIP"
            valid = False
        else:
            status = "Valid"
            valid = True
        seen_skus.add(sku)

        rows.append({
            "sku": sku,
            "image_filename": img_name,
            "staged_name": staged_name,
            "product": prod,
            "status": status,
            "valid": valid,
        })

    return render_template("admin/bulk_image_import.html", rows=rows, batch_id=batch_id, backups=batches)


@admin_bp.route("/bulk-image-import/preview/<batch_id>/<filename>")
@admin_required
def bulk_image_preview(batch_id: str, filename: str):
    safe_batch = secure_filename(batch_id)
    safe_file = secure_filename(filename)
    return send_from_directory(os.path.join(_staging_root(), safe_batch), safe_file)


@admin_bp.route("/bulk-image-import/apply", methods=["POST"])
@admin_required
def bulk_image_apply():
    batch_id = secure_filename(request.form.get("batch_id") or "")
    stage_dir = os.path.join(_staging_root(), batch_id)
    if not batch_id or not os.path.isdir(stage_dir):
        flash("Staging batch not found or already applied.", "error")
        return redirect(url_for("admin.bulk_image_import")), 400

    selected = request.form.getlist("selected_items")
    if not selected:
        flash("No products selected for replacement.", "info")
        return redirect(url_for("admin.bulk_image_import"))

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    backup_records = []
    applied = 0

    for entry in selected:
        sku, _, staged_name = entry.partition("::")
        prod = Product.query.filter_by(sku=sku).first()
        src = os.path.join(stage_dir, secure_filename(staged_name))
        if not prod or not os.path.isfile(src):
            continue

        primary_img = next((i for i in prod.images if i.is_primary), prod.images[0] if prod.images else None)
        old_url = primary_img.image_url if primary_img else None
        ext = staged_name.rsplit(".", 1)[1].lower()
        new_fname = f"{uuid.uuid4().hex}_{secure_filename(sku)}.{ext}"
        shutil.copy2(src, os.path.join(upload_dir, new_fname))
        new_url = f"uploads/products/{new_fname}"

        if primary_img:
            primary_img.image_url = new_url
        else:
            db.session.add(ProductImage(product_id=prod.id, image_url=new_url, is_primary=True, sort_order=0))

        backup_records.append({"product_id": prod.id, "sku": sku, "old_url": old_url, "new_url": new_url})
        applied += 1

    if backup_records:
        with open(os.path.join(_backup_root(), f"{batch_id}.json"), "w", encoding="utf-8") as bf:
            json.dump(backup_records, bf, indent=2)
    db.session.commit()
    shutil.rmtree(stage_dir, ignore_errors=True)
    flash(f"Successfully updated {applied} product primary image(s). Backup ID: {batch_id}", "info")
    return redirect(url_for("admin.bulk_image_import"))


@admin_bp.route("/bulk-image-import/rollback", methods=["POST"])
@admin_required
def bulk_image_rollback():
    batch_id = secure_filename(request.form.get("batch_id") or "")
    backup_path = os.path.join(_backup_root(), f"{batch_id}.json")
    if not os.path.isfile(backup_path):
        flash("Backup record not found.", "error")
        return redirect(url_for("admin.bulk_image_import")), 404

    with open(backup_path, "r", encoding="utf-8") as bf:
        records = json.load(bf)

    restored = 0
    for rec in records:
        prod = db.session.get(Product, rec["product_id"])
        if not prod:
            continue
        primary_img = next((i for i in prod.images if i.is_primary), prod.images[0] if prod.images else None)
        if primary_img and rec["old_url"]:
            primary_img.image_url = rec["old_url"]
            restored += 1
        elif primary_img and not rec["old_url"]:
            db.session.delete(primary_img)
            restored += 1
    db.session.commit()
    flash(f"Restored {restored} product image(s) from backup {batch_id}.", "info")
    return redirect(url_for("admin.bulk_image_import"))

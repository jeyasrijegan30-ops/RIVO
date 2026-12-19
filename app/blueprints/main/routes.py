from flask import render_template, request, jsonify, abort, redirect, url_for, flash
from flask_login import current_user
from sqlalchemy import or_, func
from app.extensions import db
from app.models import Product, Category, Subcategory, Brand, ProductReview
from app.blueprints.main import main_bp

PROMO_OFFERS = [
    {
        "tag": "LIMITED TIME",
        "title": "Up to 40% Off Mobiles & Electronics",
        "subtitle": "Verified sellers on headphones, smartwatches & accessories.",
        "cta": "Explore Electronics",
        "category_slug": "mobiles-and-electronics",
    },
    {
        "tag": "NEW ARRIVALS",
        "title": "Fresh Season Fashion & Footwear",
        "subtitle": "Curated everyday styles with free doorstep delivery.",
        "cta": "Shop Fashion",
        "category_slug": "fashion",
    },
]


CATEGORY_GROUPS = {
    "fashion": ["fashion", "mens-fashion", "womens-fashion", "kids-fashion"],
    "mobiles-and-electronics": ["mobiles-and-electronics", "mobiles", "mobiles-and-accessories", "electronics", "laptops-and-computers"],
    "mobiles": ["mobiles", "mobiles-and-accessories"],
    "home-and-kitchen": ["home-and-kitchen", "home-and-furniture", "kitchen-appliances"],
    "grocery": ["grocery", "grocery-and-food", "food-and-beverages"],
    "toys-and-sports": ["toys-and-sports", "toys-and-baby-products", "sports-and-fitness"],
    "watches": ["watches", "watches-and-accessories"],
}


def _apply_product_filters(query, args):
    """Apply search, category, brand, price, rating, availability, and sorting."""
    q = args.get("q", "").strip()
    cat_slug = args.get("category", "").strip()
    subcat_slug = args.get("subcategory", "").strip()
    brand_slug = args.get("brand", "").strip()
    min_price = args.get("min_price", "").strip()
    max_price = args.get("max_price", "").strip()
    min_rating = args.get("min_rating", "").strip()
    min_discount = args.get("min_discount", "").strip()
    in_stock = args.get("in_stock", "").strip()
    sort = args.get("sort", "popularity").strip()

    if q:
        tokens = [t.strip() for t in q.split() if t.strip()]
        query = query.outerjoin(Brand).outerjoin(Category).outerjoin(Subcategory)
        for token in tokens:
            variants = {token}
            if len(token) > 3 and token.lower().endswith("s"):
                variants.add(token[:-1])
            token_clauses = []
            for v in variants:
                like_term = f"%{v}%"
                token_clauses.extend([
                    Product.name.ilike(like_term),
                    Product.description.ilike(like_term),
                    Product.specifications.ilike(like_term),
                    Brand.name.ilike(like_term),
                    Category.name.ilike(like_term),
                    Subcategory.name.ilike(like_term),
                ])
            query = query.filter(or_(*token_clauses))

    if cat_slug:
        slugs = CATEGORY_GROUPS.get(cat_slug, [cat_slug])
        query = query.filter(Product.category.has(Category.slug.in_(slugs)))

    if subcat_slug:
        query = query.filter(Product.subcategory.has(Subcategory.slug == subcat_slug))

    if brand_slug:
        query = query.filter(Product.brand.has(Brand.slug == brand_slug))

    effective_price = func.coalesce(Product.discounted_price, Product.price)
    if min_price:
        try:
            query = query.filter(effective_price >= float(min_price))
        except ValueError:
            pass
    if max_price:
        try:
            query = query.filter(effective_price <= float(max_price))
        except ValueError:
            pass

    if min_rating:
        try:
            query = query.filter(Product.rating >= float(min_rating))
        except ValueError:
            pass

    if min_discount:
        try:
            pct = float(min_discount)
            query = query.filter(
                Product.discounted_price.isnot(None),
                Product.price > 0,
                ((Product.price - Product.discounted_price) * 100.0 / Product.price) >= pct,
            )
        except ValueError:
            pass

    if in_stock == "1":
        query = query.filter(Product.stock_quantity > 0)

    if sort == "price_asc":
        query = query.order_by(effective_price.asc())
    elif sort == "price_desc":
        query = query.order_by(effective_price.desc())
    elif sort == "newest":
        query = query.order_by(Product.created_at.desc())
    elif sort == "rating":
        query = query.order_by(Product.rating.desc(), Product.review_count.desc())
    elif sort == "discount":
        query = query.order_by(((Product.price - effective_price) / Product.price).desc())
    else:
        query = query.order_by(Product.popularity.desc(), Product.created_at.desc())

    return query


def _visible_products_query():
    return Product.query.filter(
        Product.is_active.is_(True),
        Product.approval_status == "approved",
    )


@main_bp.route("/")
def index():
    categories = Category.query.filter_by(is_active=True).order_by(Category.id.asc()).limit(12).all()
    brands = Brand.query.filter_by(is_active=True).order_by(Brand.name.asc()).limit(12).all()
    featured_products = (
        _visible_products_query()
        .order_by((Product.listing_source == "verified").desc(), Product.popularity.desc(), Product.created_at.desc())
        .limit(12)
        .all()
    )
    return render_template(
        "main/index.html",
        categories=categories,
        brands=brands,
        products=featured_products,
        promo_offers=PROMO_OFFERS,
        search_query="",
        active_category="",
    )


@main_bp.route("/products")
def product_list():
    page = request.args.get("page", 1, type=int)
    query = _visible_products_query()
    query = _apply_product_filters(query, request.args)
    pagination = query.paginate(page=page, per_page=12, error_out=False)

    categories = Category.query.filter_by(is_active=True).order_by(Category.name.asc()).all()
    brands = Brand.query.filter_by(is_active=True).order_by(Brand.name.asc()).all()

    max_db_price = db.session.query(
        func.max(func.coalesce(Product.discounted_price, Product.price))
    ).filter(Product.is_active.is_(True)).scalar() or 5000
    max_price_limit = max(1000, ((int(float(max_db_price)) + 99) // 100) * 100)

    return render_template(
        "main/products.html",
        products=pagination.items,
        pagination=pagination,
        categories=categories,
        brands=brands,
        search_query=request.args.get("q", "").strip(),
        active_category=request.args.get("category", "").strip(),
        active_brand=request.args.get("brand", "").strip(),
        min_price=request.args.get("min_price", "").strip(),
        max_price=request.args.get("max_price", "").strip(),
        max_price_limit=max_price_limit,
        min_rating=request.args.get("min_rating", "").strip(),
        in_stock=request.args.get("in_stock", "").strip(),
        sort=request.args.get("sort", "popularity").strip(),
    )


@main_bp.route("/category/<slug>")
def category_page(slug: str):
    category = Category.query.filter_by(slug=slug, is_active=True).first_or_404()
    page = request.args.get("page", 1, type=int)

    args = request.args.to_dict()
    args["category"] = category.slug

    query = _visible_products_query()
    query = _apply_product_filters(query, args)
    pagination = query.paginate(page=page, per_page=12, error_out=False)

    categories = Category.query.filter_by(is_active=True).order_by(Category.name.asc()).all()
    brands = Brand.query.filter_by(is_active=True).order_by(Brand.name.asc()).all()

    max_db_price = db.session.query(
        func.max(func.coalesce(Product.discounted_price, Product.price))
    ).filter(Product.is_active.is_(True)).scalar() or 5000
    max_price_limit = max(1000, ((int(float(max_db_price)) + 99) // 100) * 100)

    return render_template(
        "main/products.html",
        current_category=category,
        products=pagination.items,
        pagination=pagination,
        categories=categories,
        brands=brands,
        search_query=request.args.get("q", "").strip(),
        active_category=category.slug,
        active_brand=request.args.get("brand", "").strip(),
        min_price=request.args.get("min_price", "").strip(),
        max_price=request.args.get("max_price", "").strip(),
        max_price_limit=max_price_limit,
        min_rating=request.args.get("min_rating", "").strip(),
        in_stock=request.args.get("in_stock", "").strip(),
        sort=request.args.get("sort", "popularity").strip(),
    )


@main_bp.route("/api/search-suggestions")
def search_suggestions():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify({"suggestions": []})

    tokens = [t.strip() for t in q.split() if t.strip()]
    query = _visible_products_query().outerjoin(Brand).outerjoin(Category).outerjoin(Subcategory)
    for token in tokens:
        like_term = f"%{token}%"
        query = query.filter(
            or_(
                Product.name.ilike(like_term),
                Brand.name.ilike(like_term),
                Category.name.ilike(like_term),
                Subcategory.name.ilike(like_term),
            )
        )
    products = query.order_by(Product.popularity.desc()).limit(6).all()
    suggestions = [
        {
            "label": p.name,
            "type": "Product",
            "url": url_for("main.product_detail", slug=p.slug),
        }
        for p in products
    ]
    return jsonify({"suggestions": suggestions})


@main_bp.route("/product/<slug>", methods=["GET", "POST"])
def product_detail(slug: str):
    product = _visible_products_query().filter(Product.slug == slug).first_or_404()

    if request.method == "POST":
        reviewer_name = (
            current_user.full_name
            if current_user.is_authenticated
            else request.form.get("reviewer_name", "").strip() or "Customer"
        )
        rating = request.form.get("rating", type=int)
        title = request.form.get("title", "").strip()
        comment = request.form.get("comment", "").strip()

        if rating and 1 <= rating <= 5 and title and comment:
            review = ProductReview(
                product_id=product.id,
                user_id=current_user.id if current_user.is_authenticated else None,
                reviewer_name=reviewer_name,
                rating=rating,
                title=title,
                comment=comment,
            )
            db.session.add(review)
            db.session.flush()

            all_ratings = [r.rating for r in product.reviews]
            product.review_count = len(all_ratings)
            product.rating = round(sum(all_ratings) / len(all_ratings), 1)
            db.session.commit()
            flash("Thank you! Your review has been published.", "info")
            return redirect(url_for("main.product_detail", slug=product.slug))
        flash("Please provide a rating, title, and review comment.", "info")

    related_products = (
        _visible_products_query()
        .filter(
            Product.category_id == product.category_id,
            Product.id != product.id,
        )
        .order_by(Product.popularity.desc())
        .limit(4)
        .all()
    )

    spec_lines = []
    if product.specifications:
        for line in product.specifications.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                spec_lines.append((k.strip(), v.strip()))

    colors = sorted({v.color for v in product.variants if v.color})
    sizes = sorted({v.size for v in product.variants if v.size})

    return render_template(
        "main/product_detail.html",
        product=product,
        related_products=related_products,
        spec_lines=spec_lines,
        colors=colors,
        sizes=sizes,
    )


# --- Customer Cart, Wishlist, Checkout & Orders ---
import uuid as _uuid
from datetime import datetime, timedelta, timezone
from flask_login import login_required
from app.models import CartItem, WishlistItem, Order, OrderItem, OrderTrackingEvent, Address, Notification

TRACKING_STAGES = [
    "Order Placed",
    "Order Confirmed",
    "Packed",
    "Shipped",
    "Out for Delivery",
    "Delivered",
]

CANCELLABLE_STATUSES = {"Order Placed", "Order Confirmed", "Processing", "Packed"}


@main_bp.route("/wishlist")
@login_required
def wishlist():
    items = WishlistItem.query.filter_by(user_id=current_user.id).order_by(WishlistItem.created_at.desc()).all()
    return render_template("main/wishlist.html", items=items)


@main_bp.route("/api/wishlist/toggle/<int:product_id>", methods=["POST"])
@login_required
def toggle_wishlist(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    existing = WishlistItem.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    if existing:
        db.session.delete(existing)
        active = False
    else:
        db.session.add(WishlistItem(user_id=current_user.id, product_id=product_id))
        active = True
    db.session.commit()
    count = WishlistItem.query.filter_by(user_id=current_user.id).count()
    return jsonify({"active": active, "count": count})


@main_bp.route("/wishlist/move-to-cart/<int:item_id>", methods=["POST"])
@login_required
def move_wishlist_to_cart(item_id: int):
    w = db.session.get(WishlistItem, item_id)
    if not w or w.user_id != current_user.id:
        abort(403)
    prod = w.product
    if not prod or prod.stock_quantity < 1:
        flash("This product is currently out of stock.", "error")
        return redirect(url_for("main.wishlist"))

    ci = CartItem.query.filter_by(user_id=current_user.id, product_id=prod.id, variant_info="Standard").first()
    if ci:
        ci.quantity = min(prod.stock_quantity, ci.quantity + 1)
    else:
        db.session.add(CartItem(user_id=current_user.id, product_id=prod.id, variant_info="Standard", quantity=1))
    db.session.delete(w)
    db.session.commit()
    flash(f"Moved '{prod.name}' to your cart.", "info")
    return redirect(url_for("main.wishlist"))


@main_bp.route("/wishlist/remove/<int:item_id>", methods=["POST"])
@login_required
def remove_wishlist_item(item_id: int):
    w = db.session.get(WishlistItem, item_id)
    if not w or w.user_id != current_user.id:
        abort(403)
    db.session.delete(w)
    db.session.commit()
    flash("Removed from wishlist.", "info")
    return redirect(url_for("main.wishlist"))


@main_bp.route("/cart")
def cart():
    from flask import session
    cart_rows = []
    if current_user.is_authenticated:
        items = CartItem.query.filter_by(user_id=current_user.id).order_by(CartItem.created_at.desc()).all()
        for i in items:
            if i.product:
                cart_rows.append({"key": str(i.id), "product": i.product, "variant_info": i.variant_info, "quantity": i.quantity})
    else:
        guest_cart = session.get("guest_cart", {})
        for key, qty in guest_cart.items():
            pid_str, _, variant = key.partition("::")
            prod = db.session.get(Product, int(pid_str))
            if prod:
                cart_rows.append({"key": key, "product": prod, "variant_info": variant or "Standard", "quantity": int(qty)})

    subtotal = sum(float(r["product"].effective_price) * r["quantity"] for r in cart_rows)
    mrp_total = sum(float(r["product"].price) * r["quantity"] for r in cart_rows)
    product_discount = max(0.0, mrp_total - subtotal)
    total_items = sum(r["quantity"] for r in cart_rows)
    shipping = 0 if (subtotal == 0 or subtotal >= 499) else 49
    coupon_code = session.get("coupon_code", "")
    coupon_discount = min(500.0, round(subtotal * 0.10, 2)) if coupon_code == "RIVO10" and subtotal > 0 else 0.0
    total = max(0.0, subtotal - coupon_discount + shipping)
    return render_template(
        "main/cart.html",
        items=cart_rows,
        total_items=total_items,
        mrp_total=mrp_total,
        product_discount=product_discount,
        subtotal=subtotal,
        coupon_code=coupon_code,
        coupon_discount=coupon_discount,
        shipping=shipping,
        total=total,
    )


COUPONS = {
    "RIVO10": {"type": "percent", "value": 10, "max_discount": 500, "min_order": 500, "expired": False},
    "SAVE200": {"type": "flat", "value": 200, "max_discount": 200, "min_order": 1500, "expired": False},
    "EXPIRED50": {"type": "flat", "value": 50, "max_discount": 50, "min_order": 0, "expired": True},
}


def _calculate_coupon_discount(code: str, subtotal: float) -> tuple[float, str | None]:
    if not code:
        return 0.0, None
    c = COUPONS.get(code.upper())
    if not c:
        return 0.0, "Invalid coupon code."
    if c["expired"]:
        return 0.0, f"Coupon {code} has expired."
    if subtotal < c["min_order"]:
        return 0.0, f"Minimum order of ₹{c['min_order']} required for {code}."
    if c["type"] == "percent":
        return min(float(c["max_discount"]), round(subtotal * c["value"] / 100.0, 2)), None
    return min(float(c["value"]), subtotal), None


@main_bp.route("/api/check-pincode")
def check_pincode():
    import re as _re
    pin = (request.args.get("pin") or "").strip()
    if not _re.match(r"^[1-9]\d{5}$", pin):
        return jsonify({"serviceable": False, "message": "Enter a valid 6-digit Indian PIN code."}), 400
    return jsonify({"serviceable": True, "message": f"Delivery available to {pin} in 3–4 business days."})


@main_bp.route("/cart/apply-coupon", methods=["POST"])
def apply_coupon():
    from flask import session
    code = (request.form.get("coupon_code") or "").strip().upper()
    next_url = request.form.get("next") or url_for("main.cart")
    c = COUPONS.get(code)
    if not c:
        session.pop("coupon_code", None)
        flash("Invalid coupon code. Try RIVO10 or SAVE200.", "error")
    elif c["expired"]:
        session.pop("coupon_code", None)
        flash(f"Coupon {code} has expired.", "error")
    else:
        session["coupon_code"] = code
        flash(f"Coupon {code} applied.", "info")
    return redirect(next_url)


@main_bp.route("/api/cart/add", methods=["POST"])
def add_to_cart():
    from flask import session
    data = request.get_json(silent=True) or request.form
    product_id = int(data.get("product_id", 0))
    quantity = max(1, int(data.get("quantity", 1)))
    variant_info = (data.get("variant_info") or "Standard").strip()

    product = db.session.get(Product, product_id)
    if not product or not product.is_active:
        return jsonify({"error": "Product not found"}), 404
    if product.stock_quantity < 1:
        return jsonify({"error": "Product is out of stock"}), 400

    if current_user.is_authenticated:
        item = CartItem.query.filter_by(
            user_id=current_user.id, product_id=product_id, variant_info=variant_info
        ).first()
        if item:
            item.quantity = min(product.stock_quantity, item.quantity + quantity)
        else:
            item = CartItem(
                user_id=current_user.id,
                product_id=product_id,
                variant_info=variant_info,
                quantity=min(product.stock_quantity, quantity),
            )
            db.session.add(item)
        db.session.commit()
        count = db.session.query(db.func.coalesce(db.func.sum(CartItem.quantity), 0)).filter_by(user_id=current_user.id).scalar() or 0
        return jsonify({"count": int(count), "message": "Added to cart"})

    guest_cart = session.get("guest_cart", {})
    key = f"{product_id}::{variant_info}"
    guest_cart[key] = min(product.stock_quantity, int(guest_cart.get(key, 0)) + quantity)
    session["guest_cart"] = guest_cart
    session.modified = True
    return jsonify({"count": sum(guest_cart.values()), "message": "Added to cart"})


@main_bp.route("/cart/update/<path:item_key>", methods=["POST"])
def update_cart_item(item_key: str):
    from flask import session
    qty = request.form.get("quantity", 1, type=int)
    if current_user.is_authenticated:
        item = db.session.get(CartItem, int(item_key))
        if not item or item.user_id != current_user.id:
            abort(403)
        if qty <= 0:
            db.session.delete(item)
        else:
            item.quantity = min(item.product.stock_quantity, qty)
        db.session.commit()
    else:
        guest_cart = session.get("guest_cart", {})
        if item_key in guest_cart:
            pid_str = item_key.partition("::")[0]
            prod = db.session.get(Product, int(pid_str))
            if qty <= 0 or not prod:
                guest_cart.pop(item_key, None)
            else:
                guest_cart[item_key] = min(prod.stock_quantity, qty)
            session["guest_cart"] = guest_cart
            session.modified = True
    return redirect(url_for("main.cart"))


@main_bp.route("/cart/remove/<path:item_key>", methods=["POST"])
def remove_cart_item(item_key: str):
    from flask import session
    if current_user.is_authenticated:
        item = db.session.get(CartItem, int(item_key))
        if not item or item.user_id != current_user.id:
            abort(403)
        db.session.delete(item)
        db.session.commit()
    else:
        guest_cart = session.get("guest_cart", {})
        guest_cart.pop(item_key, None)
        session["guest_cart"] = guest_cart
        session.modified = True
    flash("Item removed from cart.", "info")
    return redirect(url_for("main.cart"))


@main_bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    from flask import session
    items = CartItem.query.filter_by(user_id=current_user.id).all()
    if not items:
        flash("Your cart is empty.", "info")
        return redirect(url_for("main.cart"))

    addresses = Address.query.filter_by(user_id=current_user.id).order_by(Address.is_default.desc()).all()
    subtotal = sum(float(i.product.effective_price) * i.quantity for i in items if i.product)
    mrp_total = sum(float(i.product.price) * i.quantity for i in items if i.product)
    product_discount = max(0.0, mrp_total - subtotal)
    shipping = 0 if subtotal >= 499 else 49
    coupon_code = session.get("coupon_code", "")
    coupon_discount, coupon_err = _calculate_coupon_discount(coupon_code, subtotal)
    if coupon_err:
        coupon_code = ""
        coupon_discount = 0.0
    total = max(0.0, subtotal - coupon_discount + shipping)

    if request.method == "POST":
        token = request.form.get("checkout_token", "")
        if token and session.get("last_checkout_token") == token:
            flash("Duplicate order submission prevented.", "info")
            return redirect(url_for("main.orders"))

        for ci in items:
            if not ci.product or ci.product.stock_quantity < ci.quantity:
                flash(f"Insufficient stock for '{ci.product.name if ci.product else 'item'}'. Please update your cart.", "error")
                return redirect(url_for("main.cart"))

        address_id = request.form.get("address_id", type=int)
        payment_method = request.form.get("payment_method", "COD")
        addr = db.session.get(Address, address_id) if address_id else None
        if not addr or addr.user_id != current_user.id:
            flash("Please select a valid delivery address.", "error")
            return redirect(url_for("main.checkout"))

        snapshot = f"{addr.full_name} ({addr.mobile_number})\n{addr.house_no}, {addr.street}, {addr.area}\n{addr.city}, {addr.state}, {addr.country} - {addr.pin_code}"
        order_num = f"RIVO-{_uuid.uuid4().hex[:8].upper()}"
        tracking_id = f"RIVO-TRK-{_uuid.uuid4().hex[:8].upper()}"
        is_demo_online = payment_method in ("UPI_DEMO", "CARD_DEMO", "NETBANKING_DEMO", "DEMO_ONLINE")
        payment_status = "Paid" if is_demo_online else "Cash on Delivery"
        now = datetime.now(timezone.utc)

        order = Order(
            order_number=order_num,
            tracking_id=tracking_id,
            courier_partner="RIVO Express",
            estimated_delivery=now + timedelta(days=4),
            user_id=current_user.id,
            address_snapshot=snapshot,
            payment_method=payment_method,
            payment_status=payment_status,
            order_status="Order Placed",
            subtotal=subtotal,
            coupon_code=coupon_code or None,
            discount_amount=coupon_discount,
            shipping_fee=shipping,
            total_amount=total,
        )
        db.session.add(order)
        db.session.flush()

        db.session.add(
            OrderTrackingEvent(
                order_id=order.id,
                status="Order Placed",
                location=f"{addr.city}, {addr.state}",
                description="Order placed by customer.",
            )
        )

        for ci in items:
            unit_p = float(ci.product.effective_price)
            db.session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=ci.product.id,
                    product_name=ci.product.name,
                    variant_info=ci.variant_info,
                    quantity=ci.quantity,
                    unit_price=unit_p,
                    total_price=unit_p * ci.quantity,
                )
            )
            ci.product.stock_quantity = max(0, ci.product.stock_quantity - ci.quantity)
            db.session.delete(ci)

        if token:
            session["last_checkout_token"] = token
        session.pop("coupon_code", None)

        # Customer & Seller notifications
        db.session.add(Notification(
            user_id=current_user.id,
            portal="customer",
            title=f"Order {order.order_number} Placed",
            message=f"Your order ({order.payment_status}) of {order.total_amount} INR has been placed.",
            link=url_for("main.order_detail", order_number=order.order_number),
        ))
        seller_ids = {ci.product.seller_id for ci in items if ci.product and ci.product.seller_id}
        for sid in seller_ids:
            db.session.add(Notification(
                user_id=sid,
                portal="seller",
                title=f"New Order {order.order_number}",
                message="You have received a new customer order to fulfil.",
                link=url_for("seller.order_detail", order_number=order.order_number),
            ))

        db.session.commit()
        flash(f"Order {order.order_number} placed successfully!", "info")
        return redirect(url_for("main.order_confirmation", order_number=order.order_number))

    checkout_token = _uuid.uuid4().hex
    return render_template(
        "main/checkout.html",
        items=items,
        addresses=addresses,
        mrp_total=mrp_total,
        product_discount=product_discount,
        subtotal=subtotal,
        coupon_code=coupon_code,
        coupon_discount=coupon_discount,
        shipping=shipping,
        total=total,
        checkout_token=checkout_token,
    )


@main_bp.route("/orders/<order_number>/confirmation")
@login_required
def order_confirmation(order_number: str):
    order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first_or_404()
    return render_template("main/order_confirmation.html", order=order)


@main_bp.route("/orders")
@login_required
def orders():
    status_filter = (request.args.get("status") or "all").strip().lower()
    query = Order.query.filter_by(user_id=current_user.id)
    status_map = {
        "pending": ["Order Placed", "Order Confirmed"],
        "processing": ["Processing", "Packed"],
        "shipped": ["Shipped", "Out for Delivery"],
        "delivered": ["Delivered"],
        "cancelled": ["Cancelled"],
    }
    if status_filter in status_map:
        query = query.filter(Order.order_status.in_(status_map[status_filter]))
    user_orders = query.order_by(Order.created_at.desc()).all()
    return render_template("main/orders.html", orders=user_orders, status_filter=status_filter)


@main_bp.route("/orders/<order_number>")
@login_required
def order_detail(order_number: str):
    order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first_or_404()
    return render_template(
        "main/order_detail.html",
        order=order,
        stages=TRACKING_STAGES,
        can_cancel=order.order_status in CANCELLABLE_STATUSES,
    )


@main_bp.route("/orders/<order_number>/track")
@login_required
def track_order(order_number: str):
    order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first_or_404()
    return render_template(
        "main/order_track.html",
        order=order,
        stages=TRACKING_STAGES,
    )


@main_bp.route("/api/orders/<order_number>/tracking")
@login_required
def api_order_tracking(order_number: str):
    order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first_or_404()
    mapped_status = "Order Confirmed" if order.order_status == "Processing" else order.order_status
    return jsonify({
        "order_status": mapped_status,
        "stages": TRACKING_STAGES,
        "events": [
            {
                "status": ev.status,
                "description": ev.description,
                "location": ev.location,
                "timestamp": ev.created_at.strftime("%d %b %Y, %I:%M %p"),
            }
            for ev in order.tracking_events
        ],
    })


@main_bp.route("/orders/<order_number>/cancel", methods=["POST"])
@login_required
def cancel_order(order_number: str):
    order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first_or_404()
    if order.order_status == "Cancelled":
        flash("This order is already cancelled.", "error")
        return redirect(url_for("main.order_detail", order_number=order.order_number)), 400
    if order.order_status not in CANCELLABLE_STATUSES:
        flash(f"Orders with status '{order.order_status}' cannot be cancelled.", "error")
        return redirect(url_for("main.order_detail", order_number=order.order_number)), 400

    reason = (request.form.get("reason") or "Changed my mind").strip()
    now = datetime.now(timezone.utc)
    order.order_status = "Cancelled"
    order.cancelled_at = now
    order.cancellation_reason = reason

    if not order.stock_restored:
        for item in order.items:
            if item.product:
                item.product.stock_quantity += item.quantity
        order.stock_restored = True

    if order.payment_method in ("UPI_DEMO", "CARD_DEMO", "NETBANKING_DEMO", "DEMO_ONLINE"):
        order.refund_status = "Refund Initiated"
        order.refund_amount = order.total_amount
        order.refund_initiated_at = now
    else:
        order.refund_status = "Not Applicable (Cash on Delivery)"

    db.session.add(
        OrderTrackingEvent(
            order_id=order.id,
            status="Cancelled",
            location="Customer Request",
            description=f"Order cancelled. Reason: {reason}",
        )
    )
    db.session.add(Notification(
        user_id=current_user.id,
        portal="customer",
        title=f"Order {order.order_number} Cancelled",
        message=f"Your order has been cancelled. {order.refund_status or ''}".strip(),
        link=url_for("main.order_detail", order_number=order.order_number),
    ))
    for sid in {i.product.seller_id for i in order.items if i.product and i.product.seller_id}:
        db.session.add(Notification(
            user_id=sid,
            portal="seller",
            title=f"Order {order.order_number} Cancelled",
            message=f"Customer cancelled order. Reason: {reason}",
            link=url_for("seller.order_detail", order_number=order.order_number),
        ))
    db.session.commit()
    flash(f"Order {order.order_number} has been cancelled and stock restored.", "info")
    return redirect(url_for("main.order_detail", order_number=order.order_number))


@main_bp.route("/orders/<order_number>/return", methods=["POST"])
@login_required
def request_return(order_number: str):
    order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first_or_404()
    if order.order_status != "Delivered":
        flash("Only delivered orders are eligible for return.", "error")
        return redirect(url_for("main.order_detail", order_number=order.order_number)), 400
    if order.return_status:
        flash("A return request has already been submitted for this order.", "info")
        return redirect(url_for("main.order_detail", order_number=order.order_number))

    reason = (request.form.get("reason") or "Damaged or defective product").strip()
    now = datetime.now(timezone.utc)
    order.return_status = "Return Requested"
    order.return_reason = reason
    order.return_requested_at = now
    if order.payment_method in ("UPI_DEMO", "CARD_DEMO", "NETBANKING_DEMO", "DEMO_ONLINE"):
        order.refund_status = "Refund Pending Return Pickup"
        order.refund_amount = order.total_amount
        order.refund_initiated_at = now

    db.session.add(
        OrderTrackingEvent(
            order_id=order.id,
            status="Return Requested",
            location="Customer Request",
            description=f"Return requested. Reason: {reason}",
        )
    )
    for sid in {i.product.seller_id for i in order.items if i.product and i.product.seller_id}:
        db.session.add(Notification(
            user_id=sid,
            portal="seller",
            title=f"Return Requested: {order.order_number}",
            message=f"Customer requested a return. Reason: {reason}",
            link=url_for("seller.returns"),
        ))
    db.session.commit()
    flash("Return request submitted.", "info")
    return redirect(url_for("main.order_detail", order_number=order.order_number))


# --- Notifications ---
@main_bp.route("/notifications")
@login_required
def notifications():
    from flask import session
    portal = "seller" if request.args.get("portal") == "seller" and session.get("seller_user_id") else "customer"
    uid = session.get("seller_user_id") if portal == "seller" else (session.get("customer_user_id") or current_user.id)
    items = Notification.query.filter_by(user_id=uid, portal=portal).order_by(Notification.created_at.desc()).all()
    return render_template("main/notifications.html", notifications=items, portal=portal)


@main_bp.route("/api/notifications")
@login_required
def api_notifications():
    from flask import session
    portal = "seller" if request.args.get("portal") == "seller" and session.get("seller_user_id") else "customer"
    uid = session.get("seller_user_id") if portal == "seller" else (session.get("customer_user_id") or current_user.id)
    items = Notification.query.filter_by(user_id=uid, portal=portal).order_by(Notification.created_at.desc()).limit(10).all()
    unread = Notification.query.filter_by(user_id=uid, portal=portal, is_read=False).count()
    return jsonify({
        "unread_count": unread,
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "link": n.link or url_for("main.notifications"),
                "is_read": n.is_read,
                "timestamp": n.created_at.strftime("%d %b, %I:%M %p"),
            }
            for n in items
        ],
    })


@main_bp.route("/api/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notif_id: int):
    n = db.session.get(Notification, notif_id)
    if not n or n.user_id != current_user.id:
        abort(403)
    n.is_read = True
    db.session.commit()
    return jsonify({"ok": True})


@main_bp.route("/api/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    from flask import session
    portal = "seller" if request.args.get("portal") == "seller" and session.get("seller_user_id") else "customer"
    uid = session.get("seller_user_id") if portal == "seller" else (session.get("customer_user_id") or current_user.id)
    Notification.query.filter_by(user_id=uid, portal=portal, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"ok": True})

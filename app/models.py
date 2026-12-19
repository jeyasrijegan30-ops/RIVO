from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db, login_manager


class User(UserMixin, db.Model):
    """User account supporting Customer, Seller, and Admin roles."""
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(60), unique=True, nullable=True, index=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    mobile_number = db.Column(db.String(15), nullable=True)
    profile_image = db.Column(db.String(255), nullable=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="customer")  # customer, seller, admin
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    reviews = db.relationship("ProductReview", back_populates="user", lazy="dynamic")
    addresses = db.relationship(
        "Address",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Address.is_default.desc(), Address.created_at.desc()",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


class Category(db.Model):
    """Product category."""
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    icon = db.Column(db.String(50), nullable=False, default="tag")
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    products = db.relationship("Product", back_populates="category", lazy="dynamic")
    subcategories = db.relationship("Subcategory", back_populates="category", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Category {self.name}>"


class Subcategory(db.Model):
    """Product subcategory."""
    __tablename__ = "subcategories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    category = db.relationship("Category", back_populates="subcategories")
    products = db.relationship("Product", back_populates="subcategory", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Subcategory {self.name}>"


class Brand(db.Model):
    """Product brand."""
    __tablename__ = "brands"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    products = db.relationship("Product", back_populates="brand", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Brand {self.name}>"


class Product(db.Model):
    """Core product model for the RIVO catalogue."""
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    slug = db.Column(db.String(220), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    specifications = db.Column(db.Text, nullable=True)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    discounted_price = db.Column(db.Numeric(10, 2), nullable=True)
    sku = db.Column(db.String(64), unique=True, nullable=False, index=True)
    stock_quantity = db.Column(db.Integer, nullable=False, default=0)
    rating = db.Column(db.Float, nullable=False, default=0.0)
    review_count = db.Column(db.Integer, nullable=False, default=0)
    popularity = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False, index=True)
    subcategory_id = db.Column(db.Integer, db.ForeignKey("subcategories.id"), nullable=True, index=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id"), nullable=False, index=True)
    seller_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    approval_status = db.Column(db.String(20), nullable=False, default="approved")  # pending, approved, rejected
    listing_source = db.Column(db.String(20), nullable=True, default="pending", index=True)  # preview, pending, verified, rejected

    category = db.relationship("Category", back_populates="products")
    subcategory = db.relationship("Subcategory", back_populates="products")
    brand = db.relationship("Brand", back_populates="products")
    images = db.relationship(
        "ProductImage",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductImage.sort_order",
    )
    variants = db.relationship(
        "ProductVariant",
        back_populates="product",
        cascade="all, delete-orphan",
    )
    reviews = db.relationship(
        "ProductReview",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductReview.created_at.desc()",
    )

    @property
    def effective_price(self):
        return self.discounted_price if self.discounted_price is not None else self.price

    @property
    def discount_percent(self) -> int:
        if self.discounted_price is not None and self.price and self.discounted_price < self.price:
            return round(((float(self.price) - float(self.discounted_price)) / float(self.price)) * 100)
        return 0

    @property
    def primary_image_url(self) -> str | None:
        for img in self.images:
            if img.is_primary:
                return img.image_url
        return self.images[0].image_url if self.images else None

    @property
    def in_stock(self) -> bool:
        return self.stock_quantity > 0

    def __repr__(self) -> str:
        return f"<Product {self.name} ({self.sku})>"


class ProductImage(db.Model):
    """Product image gallery entries."""
    __tablename__ = "product_images"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    image_url = db.Column(db.String(500), nullable=False)
    is_primary = db.Column(db.Boolean, default=False, nullable=False)
    sort_order = db.Column(db.Integer, default=0, nullable=False)

    product = db.relationship("Product", back_populates="images")


class ProductVariant(db.Model):
    """Color and size variants for a product."""
    __tablename__ = "product_variants"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    color = db.Column(db.String(50), nullable=True)
    size = db.Column(db.String(30), nullable=True)
    sku = db.Column(db.String(64), nullable=True)
    stock_quantity = db.Column(db.Integer, default=0, nullable=False)

    product = db.relationship("Product", back_populates="variants")


class ProductReview(db.Model):
    """Customer ratings and reviews for a product."""
    __tablename__ = "product_reviews"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_name = db.Column(db.String(100), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(150), nullable=False)
    comment = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    product = db.relationship("Product", back_populates="reviews")
    user = db.relationship("User", back_populates="reviews")


class Address(db.Model):
    """Customer delivery address."""
    __tablename__ = "addresses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    mobile_number = db.Column(db.String(15), nullable=False)
    pin_code = db.Column(db.String(10), nullable=False)
    house_no = db.Column(db.String(120), nullable=False)
    street = db.Column(db.String(150), nullable=False)
    area = db.Column(db.String(150), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(100), nullable=False)
    country = db.Column(db.String(80), nullable=False, default="India")
    landmark = db.Column(db.String(150), nullable=True)
    address_type = db.Column(db.String(20), nullable=False, default="Home")  # Home, Work, Other
    is_default = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="addresses")

    def __repr__(self) -> str:
        return f"<Address {self.full_name} - {self.city} ({self.address_type})>"


class CartItem(db.Model):
    """Shopping cart item stored in PostgreSQL."""
    __tablename__ = "cart_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    variant_info = db.Column(db.String(100), nullable=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", backref=db.backref("cart_items", lazy="dynamic", cascade="all, delete-orphan"))
    product = db.relationship("Product")


class WishlistItem(db.Model):
    """Wishlist item stored in PostgreSQL."""
    __tablename__ = "wishlist_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", backref=db.backref("wishlist_items", lazy="dynamic", cascade="all, delete-orphan"))
    product = db.relationship("Product")


class Order(db.Model):
    """Customer order."""
    __tablename__ = "orders"

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(32), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    address_snapshot = db.Column(db.Text, nullable=False)
    payment_method = db.Column(db.String(40), nullable=False, default="COD")
    payment_status = db.Column(db.String(30), nullable=False, default="Pending")
    order_status = db.Column(db.String(30), nullable=False, default="Order Placed")
    tracking_id = db.Column(db.String(40), unique=True, nullable=True, index=True)
    courier_partner = db.Column(db.String(80), nullable=False, default="RIVO Express (Demo Tracking)")
    estimated_delivery = db.Column(db.DateTime, nullable=True)
    cancelled_at = db.Column(db.DateTime, nullable=True)
    cancellation_reason = db.Column(db.String(255), nullable=True)
    stock_restored = db.Column(db.Boolean, nullable=False, default=False)
    refund_status = db.Column(db.String(60), nullable=True)
    refund_amount = db.Column(db.Numeric(10, 2), nullable=True)
    refund_initiated_at = db.Column(db.DateTime, nullable=True)
    return_status = db.Column(db.String(40), nullable=True)
    return_reason = db.Column(db.String(255), nullable=True)
    return_requested_at = db.Column(db.DateTime, nullable=True)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)
    coupon_code = db.Column(db.String(40), nullable=True)
    discount_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    shipping_fee = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    user = db.relationship("User", backref=db.backref("orders", lazy="dynamic", order_by="Order.created_at.desc()"))
    items = db.relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    tracking_events = db.relationship(
        "OrderTrackingEvent",
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderTrackingEvent.created_at.asc()",
    )


class OrderItem(db.Model):
    """Line item inside a customer order."""
    __tablename__ = "order_items"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    product_name = db.Column(db.String(200), nullable=False)
    variant_info = db.Column(db.String(100), nullable=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_price = db.Column(db.Numeric(10, 2), nullable=False)

    order = db.relationship("Order", back_populates="items")
    product = db.relationship("Product")


class OrderTrackingEvent(db.Model):
    """Order tracking timeline event."""
    __tablename__ = "order_tracking_events"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(40), nullable=False)
    location = db.Column(db.String(120), nullable=True)
    description = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    order = db.relationship("Order", back_populates="tracking_events")


class SellerProfile(db.Model):
    """Seller shop profile and approval status."""
    __tablename__ = "seller_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    shop_name = db.Column(db.String(150), nullable=False)
    shop_description = db.Column(db.Text, nullable=True)
    shop_logo = db.Column(db.String(255), nullable=True)
    business_address = db.Column(db.String(255), nullable=False)
    pin_code = db.Column(db.String(10), nullable=False)
    approval_status = db.Column(db.String(20), nullable=False, default="pending")  # pending, approved, rejected
    rejection_reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", backref=db.backref("seller_profile", uselist=False, cascade="all, delete-orphan"))


class Coupon(db.Model):
    """Marketplace discount coupon."""
    __tablename__ = "coupons"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    discount_type = db.Column(db.String(20), nullable=False, default="percent")  # percent, flat
    discount_value = db.Column(db.Numeric(10, 2), nullable=False)
    min_order_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    usage_limit = db.Column(db.Integer, nullable=True)
    used_count = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class Banner(db.Model):
    """Promotional homepage banner."""
    __tablename__ = "banners"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    image_url = db.Column(db.String(500), nullable=True)
    target_url = db.Column(db.String(255), nullable=False, default="/products")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class Notification(db.Model):
    """Customer and Seller notifications."""
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    portal = db.Column(db.String(20), nullable=False, default="customer")  # customer, seller
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.String(300), nullable=False)
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    user = db.relationship("User", backref=db.backref("notifications", lazy="dynamic", cascade="all, delete-orphan"))

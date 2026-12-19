import os
from flask import Flask
from app.config import config_by_name
from app.extensions import db, migrate, login_manager, csrf


def create_app(config_name: str | None = None) -> Flask:
    """Application factory for the RIVO Flask application."""
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name, config_by_name["development"]))

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Register blueprints
    from app.blueprints.main import main_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.seller import seller_bp
    from app.blueprints.admin import admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(seller_bp, url_prefix="/seller")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.template_filter("inr")
    def format_inr(value) -> str:
        """Format a numeric amount in Indian Rupees (e.g. ₹1,25,000)."""
        if value is None:
            return "₹0"
        amount = round(float(value))
        s = str(abs(amount))
        if len(s) <= 3:
            formatted = s
        else:
            last3 = s[-3:]
            rest = s[:-3]
            groups = []
            while len(rest) > 2:
                groups.append(rest[-2:])
                rest = rest[:-2]
            if rest:
                groups.append(rest)
            formatted = ",".join(reversed(groups)) + "," + last3
        return f"-₹{formatted}" if amount < 0 else f"₹{formatted}"

    @app.before_request
    def sync_portal_session():
        from flask import request, session
        from flask_login import current_user, login_user
        from app.models import User

        path = request.path
        if path.startswith("/static") or path.startswith("/admin"):
            return
        if path.startswith("/seller") or request.args.get("portal") == "seller":
            sid = session.get("seller_user_id")
            if sid and (not current_user.is_authenticated or current_user.id != sid):
                u = db.session.get(User, sid)
                if u:
                    login_user(u)
        else:
            cid = session.get("customer_user_id")
            if cid and (not current_user.is_authenticated or current_user.id != cid):
                u = db.session.get(User, cid)
                if u:
                    login_user(u)

    @app.context_processor
    def inject_counts():
        from flask import session
        from app.models import CartItem, WishlistItem, Notification
        cid = session.get("customer_user_id")
        if cid:
            c_count = db.session.query(db.func.coalesce(db.func.sum(CartItem.quantity), 0)).filter_by(user_id=cid).scalar() or 0
            w_count = WishlistItem.query.filter_by(user_id=cid).count()
            n_count = Notification.query.filter_by(user_id=cid, portal="customer", is_read=False).count()
            return {"cart_count": int(c_count), "wishlist_count": int(w_count), "notif_count": int(n_count), "is_customer_session": True}
        guest_cart = session.get("guest_cart", {})
        return {"cart_count": sum(guest_cart.values()), "wishlist_count": 0, "notif_count": 0, "is_customer_session": False}

    @app.cli.command("reset-seller-password")
    def reset_seller_password_cmd():
        """Securely reset an existing seller's password via private prompt."""
        import getpass
        from app.models import User
        email = input("Seller email: ").strip().lower()
        user = User.query.filter_by(email=email).first()
        if not user or not user.seller_profile:
            print("Seller account not found.")
            return
        pw1 = getpass.getpass("New password (min 8 chars): ")
        pw2 = getpass.getpass("Confirm new password: ")
        if len(pw1) < 8 or pw1 != pw2:
            print("Passwords must match and be at least 8 characters.")
            return
        user.set_password(pw1)
        db.session.commit()
        print(f"Password updated for seller ID {user.id} (status: {user.seller_profile.approval_status}).")

    return app

import os
import re
import uuid
from flask import render_template, redirect, url_for, flash, request, abort, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from werkzeug.utils import secure_filename
from wtforms import StringField, PasswordField, SelectField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Regexp, Optional, ValidationError
from app.extensions import db
from app.models import User, Address
from app.blueprints.auth import auth_bp

INDIAN_MOBILE_RE = r"^[6-9]\d{9}$"
INDIAN_PIN_RE = r"^[1-9]\d{5}$"


def validate_password_strength(form, field):
    pw = field.data or ""
    if len(pw) < 8 or not re.search(r"[A-Z]", pw) or not re.search(r"[a-z]", pw) or not re.search(r"\d", pw):
        raise ValidationError(
            "Password must be at least 8 characters and include uppercase, lowercase, and a number."
        )


class LoginForm(FlaskForm):
    email = StringField("Email or Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Remember me")
    submit = SubmitField("Sign In")


class RegisterForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=60),
            Regexp(r"^[a-zA-Z0-9_]+$", message="Username may only contain letters, numbers, and underscores."),
        ],
    )
    email = StringField("Email Address", validators=[DataRequired(), Email()])
    mobile_number = StringField(
        "Mobile Number",
        validators=[
            DataRequired(),
            Regexp(INDIAN_MOBILE_RE, message="Enter a valid 10-digit Indian mobile number starting with 6-9."),
        ],
    )
    profile_image = FileField(
        "Profile Image (Optional)",
        validators=[FileAllowed(["png", "jpg", "jpeg", "webp"], "Images only (PNG, JPG, JPEG, WEBP).")],
    )
    role = SelectField(
        "Account Type",
        choices=[("customer", "Customer — Shop on RIVO"), ("seller", "Seller — Sell on RIVO")],
        default="customer",
    )
    password = PasswordField("Password", validators=[DataRequired(), validate_password_strength])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create Account")


class ForgotPasswordForm(FlaskForm):
    email = StringField("Registered Email Address", validators=[DataRequired(), Email()])
    submit = SubmitField("Send Reset Link")


class ResetPasswordForm(FlaskForm):
    password = PasswordField("New Password", validators=[DataRequired(), validate_password_strength])
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Reset Password")


class ProfileForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Email Address", validators=[DataRequired(), Email()])
    mobile_number = StringField(
        "Mobile Number",
        validators=[
            Optional(),
            Regexp(INDIAN_MOBILE_RE, message="Enter a valid 10-digit Indian mobile number starting with 6-9."),
        ],
    )
    profile_image = FileField(
        "Profile Picture",
        validators=[FileAllowed(["png", "jpg", "jpeg", "webp"], "Images only (PNG, JPG, JPEG, WEBP).")],
    )
    submit = SubmitField("Save Profile")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Current Password", validators=[DataRequired()])
    new_password = PasswordField("New Password", validators=[DataRequired(), validate_password_strength])
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("new_password", message="Passwords must match.")],
    )
    submit = SubmitField("Update Password")


class AddressForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    mobile_number = StringField(
        "Mobile Number",
        validators=[
            DataRequired(),
            Regexp(INDIAN_MOBILE_RE, message="Enter a valid 10-digit Indian mobile number."),
        ],
    )
    pin_code = StringField(
        "PIN Code",
        validators=[
            DataRequired(),
            Regexp(INDIAN_PIN_RE, message="Enter a valid 6-digit Indian PIN code."),
        ],
    )
    house_no = StringField("House / Flat / Building No.", validators=[DataRequired(), Length(max=120)])
    street = StringField("Street / Road", validators=[DataRequired(), Length(max=150)])
    area = StringField("Area / Colony", validators=[DataRequired(), Length(max=150)])
    city = StringField("City", validators=[DataRequired(), Length(max=100)])
    state = StringField("State", validators=[DataRequired(), Length(max=100)])
    landmark = StringField("Landmark (Optional)", validators=[Optional(), Length(max=150)])
    address_type = SelectField(
        "Address Type",
        choices=[("Home", "Home"), ("Work", "Work"), ("Other", "Other")],
        default="Home",
    )
    is_default = BooleanField("Set as default delivery address")
    submit = SubmitField("Save Address")


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated and session.get("auth_portal", "customer") == "customer":
        return redirect(url_for("main.index"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.email.data.strip().lower()
        user = User.query.filter((User.email == identifier) | (User.username == identifier)).first()

        if user is None or not user.check_password(form.password.data):
            flash("Invalid email or password. Please try again.", "error")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            flash("Your account is currently inactive. Please contact support.", "error")
            return render_template("auth/login.html", form=form), 403

        login_user(user, remember=form.remember_me.data)
        session["customer_user_id"] = user.id
        session["auth_portal"] = "customer"
        guest_cart = session.pop("guest_cart", {})
        if guest_cart:
            from app.models import CartItem, Product
            for key, qty in guest_cart.items():
                pid_str, _, variant = key.partition("::")
                pid = int(pid_str)
                prod = db.session.get(Product, pid)
                if not prod or prod.stock_quantity < 1:
                    continue
                existing = CartItem.query.filter_by(user_id=user.id, product_id=pid, variant_info=variant or "Standard").first()
                if existing:
                    existing.quantity = min(prod.stock_quantity, existing.quantity + int(qty))
                else:
                    db.session.add(CartItem(user_id=user.id, product_id=pid, variant_info=variant or "Standard", quantity=min(prod.stock_quantity, int(qty))))
            db.session.commit()
        flash(f"Welcome back, {user.full_name}!", "info")
        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        return redirect(url_for("main.index"))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated and session.get("auth_portal", "customer") == "customer":
        return redirect(url_for("main.index"))

    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        username = form.username.data.strip().lower()
        if User.query.filter_by(email=email).first():
            form.email.errors.append("An account with this email already exists.")
            flash("An account with this email already exists. Please sign in.", "error")
            return render_template("auth/register.html", form=form), 409
        if User.query.filter_by(username=username).first():
            form.username.errors.append("This username is already taken.")
            flash("This username is already taken. Please choose another.", "error")
            return render_template("auth/register.html", form=form), 409

        role = form.role.data if form.role.data in ("customer", "seller") else "customer"
        user = User(
            full_name=form.full_name.data.strip(),
            username=username,
            email=email,
            mobile_number=form.mobile_number.data.strip(),
            role=role,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()

        file = form.profile_image.data
        if file and getattr(file, "filename", None):
            upload_dir = current_app.config["PROFILE_UPLOAD_FOLDER"]
            os.makedirs(upload_dir, exist_ok=True)
            ext = file.filename.rsplit(".", 1)[1].lower()
            filename = f"{user.id}_{uuid.uuid4().hex[:8]}_{secure_filename(file.filename.rsplit('.', 1)[0])}.{ext}"
            file.save(os.path.join(upload_dir, filename))
            user.profile_image = f"uploads/profiles/{filename}"

        db.session.commit()

        login_user(user)
        session["customer_user_id"] = user.id
        session["auth_portal"] = "customer"
        flash(f"Welcome to RIVO, {user.full_name}! Your account has been created.", "info")
        return redirect(url_for("main.index"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = ForgotPasswordForm()
    reset_url = None
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            token = _get_serializer().dumps(user.email, salt="rivo-password-reset")
            reset_url = url_for("auth.reset_password", token=token, _external=True)
        flash("If an account exists for that email, a password reset link has been generated.", "info")
    return render_template("auth/forgot_password.html", form=form, reset_url=reset_url)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    try:
        email = _get_serializer().loads(token, salt="rivo-password-reset", max_age=3600)
    except (SignatureExpired, BadSignature):
        flash("This password reset link is invalid or has expired.", "error")
        return redirect(url_for("auth.forgot_password"))

    user = User.query.filter_by(email=email).first_or_404()
    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        db.session.commit()
        flash("Your password has been reset. Please sign in.", "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset_password.html", form=form)


def _require_customer_portal():
    if not session.get("customer_user_id"):
        flash("Please sign in with your customer account to access customer profile pages.", "info")
        return redirect(url_for("auth.login"))
    return None


@auth_bp.route("/account", methods=["GET", "POST"])
@login_required
def account():
    redir = _require_customer_portal()
    if redir:
        return redir
    profile_form = ProfileForm(obj=current_user)
    password_form = ChangePasswordForm()

    if "submit_profile" in request.form and profile_form.validate_on_submit():
        new_email = profile_form.email.data.strip().lower()
        existing = User.query.filter(User.email == new_email, User.id != current_user.id).first()
        if existing:
            profile_form.email.errors.append("This email is already used by another account.")
            return render_template("auth/account.html", profile_form=profile_form, password_form=password_form), 409

        current_user.full_name = profile_form.full_name.data.strip()
        current_user.email = new_email
        current_user.mobile_number = (profile_form.mobile_number.data or "").strip() or None

        file = profile_form.profile_image.data
        if file and getattr(file, "filename", None):
            upload_dir = current_app.config["PROFILE_UPLOAD_FOLDER"]
            os.makedirs(upload_dir, exist_ok=True)
            ext = file.filename.rsplit(".", 1)[1].lower()
            filename = f"{current_user.id}_{uuid.uuid4().hex[:8]}_{secure_filename(file.filename.rsplit('.', 1)[0])}.{ext}"
            file.save(os.path.join(upload_dir, filename))
            current_user.profile_image = f"uploads/profiles/{filename}"

        db.session.commit()
        flash("Your profile has been updated.", "info")
        return redirect(url_for("auth.account"))

    if "submit_password" in request.form and password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            password_form.current_password.errors.append("Current password is incorrect.")
            return render_template("auth/account.html", profile_form=profile_form, password_form=password_form), 400
        current_user.set_password(password_form.new_password.data)
        db.session.commit()
        flash("Your password has been changed successfully.", "info")
        return redirect(url_for("auth.account"))

    return render_template("auth/account.html", profile_form=profile_form, password_form=password_form)


@auth_bp.route("/addresses")
@login_required
def addresses():
    redir = _require_customer_portal()
    if redir:
        return redir
    user_addresses = (
        Address.query.filter_by(user_id=current_user.id)
        .order_by(Address.is_default.desc(), Address.created_at.desc())
        .all()
    )
    return render_template("auth/addresses.html", addresses=user_addresses)


@auth_bp.route("/addresses/add", methods=["GET", "POST"])
@login_required
def add_address():
    redir = _require_customer_portal()
    if redir:
        return redir
    form = AddressForm()
    if form.validate_on_submit():
        if form.is_default.data or Address.query.filter_by(user_id=current_user.id).count() == 0:
            Address.query.filter_by(user_id=current_user.id, is_default=True).update({"is_default": False})
            is_default = True
        else:
            is_default = False

        addr = Address(
            user_id=current_user.id,
            full_name=form.full_name.data.strip(),
            mobile_number=form.mobile_number.data.strip(),
            pin_code=form.pin_code.data.strip(),
            house_no=form.house_no.data.strip(),
            street=form.street.data.strip(),
            area=form.area.data.strip(),
            city=form.city.data.strip(),
            state=form.state.data.strip(),
            landmark=(form.landmark.data or "").strip() or None,
            address_type=form.address_type.data,
            is_default=is_default,
        )
        db.session.add(addr)
        db.session.commit()
        flash("Delivery address added.", "info")
        return redirect(url_for("auth.addresses"))

    return render_template("auth/address_form.html", form=form, address=None)


@auth_bp.route("/addresses/<int:address_id>/edit", methods=["GET", "POST"])
@login_required
def edit_address(address_id: int):
    addr = db.session.get(Address, address_id)
    if not addr:
        abort(404)
    if addr.user_id != current_user.id:
        abort(403)

    form = AddressForm(obj=addr)
    if form.validate_on_submit():
        if form.is_default.data:
            Address.query.filter_by(user_id=current_user.id, is_default=True).update({"is_default": False})
            addr.is_default = True

        addr.full_name = form.full_name.data.strip()
        addr.mobile_number = form.mobile_number.data.strip()
        addr.pin_code = form.pin_code.data.strip()
        addr.house_no = form.house_no.data.strip()
        addr.street = form.street.data.strip()
        addr.area = form.area.data.strip()
        addr.city = form.city.data.strip()
        addr.state = form.state.data.strip()
        addr.landmark = (form.landmark.data or "").strip() or None
        addr.address_type = form.address_type.data
        db.session.commit()
        flash("Delivery address updated.", "info")
        return redirect(url_for("auth.addresses"))

    return render_template("auth/address_form.html", form=form, address=addr)


@auth_bp.route("/addresses/<int:address_id>/delete", methods=["POST"])
@login_required
def delete_address(address_id: int):
    addr = db.session.get(Address, address_id)
    if not addr:
        abort(404)
    if addr.user_id != current_user.id:
        abort(403)

    was_default = addr.is_default
    db.session.delete(addr)
    db.session.commit()

    if was_default:
        next_addr = Address.query.filter_by(user_id=current_user.id).first()
        if next_addr:
            next_addr.is_default = True
            db.session.commit()

    flash("Delivery address deleted.", "info")
    return redirect(url_for("auth.addresses"))


@auth_bp.route("/addresses/<int:address_id>/default", methods=["POST"])
@login_required
def set_default_address(address_id: int):
    addr = db.session.get(Address, address_id)
    if not addr:
        abort(404)
    if addr.user_id != current_user.id:
        abort(403)

    Address.query.filter_by(user_id=current_user.id, is_default=True).update({"is_default": False})
    addr.is_default = True
    db.session.commit()
    flash("Default delivery address updated.", "info")
    return redirect(url_for("auth.addresses"))


@auth_bp.route("/pending-orders")
@login_required
def pending_orders():
    from app.models import Order
    pending = (
        Order.query.filter(
            Order.user_id == current_user.id,
            Order.order_status.in_(["Order Placed", "Order Confirmed", "Processing", "Packed", "Shipped", "Out for Delivery"]),
        )
        .order_by(Order.created_at.desc())
        .all()
    )
    return render_template("auth/pending_orders.html", orders=pending)


@auth_bp.route("/delete-account", methods=["POST"])
@login_required
def delete_account():
    from app.models import Order
    password = request.form.get("password", "")
    if not current_user.check_password(password):
        flash("Incorrect password. Account deletion cancelled.", "error")
        return redirect(url_for("auth.account")), 400

    user = db.session.get(User, current_user.id)
    logout_user()
    Order.query.filter_by(user_id=user.id).delete()
    db.session.delete(user)
    db.session.commit()
    flash("Your account and associated data have been permanently deleted.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/logout")
def logout():
    session.pop("customer_user_id", None)
    if session.get("auth_portal") == "customer":
        session.pop("auth_portal", None)
    if not session.get("seller_user_id"):
        logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.index"))

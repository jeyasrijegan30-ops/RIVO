from flask import Blueprint

seller_bp = Blueprint("seller", __name__)

from app.blueprints.seller import routes  # noqa: E402, F401

from flask import Blueprint, render_template

from ..db import scalar

bp = Blueprint("public", __name__)


@bp.route("/")
def landing():
    stats = {
        "users": scalar("SELECT COUNT(*) FROM users WHERE role = 'user'"),
        "transactions": scalar("SELECT COUNT(*) FROM transactions"),
    }
    return render_template("landing.html", stats=stats)

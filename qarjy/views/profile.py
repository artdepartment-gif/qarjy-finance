from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth import login_required_bp, uid, validate_email, validate_name, validate_password
from ..db import execute, scalar

bp = Blueprint("profile", __name__, url_prefix="/profile")
login_required_bp(bp)


def _stats():
    user_id = uid()
    return {
        "transactions": scalar("SELECT COUNT(*) FROM transactions WHERE user_id = ?", (user_id,)),
        "accounts": scalar("SELECT COUNT(*) FROM accounts WHERE user_id = ?", (user_id,)),
        "categories": scalar("SELECT COUNT(*) FROM categories WHERE user_id = ?", (user_id,)),
    }


@bp.route("/", methods=["GET", "POST"])
def index():
    form = {"name": g.user["name"], "email": g.user["email"]}
    errors, pw_errors = {}, {}
    status = 200
    if request.method == "POST" and request.form.get("action") == "profile":
        form = {"name": (request.form.get("name") or "").strip(),
                "email": (request.form.get("email") or "").strip()}
        validate_name(form["name"], errors)
        validate_email(form["email"], errors, current_id=uid())
        if not errors:
            execute("UPDATE users SET name = ?, email = ? WHERE id = ?",
                    (form["name"], form["email"].lower(), uid()))
            flash("Профиль обновлён.", "success")
            return redirect(url_for("profile.index"))
        flash("Проверьте поля профиля.", "error")
        status = 422
    elif request.method == "POST" and request.form.get("action") == "password":
        current = request.form.get("current") or ""
        new = request.form.get("password") or ""
        if not check_password_hash(g.user["password_hash"], current):
            pw_errors["current"] = "Текущий пароль указан неверно"
        validate_password(new, request.form.get("confirm") or "", pw_errors)
        if not pw_errors and new == current:
            pw_errors["password"] = "Новый пароль совпадает с текущим"
        if not pw_errors:
            execute("UPDATE users SET password_hash = ? WHERE id = ?",
                    (generate_password_hash(new), uid()))
            flash("Пароль изменён.", "success")
            return redirect(url_for("profile.index"))
        flash("Не удалось сменить пароль.", "error")
        status = 422
    return render_template("profile.html", form=form, errors=errors, pw_errors=pw_errors,
                           stats=_stats()), status

"""Admin panel: overview, user management (CRUD), server / database status."""
import os
import platform
import sqlite3
import sys
import time
from datetime import date
from importlib.metadata import version

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request,
                   url_for)
from werkzeug.security import generate_password_hash

from ..auth import admin_required_bp, validate_email, validate_name, validate_password
from ..db import execute, get_db, query, scalar
from ..seed import create_starter_data, create_user
from ..utils import MONTHS_SHORT, shift_month

bp = Blueprint("admin", __name__, url_prefix="/admin")
admin_required_bp(bp)

USER_STATS_SQL = """
    SELECT u.*,
           (SELECT COUNT(*) FROM transactions t WHERE t.user_id = u.id) AS tx_count,
           (SELECT COUNT(*) FROM accounts a WHERE a.user_id = u.id)     AS acc_count,
           (SELECT MAX(date) FROM transactions t WHERE t.user_id = u.id) AS last_tx
    FROM users u
"""


def _get_user_or_404(user_id):
    user = query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    if user is None:
        abort(404)
    return user


@bp.route("/")
def index():
    today = date.today()
    stats = {
        "users": scalar("SELECT COUNT(*) FROM users"),
        "active": scalar("SELECT COUNT(*) FROM users WHERE is_active = 1"),
        "admins": scalar("SELECT COUNT(*) FROM users WHERE role = 'admin'"),
        "transactions": scalar("SELECT COUNT(*) FROM transactions"),
        "accounts": scalar("SELECT COUNT(*) FROM accounts"),
        "categories": scalar("SELECT COUNT(*) FROM categories"),
        "new_week": scalar("SELECT COUNT(*) FROM users WHERE created_at >= datetime('now','-7 days')"),
        "tx_month": scalar("SELECT COUNT(*) FROM transactions WHERE substr(date,1,7) = ?",
                           (today.strftime("%Y-%m"),)),
    }
    rows = query("SELECT substr(date,1,7) ym, COUNT(*) n FROM transactions GROUP BY ym")
    counts = {r["ym"]: r["n"] for r in rows}
    activity = []
    for i in range(5, -1, -1):
        y, m = shift_month(today.year, today.month, -i)
        key = f"{y:04d}-{m:02d}"
        activity.append({"label": MONTHS_SHORT[m - 1], "value": counts.get(key, 0)})
    top = query(USER_STATS_SQL + " ORDER BY tx_count DESC LIMIT 5")
    recent = query("SELECT * FROM users ORDER BY created_at DESC, id DESC LIMIT 5")
    return render_template("admin/index.html", stats=stats, activity=activity, top=top,
                           recent=recent, peak=max([a["value"] for a in activity] + [1]))


@bp.route("/users")
def users():
    q = (request.args.get("q") or "").strip()[:80]
    role = request.args.get("role") if request.args.get("role") in ("user", "admin") else ""
    status = request.args.get("status") if request.args.get("status") in ("active", "blocked") else ""
    where, params = [], []
    if q:
        where.append("(ULOWER(u.name) LIKE ? OR ULOWER(u.email) LIKE ?)")
        params += [f"%{q.lower()}%"] * 2
    if role:
        where.append("u.role = ?")
        params.append(role)
    if status:
        where.append("u.is_active = ?")
        params.append(1 if status == "active" else 0)
    sql = USER_STATS_SQL + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY u.id"
    return render_template("admin/users.html", users=query(sql, params),
                           filters={"q": q, "role": role, "status": status})


def _validate_user_form(form, current_id=None, password_required=True):
    errors = {}
    data = {
        "name": (form.get("name") or "").strip(),
        "email": (form.get("email") or "").strip().lower(),
        "role": form.get("role"),
        "is_active": 1 if form.get("is_active") else 0,
    }
    validate_name(data["name"], errors)
    validate_email(data["email"], errors, current_id=current_id)
    if data["role"] not in ("user", "admin"):
        errors["role"] = "Выберите роль"
    password = form.get("password") or ""
    if password or password_required:
        validate_password(password, form.get("confirm") or "", errors)
    if current_id is not None and current_id == g.user["id"]:
        if data["role"] != "admin":
            errors["role"] = "Нельзя снять роль администратора с самого себя"
        if not data["is_active"]:
            errors["is_active"] = "Нельзя заблокировать самого себя"
    return data, password, errors


@bp.route("/users/new", methods=["GET", "POST"])
def user_create():
    if request.method == "POST":
        data, password, errors = _validate_user_form(request.form)
        if not errors:
            db = get_db()
            new_id = create_user(db, data["name"], data["email"], password, data["role"])
            db.execute("UPDATE users SET is_active = ? WHERE id = ?", (data["is_active"], new_id))
            create_starter_data(db, new_id)
            db.commit()
            flash(f"Пользователь {data['email']} создан.", "success")
            return redirect(url_for("admin.users"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("admin/user_form.html", form=request.form, errors=errors,
                               user=None), 422
    form = {"role": "user", "is_active": "1"}
    return render_template("admin/user_form.html", form=form, errors={}, user=None)


@bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
def user_edit(user_id):
    user = _get_user_or_404(user_id)
    if request.method == "POST":
        data, password, errors = _validate_user_form(request.form, current_id=user_id,
                                                     password_required=False)
        if not errors:
            execute("UPDATE users SET name=?, email=?, role=?, is_active=? WHERE id=?",
                    (data["name"], data["email"], data["role"], data["is_active"], user_id))
            if password:
                execute("UPDATE users SET password_hash=? WHERE id=?",
                        (generate_password_hash(password), user_id))
            flash(f"Пользователь {data['email']} обновлён.", "success")
            return redirect(url_for("admin.users"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("admin/user_form.html", form=request.form, errors=errors,
                               user=user), 422
    form = dict(user)
    form["is_active"] = "1" if user["is_active"] else ""
    return render_template("admin/user_form.html", form=form, errors={}, user=user)


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
def user_delete(user_id):
    user = _get_user_or_404(user_id)
    if user_id == g.user["id"]:
        flash("Нельзя удалить собственный аккаунт администратора.", "error")
        return redirect(url_for("admin.users"))
    db = get_db()
    for table in ("budgets", "transactions", "categories", "accounts"):
        db.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
    flash(f"Пользователь {user['email']} и все его данные удалены.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/server")
def server():
    db_path = current_app.config["DATABASE"]
    t0 = time.perf_counter()
    get_db().execute("SELECT 1").fetchone()
    ping_ms = (time.perf_counter() - t0) * 1000
    tables = []
    for name in ("users", "accounts", "categories", "transactions", "budgets"):
        cols = query(f"PRAGMA table_info({name})")
        fks = query(f"PRAGMA foreign_key_list({name})")
        tables.append({"name": name, "rows": scalar(f"SELECT COUNT(*) FROM {name}"),
                       "columns": len(cols),
                       "links": ", ".join(sorted({f["table"] for f in fks})) or "—"})
    uptime = int(time.time() - current_app.config["STARTED_AT"])
    info = {
        "status": "online",
        "ping_ms": ping_ms,
        "uptime": f"{uptime // 3600} ч {uptime % 3600 // 60} мин {uptime % 60} с",
        "python": sys.version.split()[0],
        "flask": version("flask"),
        "sqlite": sqlite3.sqlite_version,
        "platform": f"{platform.system()} {platform.release()}",
        "db_path": db_path,
        "db_size": os.path.getsize(db_path) if os.path.exists(db_path) else 0,
        "schema_version": scalar("PRAGMA user_version"),
        "foreign_keys": bool(scalar("PRAGMA foreign_keys")),
        "integrity": scalar("PRAGMA quick_check", default="?"),
        "debug": current_app.debug,
        "server": request.environ.get("SERVER_SOFTWARE", "Werkzeug"),
    }
    return render_template("admin/server.html", info=info, tables=tables)


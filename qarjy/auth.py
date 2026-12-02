"""Authentication: sessions, login / registration / logout, access decorators."""
import functools
import re

from flask import (Blueprint, abort, flash, g, redirect, render_template, request, session,
                   url_for)
from werkzeug.security import check_password_hash

from .db import execute, get_db, query
from .seed import create_starter_data, create_user
from .views import safe_next

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-zА-Яа-я]{2,}$")


# ── current user ────────────────────────────────────────────────────────────────
@bp.before_app_request
def load_logged_in_user():
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return
    user = query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    if user is None or not user["is_active"]:
        session.clear()
        return
    g.user = user


def uid():
    """Id of the signed-in user — every data query is filtered by it."""
    return g.user["id"]


def login_required_bp(blueprint):
    """Protect every route of a blueprint."""
    @blueprint.before_request
    def _require_login():
        if g.user is None:
            flash("Войдите, чтобы открыть личный кабинет.", "info")
            return redirect(url_for("auth.login", next=request.full_path))


def admin_required_bp(blueprint):
    @blueprint.before_request
    def _require_admin():
        if g.user is None:
            return redirect(url_for("auth.login", next=request.full_path))
        if g.user["role"] != "admin":
            abort(403)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)
    return wrapped


# ── validation ──────────────────────────────────────────────────────────────────
def validate_name(name, errors):
    if not name:
        errors["name"] = "Имя: обязательное поле"
    elif not 2 <= len(name) <= 40:
        errors["name"] = "Имя: от 2 до 40 символов"


def validate_email(email, errors, current_id=None):
    if not email:
        errors["email"] = "Email: обязательное поле"
    elif len(email) > 120 or not EMAIL_RE.match(email):
        errors["email"] = "Введите email в формате name@example.com"
    elif query("SELECT 1 FROM users WHERE email = ? AND id IS NOT ?",
               (email.lower(), current_id), one=True):
        errors["email"] = "Этот email уже зарегистрирован"


def validate_password(password, confirm, errors, field="password"):
    if not password:
        errors[field] = "Пароль: обязательное поле"
    elif len(password) < 6:
        errors[field] = "Пароль: минимум 6 символов"
    elif len(password) > 128:
        errors[field] = "Пароль: максимум 128 символов"
    elif not (re.search(r"[A-Za-zА-Яа-я]", password) and re.search(r"\d", password)):
        errors[field] = "Пароль должен содержать хотя бы одну букву и одну цифру"
    elif password != confirm:
        errors["confirm"] = "Пароли не совпадают"


def _start_session(user):
    session.clear()
    session["user_id"] = user["id"]
    session.permanent = True
    execute("UPDATE users SET last_login_at = datetime('now','localtime') WHERE id = ?",
            (user["id"],))


def _home_for(user):
    return url_for("admin.index") if user["role"] == "admin" else url_for("dashboard.index")


# ── routes ──────────────────────────────────────────────────────────────────────
@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(_home_for(g.user))
    form, errors = {"email": ""}, {}
    if request.method == "POST":
        form = {"email": (request.form.get("email") or "").strip()}
        password = request.form.get("password") or ""
        if not form["email"]:
            errors["email"] = "Введите email"
        if not password:
            errors["password"] = "Введите пароль"
        if not errors:
            user = query("SELECT * FROM users WHERE email = ?", (form["email"].lower(),), one=True)
            if user is None or not check_password_hash(user["password_hash"], password):
                errors["password"] = "Неверный email или пароль"
            elif not user["is_active"]:
                errors["email"] = "Аккаунт заблокирован администратором"
            else:
                _start_session(user)
                flash(f"С возвращением, {user['name']}!", "success")
                return redirect(safe_next("dashboard.index") if request.values.get("next")
                                else _home_for(user))
        flash("Не удалось войти — проверьте данные.", "error")
        return render_template("auth/login.html", form=form, errors=errors), 401
    return render_template("auth/login.html", form=form, errors=errors)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(_home_for(g.user))
    form, errors = {"name": "", "email": ""}, {}
    if request.method == "POST":
        form = {"name": (request.form.get("name") or "").strip(),
                "email": (request.form.get("email") or "").strip()}
        password = request.form.get("password") or ""
        validate_name(form["name"], errors)
        validate_email(form["email"], errors)
        validate_password(password, request.form.get("confirm") or "", errors)
        if not request.form.get("agree"):
            errors["agree"] = "Подтвердите согласие с правилами сервиса"
        if not errors:
            db = get_db()
            user_id = create_user(db, form["name"], form["email"], password)
            create_starter_data(db, user_id)
            db.commit()
            _start_session(query("SELECT * FROM users WHERE id = ?", (user_id,), one=True))
            flash("Аккаунт создан! Мы добавили базовые категории и счёт «Наличные».", "success")
            return redirect(url_for("dashboard.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("auth/register.html", form=form, errors=errors), 422
    return render_template("auth/register.html", form=form, errors=errors)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("public.landing"))

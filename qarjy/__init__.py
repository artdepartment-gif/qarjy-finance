"""Qarjy — Personal Finance Management System (Flask + SQLite)."""
import os
import secrets
import sqlite3
import time
from datetime import date, timedelta

from flask import Flask, abort, render_template, request, session
from werkzeug.exceptions import HTTPException

from . import db, utils


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config["STARTED_AT"] = time.time()
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "qarjy-dev-secret-change-me"),
        DATABASE=os.path.join(app.instance_path, "qarjy.sqlite3"),
        SEED_DEMO=True,
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        CSRF_ENABLED=True,
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    with app.app_context():
        db.init_db()
        if app.config["SEED_DEMO"]:
            from .seed import seed_if_empty
            seed_if_empty(db.get_db())

    _register_filters(app)
    _register_security(app)
    _register_errors(app)

    from . import auth
    from .views import accounts, admin, budgets, categories, dashboard, profile, public, transactions
    for bp in (auth.bp, public.bp, dashboard.bp, transactions.bp, categories.bp, accounts.bp,
               budgets.bp, profile.bp, admin.bp):
        app.register_blueprint(bp)

    return app


def _register_filters(app):
    app.jinja_env.filters.update(
        money=utils.fmt_money,
        compact=utils.fmt_compact,
        rudate=utils.fmt_date,
        rudate_long=utils.fmt_date_long,
    )

    @app.context_processor
    def inject_globals():
        return {
            "ACCOUNT_KINDS": utils.ACCOUNT_KINDS,
            "TYPE_LABELS": utils.TYPE_LABELS,
            "PALETTE": utils.PALETTE,
            "CATEGORY_ICONS": utils.CATEGORY_ICONS,
            "plural": utils.plural,
            "today_iso": date.today().isoformat(),
            "csrf_token": _csrf_token,
        }


def _csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def _register_security(app):
    @app.before_request
    def check_csrf():
        if request.method == "POST" and app.config["CSRF_ENABLED"]:
            sent = request.form.get("csrf_token", "")
            if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
                abort(400, description="csrf")


def _register_errors(app):
    messages = {
        400: ("Некорректный запрос", "Форма устарела или данные пришли в неверном виде. "
                                     "Обновите страницу и попробуйте ещё раз."),
        403: ("Доступ запрещён", "Этот раздел доступен только администратору."),
        404: ("Страница не найдена", "Возможно, запись уже удалили или ссылка набрана с ошибкой."),
        405: ("Действие недоступно", "Этот адрес не поддерживает такой тип запроса."),
        500: ("Что-то пошло не так", "На сервере произошла ошибка. Мы уже в курсе — "
                                     "попробуйте повторить действие чуть позже."),
    }

    def render_error(code, detail=None):
        title, text = messages.get(code, messages[500])
        if code == 400 and detail == "csrf":
            text = "Сессия формы истекла. Обновите страницу и отправьте форму ещё раз."
        return render_template("errors/error.html", code=code, title=title, text=text), code

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return render_error(exc.code or 500, getattr(exc, "description", None))

    @app.errorhandler(sqlite3.Error)
    def db_error(exc):
        app.logger.exception("Database error: %s", exc)
        title, text = "Ошибка базы данных", (
            "Не удалось выполнить операцию с базой данных. Данные не изменены — "
            "проверьте введённые значения и попробуйте ещё раз.")
        return render_template("errors/error.html", code=500, title=title, text=text), 500

    @app.errorhandler(Exception)
    def unhandled(exc):
        if isinstance(exc, HTTPException):
            return http_error(exc)
        app.logger.exception("Unhandled error: %s", exc)
        return render_error(500)

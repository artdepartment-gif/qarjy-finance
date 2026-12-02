"""Database layer: one SQLite connection per request, plain SQL helpers."""
import sqlite3
from pathlib import Path

import click
from flask import current_app, g

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def _unicode_lower(value):
    """SQLite's LOWER() only handles ASCII — this one also handles Cyrillic/Kazakh."""
    return value.lower() if isinstance(value, str) else value


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("ULOWER", 1, _unicode_lower, deterministic=True)
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    db.commit()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    if one:
        return rows[0] if rows else None
    return rows


def scalar(sql, args=(), default=0):
    row = query(sql, args, one=True)
    if row is None or row[0] is None:
        return default
    return row[0]


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


# ── CLI commands: flask --app run init-db / seed-db / reset-db ─────────────────
@click.command("init-db")
def init_db_command():
    """Create tables if they do not exist."""
    init_db()
    click.echo("✔ База данных готова.")


@click.command("seed-db")
def seed_db_command():
    """Fill an empty database with demo data."""
    from .seed import seed_if_empty

    added = seed_if_empty(get_db())
    click.echo("✔ Демо-данные добавлены." if added else "База уже содержит данные — пропускаю.")


@click.command("reset-db")
@click.confirmation_option(prompt="Удалить ВСЕ данные и заново заполнить демо-данными?")
def reset_db_command():
    """Drop everything and recreate with demo data."""
    from .seed import seed_if_empty

    db = get_db()
    db.executescript(
        "DROP TABLE IF EXISTS budgets; DROP TABLE IF EXISTS transactions;"
        "DROP TABLE IF EXISTS categories; DROP TABLE IF EXISTS accounts;"
    )
    init_db()
    seed_if_empty(db)
    click.echo("✔ База пересоздана.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_db_command)
    app.cli.add_command(reset_db_command)

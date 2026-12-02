from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..auth import login_required_bp, uid
from ..db import execute, query
from ..utils import month_bounds
from ..validators import validate_category
from . import safe_next

bp = Blueprint("categories", __name__, url_prefix="/categories")
login_required_bp(bp)


def _get_or_404(cat_id):
    row = query("SELECT * FROM categories WHERE id = ? AND user_id = ?", (cat_id, uid()), one=True)
    if row is None:
        abort(404)
    return row


@bp.route("/")
def index():
    today = date.today()
    start, end = month_bounds(today.year, today.month)
    q = (request.args.get("q") or "").strip()[:60]
    params = [start, end, uid()]
    where = "WHERE c.user_id = ?"
    if q:
        where += " AND ULOWER(c.name) LIKE ?"
        params.append(f"%{q.lower()}%")
    rows = query(
        f"""SELECT c.*, COUNT(t.id) AS tx_count,
                   COALESCE(SUM(t.amount), 0) AS total,
                   COALESCE(SUM(CASE WHEN t.date >= ? AND t.date < ? THEN t.amount END), 0) AS month_total,
                   b.monthly_limit
            FROM categories c
            LEFT JOIN transactions t ON t.category_id = c.id
            LEFT JOIN budgets b ON b.category_id = c.id
            {where}
            GROUP BY c.id ORDER BY month_total DESC, c.name""", params)
    expense = [r for r in rows if r["type"] == "expense"]
    income = [r for r in rows if r["type"] == "income"]
    return render_template("categories/list.html", expense=expense, income=income, q=q)


@bp.route("/new", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        data, errors = validate_category(request.form)
        if not errors:
            execute("INSERT INTO categories (user_id, name, type, icon, color) "
                    "VALUES (:user_id, :name, :type, :icon, :color)", {**data, "user_id": uid()})
            flash(f"Категория «{data['name']}» создана.", "success")
            return redirect(safe_next("categories.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("categories/form.html", form=request.form, errors=errors,
                               cat=None), 422
    ctype = request.args.get("type") if request.args.get("type") in ("income", "expense") \
        else "expense"
    form = {"type": ctype, "icon": "shopping_cart", "color": "#4285F4", "name": ""}
    return render_template("categories/form.html", form=form, errors={}, cat=None)


@bp.route("/<int:cat_id>/edit", methods=["GET", "POST"])
def edit(cat_id):
    cat = _get_or_404(cat_id)
    if request.method == "POST":
        data, errors = validate_category(request.form, current_id=cat_id)
        if not errors:
            execute("UPDATE categories SET name=:name, type=:type, icon=:icon, color=:color "
                    "WHERE id=:id AND user_id=:uid", {**data, "id": cat_id, "uid": uid()})
            flash(f"Категория «{data['name']}» обновлена.", "success")
            return redirect(safe_next("categories.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("categories/form.html", form=request.form, errors=errors,
                               cat=cat), 422
    return render_template("categories/form.html", form=dict(cat), errors={}, cat=cat)


@bp.route("/<int:cat_id>/delete", methods=["POST"])
def delete(cat_id):
    cat = _get_or_404(cat_id)
    used = query("SELECT COUNT(*) FROM transactions WHERE category_id = ?", (cat_id,), one=True)[0]
    if used:
        flash(f"Нельзя удалить «{cat['name']}»: к ней привязано операций — {used}. "
              "Сначала удалите их или перенесите в другую категорию.", "error")
        return redirect(safe_next("categories.index"))
    execute("DELETE FROM categories WHERE id = ? AND user_id = ?", (cat_id, uid()))
    flash(f"Категория «{cat['name']}» удалена.", "success")
    return redirect(safe_next("categories.index"))


@bp.route("/<int:cat_id>")
def detail(cat_id):
    cat = _get_or_404(cat_id)
    return redirect(url_for("transactions.index", category=cat["id"]))

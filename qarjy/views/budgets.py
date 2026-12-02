from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request

from ..auth import login_required_bp, uid
from ..db import execute, query
from ..services import budget_rows
from ..utils import month_bounds, month_key, month_title, parse_month, shift_month
from ..validators import validate_budget
from . import safe_next

bp = Blueprint("budgets", __name__, url_prefix="/budgets")
login_required_bp(bp)


def _get_or_404(budget_id):
    row = query("""SELECT b.*, c.name FROM budgets b JOIN categories c ON c.id = b.category_id
                   WHERE b.id = ? AND b.user_id = ?""", (budget_id, uid()), one=True)
    if row is None:
        abort(404)
    return row


def _free_categories(current_category=None):
    return query(
        """SELECT * FROM categories c WHERE c.type = 'expense' AND c.user_id = ?
           AND (c.id NOT IN (SELECT category_id FROM budgets) OR c.id IS ?)
           ORDER BY c.name""", (uid(), current_category))


@bp.route("/")
def index():
    year, month = parse_month(request.args.get("month"))
    start, end = month_bounds(year, month)
    rows = budget_rows(uid(), start, end)
    today = date.today()
    py, pm = shift_month(year, month, -1)
    ny, nm = shift_month(year, month, 1)
    summary = {
        "limit": sum(r["monthly_limit"] for r in rows),
        "spent": sum(r["spent"] for r in rows),
        "over": sum(1 for r in rows if r["status"] == "over"),
    }
    return render_template(
        "budgets/list.html", budgets=rows, summary=summary,
        month=month_key(year, month), month_title=month_title(year, month),
        prev_month=month_key(py, pm),
        next_month=month_key(ny, nm) if (ny, nm) <= (today.year, today.month) else None,
        can_add=bool(_free_categories()),
    )


@bp.route("/new", methods=["GET", "POST"])
def create():
    categories = _free_categories()
    if request.method == "POST":
        data, errors = validate_budget(request.form)
        if not errors:
            execute("INSERT INTO budgets (user_id, category_id, monthly_limit) "
                    "VALUES (:user_id, :category_id, :monthly_limit)", {**data, "user_id": uid()})
            flash("Бюджет создан.", "success")
            return redirect(safe_next("budgets.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("budgets/form.html", form=request.form, errors=errors,
                               categories=categories, budget=None), 422
    if not categories:
        flash("Для всех категорий расходов бюджеты уже заданы. Создайте новую категорию.", "error")
        return redirect(safe_next("budgets.index"))
    form = {"category_id": request.args.get("category", ""), "monthly_limit": ""}
    return render_template("budgets/form.html", form=form, errors={}, categories=categories,
                           budget=None)


@bp.route("/<int:budget_id>/edit", methods=["GET", "POST"])
def edit(budget_id):
    budget = _get_or_404(budget_id)
    categories = _free_categories(budget["category_id"])
    if request.method == "POST":
        data, errors = validate_budget(request.form, current_id=budget_id)
        if not errors:
            execute("UPDATE budgets SET category_id=:category_id, monthly_limit=:monthly_limit "
                    "WHERE id=:id AND user_id=:uid", {**data, "id": budget_id, "uid": uid()})
            flash(f"Бюджет «{budget['name']}» обновлён.", "success")
            return redirect(safe_next("budgets.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("budgets/form.html", form=request.form, errors=errors,
                               categories=categories, budget=budget), 422
    form = {"category_id": str(budget["category_id"]),
            "monthly_limit": f"{budget['monthly_limit']:.2f}".rstrip("0").rstrip(".")}
    return render_template("budgets/form.html", form=form, errors={}, categories=categories,
                           budget=budget)


@bp.route("/<int:budget_id>/delete", methods=["POST"])
def delete(budget_id):
    budget = _get_or_404(budget_id)
    execute("DELETE FROM budgets WHERE id = ? AND user_id = ?", (budget_id, uid()))
    flash(f"Бюджет «{budget['name']}» удалён.", "success")
    return redirect(safe_next("budgets.index"))

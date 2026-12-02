import math
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..auth import login_required_bp, uid
from ..db import execute, query
from ..utils import fmt_money
from ..validators import parse_date, parse_int, validate_transaction
from . import safe_next

bp = Blueprint("transactions", __name__, url_prefix="/transactions")
login_required_bp(bp)

PER_PAGE = 25
SORTS = {
    "date_desc": "t.date DESC, t.id DESC",
    "date_asc": "t.date ASC, t.id ASC",
    "amount_desc": "t.amount DESC, t.date DESC",
    "amount_asc": "t.amount ASC, t.date DESC",
}
SORT_LABELS = {
    "date_desc": "Сначала новые",
    "date_asc": "Сначала старые",
    "amount_desc": "Сумма по убыванию",
    "amount_asc": "Сумма по возрастанию",
}

BASE_SELECT = """
    SELECT t.*, c.name AS category, c.icon, c.color, c.type,
           a.name AS account, a.kind AS account_kind
    FROM transactions t
    JOIN categories c ON c.id = t.category_id
    JOIN accounts  a ON a.id = t.account_id
"""


def _form_options():
    categories = query("SELECT * FROM categories WHERE user_id = ? ORDER BY type DESC, name", (uid(),))
    accounts = query("SELECT * FROM accounts WHERE user_id = ? ORDER BY id", (uid(),))
    return categories, accounts


def _get_or_404(tx_id):
    row = query(BASE_SELECT + " WHERE t.id = ? AND t.user_id = ?", (tx_id, uid()), one=True)
    if row is None:
        abort(404)
    return row


@bp.route("/")
def index():
    args = request.args
    filters = {
        "q": (args.get("q") or "").strip()[:100],
        "type": args.get("type") if args.get("type") in ("income", "expense") else "",
        "category": parse_int(args.get("category")),
        "account": parse_int(args.get("account")),
        "date_from": "",
        "date_to": "",
        "sort": args.get("sort") if args.get("sort") in SORTS else "date_desc",
    }
    date_errors = {}
    filters["date_from"] = parse_date(args.get("date_from"), date_errors, "date_from",
                                      required=False, label="Дата «с»") or ""
    filters["date_to"] = parse_date(args.get("date_to"), date_errors, "date_to",
                                    required=False, label="Дата «по»") or ""
    if filters["date_from"] and filters["date_to"] and filters["date_from"] > filters["date_to"]:
        date_errors["date_to"] = "Дата «по» не может быть раньше даты «с»"
        filters["date_to"] = ""
    for message in date_errors.values():
        flash(message + " — фильтр по дате не применён.", "error")

    where, params = ["t.user_id = ?"], [uid()]
    if filters["q"]:
        where.append("(ULOWER(t.description) LIKE ? OR ULOWER(COALESCE(t.note,'')) LIKE ? "
                     "OR ULOWER(c.name) LIKE ?)")
        params += [f"%{filters['q'].lower()}%"] * 3
    if filters["type"]:
        where.append("c.type = ?")
        params.append(filters["type"])
    if filters["category"]:
        where.append("t.category_id = ?")
        params.append(filters["category"])
    if filters["account"]:
        where.append("t.account_id = ?")
        params.append(filters["account"])
    if filters["date_from"]:
        where.append("t.date >= ?")
        params.append(filters["date_from"])
    if filters["date_to"]:
        where.append("t.date <= ?")
        params.append(filters["date_to"])
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    stats = query(
        "SELECT COUNT(*) AS n,"
        " COALESCE(SUM(CASE WHEN c.type='income' THEN t.amount END),0) AS income,"
        " COALESCE(SUM(CASE WHEN c.type='expense' THEN t.amount END),0) AS expense"
        " FROM transactions t JOIN categories c ON c.id = t.category_id"
        " JOIN accounts a ON a.id = t.account_id" + where_sql, params, one=True)

    pages = max(1, math.ceil(stats["n"] / PER_PAGE))
    page = min(max(parse_int(args.get("page")) or 1, 1), pages)
    rows = query(BASE_SELECT + where_sql + f" ORDER BY {SORTS[filters['sort']]} LIMIT ? OFFSET ?",
                 params + [PER_PAGE, (page - 1) * PER_PAGE])

    # group by day when sorted by date (Google Pay-like list)
    groups = []
    if filters["sort"].startswith("date"):
        for row in rows:
            if not groups or groups[-1]["date"] != row["date"]:
                groups.append({"date": row["date"], "items": [], "net": 0.0})
            groups[-1]["items"].append(row)
            groups[-1]["net"] += row["amount"] if row["type"] == "income" else -row["amount"]
    elif rows:
        groups.append({"date": None, "items": list(rows), "net": None})

    categories, accounts = _form_options()
    active = sum(bool(filters[k]) for k in ("q", "type", "category", "account",
                                            "date_from", "date_to"))
    return render_template(
        "transactions/list.html",
        groups=groups, stats=stats, filters=filters, page=page, pages=pages,
        categories=categories, accounts=accounts, active_filters=active,
        sort_labels=SORT_LABELS,
    )


@bp.route("/new", methods=["GET", "POST"])
def create():
    categories, accounts = _form_options()
    if not accounts or not categories:
        flash("Сначала создайте хотя бы один счёт и одну категорию.", "error")
        return redirect(url_for("accounts.index" if not accounts else "categories.index"))

    if request.method == "POST":
        data, errors = validate_transaction(request.form)
        if not errors:
            execute(
                "INSERT INTO transactions (user_id, account_id, category_id, amount, date, description, note)"
                " VALUES (:user_id, :account_id, :category_id, :amount, :date, :description, :note)",
                {**data, "user_id": uid()})
            kind = "Доход" if request.form.get("type") == "income" else "Операция"
            flash(f"{kind} «{data['description']}» на {fmt_money(data['amount'])} добавлен(а).",
                  "success")
            return redirect(safe_next("transactions.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("transactions/form.html", form=request.form, errors=errors,
                               categories=categories, accounts=accounts, tx=None), 422

    preset_type = request.args.get("type") if request.args.get("type") in ("income", "expense") \
        else "expense"
    form = {"type": preset_type, "date": date.today().isoformat(),
            "account_id": str(accounts[0]["id"])}
    return render_template("transactions/form.html", form=form, errors={},
                           categories=categories, accounts=accounts, tx=None)


@bp.route("/<int:tx_id>/edit", methods=["GET", "POST"])
def edit(tx_id):
    tx = _get_or_404(tx_id)
    categories, accounts = _form_options()
    if request.method == "POST":
        data, errors = validate_transaction(request.form)
        if not errors:
            execute(
                "UPDATE transactions SET account_id=:account_id, category_id=:category_id,"
                " amount=:amount, date=:date, description=:description, note=:note,"
                " updated_at=datetime('now','localtime') WHERE id=:id AND user_id=:uid",
                {**data, "id": tx_id, "uid": uid()})
            flash(f"Изменения в «{data['description']}» сохранены.", "success")
            return redirect(safe_next("transactions.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("transactions/form.html", form=request.form, errors=errors,
                               categories=categories, accounts=accounts, tx=tx), 422

    form = {k: tx[k] for k in tx.keys()}
    form["amount"] = f"{tx['amount']:.2f}".rstrip("0").rstrip(".")
    return render_template("transactions/form.html", form=form, errors={},
                           categories=categories, accounts=accounts, tx=tx)


@bp.route("/<int:tx_id>/delete", methods=["POST"])
def delete(tx_id):
    tx = _get_or_404(tx_id)
    execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (tx_id, uid()))
    flash(f"Операция «{tx['description']}» удалена.", "success")
    return redirect(safe_next("transactions.index"))

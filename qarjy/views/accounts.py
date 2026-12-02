from flask import Blueprint, abort, flash, redirect, render_template, request

from ..auth import login_required_bp, uid
from ..db import execute, query
from ..services import accounts_with_balance
from ..validators import validate_account
from . import safe_next

bp = Blueprint("accounts", __name__, url_prefix="/accounts")
login_required_bp(bp)


def _get_or_404(acc_id):
    row = query("SELECT * FROM accounts WHERE id = ? AND user_id = ?", (acc_id, uid()), one=True)
    if row is None:
        abort(404)
    return row


@bp.route("/")
def index():
    accounts = accounts_with_balance(uid())
    total = sum(a["balance"] for a in accounts)
    return render_template("accounts/list.html", accounts=accounts, total=total)


@bp.route("/new", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        data, errors = validate_account(request.form)
        if not errors:
            execute("INSERT INTO accounts (user_id, name, kind, initial_balance, color) "
                    "VALUES (:user_id, :name, :kind, :initial_balance, :color)",
                    {**data, "user_id": uid()})
            flash(f"Счёт «{data['name']}» добавлен.", "success")
            return redirect(safe_next("accounts.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("accounts/form.html", form=request.form, errors=errors,
                               acc=None), 422
    form = {"kind": "card", "color": "#4285F4", "initial_balance": "0", "name": ""}
    return render_template("accounts/form.html", form=form, errors={}, acc=None)


@bp.route("/<int:acc_id>/edit", methods=["GET", "POST"])
def edit(acc_id):
    acc = _get_or_404(acc_id)
    if request.method == "POST":
        data, errors = validate_account(request.form, current_id=acc_id)
        if not errors:
            execute("UPDATE accounts SET name=:name, kind=:kind, initial_balance=:initial_balance,"
                    " color=:color WHERE id=:id AND user_id=:uid", {**data, "id": acc_id, "uid": uid()})
            flash(f"Счёт «{data['name']}» обновлён.", "success")
            return redirect(safe_next("accounts.index"))
        flash("Проверьте поля формы — некоторые заполнены неверно.", "error")
        return render_template("accounts/form.html", form=request.form, errors=errors,
                               acc=acc), 422
    form = dict(acc)
    form["initial_balance"] = f"{acc['initial_balance']:.2f}".rstrip("0").rstrip(".")
    return render_template("accounts/form.html", form=form, errors={}, acc=acc)


@bp.route("/<int:acc_id>/delete", methods=["POST"])
def delete(acc_id):
    acc = _get_or_404(acc_id)
    used = query("SELECT COUNT(*) FROM transactions WHERE account_id = ?", (acc_id,), one=True)[0]
    if used:
        flash(f"Нельзя удалить «{acc['name']}»: по счёту есть операции — {used}. "
              "Сначала удалите их или перенесите на другой счёт.", "error")
        return redirect(safe_next("accounts.index"))
    execute("DELETE FROM accounts WHERE id = ? AND user_id = ?", (acc_id, uid()))
    flash(f"Счёт «{acc['name']}» удалён.", "success")
    return redirect(safe_next("accounts.index"))

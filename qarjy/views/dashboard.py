from datetime import date, datetime

from flask import Blueprint, render_template, request

from ..auth import login_required_bp, uid
from ..db import query
from ..services import (accounts_with_balance, budget_rows, build_insights, category_breakdown,
                        month_totals, monthly_series)
from ..utils import month_bounds, month_key, month_title, parse_month, pct, shift_month

bp = Blueprint("dashboard", __name__)
login_required_bp(bp)


@bp.route("/dashboard")
def index():
    year, month = parse_month(request.args.get("month"))
    start, end = month_bounds(year, month)

    user_id = uid()
    totals = month_totals(user_id, start, end)
    breakdown = category_breakdown(user_id, start, end)
    budgets = budget_rows(user_id, start, end)
    accounts = accounts_with_balance(user_id)
    series = monthly_series(user_id, year, month)
    recent = query(
        """SELECT t.*, c.name AS category, c.icon, c.color, c.type, a.name AS account
           FROM transactions t
           JOIN categories c ON c.id = t.category_id
           JOIN accounts  a ON a.id = t.account_id
           WHERE t.user_id = ? AND t.date >= ? AND t.date < ?
           ORDER BY t.date DESC, t.id DESC LIMIT 7""", (user_id, start, end))

    today = date.today()
    hour = datetime.now().hour
    hour_greeting = ("Доброе утро" if 5 <= hour < 12 else
                     "Добрый день" if 12 <= hour < 18 else
                     "Добрый вечер" if 18 <= hour < 23 else "Доброй ночи")

    chart = {
        "series": series,
        "donut": [{"name": r["name"], "color": r["color"], "value": round(r["total"], 2)}
                  for r in breakdown],
    }
    py, pm = shift_month(year, month, -1)
    ny, nm = shift_month(year, month, 1)
    return render_template(
        "dashboard.html",
        greeting=hour_greeting,
        month=month_key(year, month),
        month_title=month_title(year, month),
        prev_month=month_key(py, pm),
        next_month=month_key(ny, nm) if (ny, nm) <= (today.year, today.month) else None,
        is_current=(year, month) == (today.year, today.month),
        totals=totals,
        savings_rate=pct(totals["net"], totals["income"]) if totals["income"] else None,
        total_balance=sum(a["balance"] for a in accounts),
        accounts=accounts,
        breakdown=breakdown[:6],
        budgets=budgets,
        recent=recent,
        insights=build_insights(user_id, year, month, totals, breakdown, budgets),
        chart=chart,
    )

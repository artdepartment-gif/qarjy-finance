"""Read-side queries and analytics shared by several pages."""
import calendar
from datetime import date

from .db import query, scalar
from .utils import (MONTHS_GEN, MONTHS_SHORT, fmt_money, month_bounds, pct, shift_month)

BALANCE_SQL = """
    SELECT a.*,
           a.initial_balance + COALESCE(SUM(CASE WHEN c.type = 'income' THEN t.amount
                                                 ELSE -t.amount END), 0) AS balance,
           COUNT(t.id) AS tx_count
    FROM accounts a
    LEFT JOIN transactions t ON t.account_id = a.id
    LEFT JOIN categories  c ON c.id = t.category_id
    WHERE a.user_id = ?
    GROUP BY a.id
    ORDER BY a.id
"""


def accounts_with_balance(user_id):
    return query(BALANCE_SQL, (user_id,))


def month_totals(user_id, start, end):
    rows = query(
        """SELECT c.type, SUM(t.amount) AS total, COUNT(*) AS n
           FROM transactions t JOIN categories c ON c.id = t.category_id
           WHERE t.user_id = ? AND t.date >= ? AND t.date < ? GROUP BY c.type""",
        (user_id, start, end))
    out = {"income": 0.0, "expense": 0.0, "count": 0}
    for r in rows:
        out[r["type"]] = r["total"] or 0.0
        out["count"] += r["n"]
    out["net"] = out["income"] - out["expense"]
    return out


def category_breakdown(user_id, start, end, ctype="expense"):
    return query(
        """SELECT c.id, c.name, c.icon, c.color, SUM(t.amount) AS total, COUNT(t.id) AS n
           FROM transactions t JOIN categories c ON c.id = t.category_id
           WHERE t.user_id = ? AND c.type = ? AND t.date >= ? AND t.date < ?
           GROUP BY c.id ORDER BY total DESC""", (user_id, ctype, start, end))


def monthly_series(user_id, year, month, months=6):
    first_y, first_m = shift_month(year, month, -(months - 1))
    start, _ = month_bounds(first_y, first_m)
    _, end = month_bounds(year, month)
    rows = query(
        """SELECT substr(t.date, 1, 7) AS ym, c.type, SUM(t.amount) AS total
           FROM transactions t JOIN categories c ON c.id = t.category_id
           WHERE t.user_id = ? AND t.date >= ? AND t.date < ? GROUP BY ym, c.type""",
        (user_id, start, end))
    data = {(r["ym"], r["type"]): r["total"] for r in rows}
    series = []
    for i in range(months):
        y, m = shift_month(first_y, first_m, i)
        key = f"{y:04d}-{m:02d}"
        series.append({
            "key": key,
            "label": MONTHS_SHORT[m - 1],
            "income": round(data.get((key, "income"), 0), 2),
            "expense": round(data.get((key, "expense"), 0), 2),
        })
    return series


def budget_rows(user_id, start, end):
    rows = query(
        """SELECT b.id, b.monthly_limit, c.id AS category_id, c.name, c.icon, c.color,
                  COALESCE((SELECT SUM(t.amount) FROM transactions t
                            WHERE t.category_id = c.id AND t.date >= ? AND t.date < ?), 0) AS spent
           FROM budgets b JOIN categories c ON c.id = b.category_id
           WHERE b.user_id = ?
           ORDER BY c.name""", (start, end, user_id))
    out = []
    for r in rows:
        used = pct(r["spent"], r["monthly_limit"])
        status = "over" if r["spent"] > r["monthly_limit"] else ("warn" if used >= 80 else "ok")
        out.append({**dict(r), "used": used, "left": r["monthly_limit"] - r["spent"],
                    "status": status})
    return out


def build_insights(user_id, year, month, totals, breakdown, budgets):
    """Rule-based hints shown in the Gemini-style card. No external AI involved."""
    today = date.today()
    is_current = (year, month) == (today.year, today.month)
    tips = []

    if breakdown and totals["expense"]:
        top = breakdown[0]
        tips.append({
            "icon": top["icon"], "tone": "info",
            "title": f"Главная статья — «{top['name']}»",
            "text": f"{pct(top['total'], totals['expense'])}% расходов месяца, "
                    f"{fmt_money(top['total'])}.",
        })

    # compare with the previous month (same period if the month is still running)
    py, pm = shift_month(year, month, -1)
    pstart, pend = month_bounds(py, pm)
    period = ""
    if is_current:
        days_prev = calendar.monthrange(py, pm)[1]
        same_day = date(py, pm, min(today.day, days_prev))
        pend = date.fromordinal(same_day.toordinal() + 1).isoformat()
        period = " за тот же период"
    prev_exp = scalar(
        """SELECT SUM(t.amount) FROM transactions t JOIN categories c ON c.id = t.category_id
           WHERE t.user_id = ? AND c.type = 'expense' AND t.date >= ? AND t.date < ?""",
        (user_id, pstart, pend))
    if prev_exp and totals["expense"]:
        change = round((totals["expense"] - prev_exp) / prev_exp * 100)
        if change > 5:
            tips.append({"icon": "trending_up", "tone": "warn",
                         "title": f"Расходы выросли на {change}%",
                         "text": f"Чем{period} в прошлом месяце: "
                                 f"{fmt_money(totals['expense'])} против {fmt_money(prev_exp)}."})
        elif change < -5:
            tips.append({"icon": "trending_down", "tone": "good",
                         "title": f"Тратите на {abs(change)}% меньше",
                         "text": f"Чем{period} в прошлом месяце — отличный темп, так держать."})

    over = [b for b in budgets if b["status"] == "over"]
    warn = [b for b in budgets if b["status"] == "warn"]
    if over:
        b = max(over, key=lambda x: x["spent"] - x["monthly_limit"])
        tips.append({"icon": "error", "tone": "bad",
                     "title": f"Бюджет «{b['name']}» превышен",
                     "text": f"Перерасход {fmt_money(b['spent'] - b['monthly_limit'])} "
                             f"при лимите {fmt_money(b['monthly_limit'])}."})
    elif warn:
        b = max(warn, key=lambda x: x["used"])
        tips.append({"icon": "hourglass_bottom", "tone": "warn",
                     "title": f"«{b['name']}»: {b['used']}% лимита",
                     "text": f"До конца месяца осталось {fmt_money(b['left'])}."})

    if totals["income"]:
        rate = round(totals["net"] / totals["income"] * 100)
        if rate >= 20:
            tips.append({"icon": "savings", "tone": "good",
                         "title": f"Вы сохраняете {rate}% дохода",
                         "text": "Это выше рекомендуемых 20% — хорошая финансовая подушка."})
        elif rate < 0:
            tips.append({"icon": "warning", "tone": "bad",
                         "title": "Расходы больше доходов",
                         "text": f"Разница {fmt_money(-totals['net'])}. "
                                 "Проверьте самые крупные категории."})

    if is_current and totals["expense"]:
        days = calendar.monthrange(year, month)[1]
        forecast = totals["expense"] / today.day * days
        tips.append({"icon": "query_stats", "tone": "info",
                     "title": f"Прогноз на месяц ≈ {fmt_money(round(forecast, -2))}",
                     "text": f"В среднем {fmt_money(round(totals['expense'] / today.day))} в день."})

    return tips[:4]

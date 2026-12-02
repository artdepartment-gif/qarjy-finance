"""Formatting helpers, dictionaries and month arithmetic."""
from datetime import date, datetime, timedelta

MONTHS_NOM = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
              "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
MONTHS_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня",
              "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MONTHS_SHORT = ["янв", "фев", "мар", "апр", "май", "июн",
                "июл", "авг", "сен", "окт", "ноя", "дек"]
WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]

# Material Symbols that can be picked for a category
CATEGORY_ICONS = [
    "shopping_cart", "restaurant", "local_cafe", "directions_bus", "local_taxi",
    "home", "bolt", "wifi", "smartphone", "movie", "sports_esports", "fitness_center",
    "medical_services", "school", "checkroom", "flight", "pets", "redeem",
    "child_care", "spa", "build", "subscriptions", "payments", "work",
    "laptop_mac", "trending_up", "savings", "currency_exchange", "volunteer_activism", "category",
]

# Google palette + Gemini accents
PALETTE = [
    "#4285F4", "#1A73E8", "#9B72CB", "#A142F4", "#D96570", "#EA4335",
    "#F538A0", "#FA7B17", "#FBBC04", "#34A853", "#12B5CB", "#5F6368",
]

ACCOUNT_KINDS = {
    "card": {"label": "Карта", "icon": "credit_card"},
    "cash": {"label": "Наличные", "icon": "payments"},
    "savings": {"label": "Накопления", "icon": "savings"},
    "deposit": {"label": "Депозит", "icon": "account_balance"},
}

TYPE_LABELS = {"income": "Доход", "expense": "Расход"}

NBSP = " "  # narrow no-break space — thousands separator


def fmt_money(value, sign=False, currency=True):
    value = float(value or 0)
    negative = value < 0
    text = f"{abs(value):,.2f}"
    if text.endswith(".00"):
        text = text[:-3]
    text = text.replace(",", NBSP).replace(".", ",")
    prefix = "−" if negative else ("+" if sign and value > 0 else "")
    return f"{prefix}{text}{NBSP}₸" if currency else f"{prefix}{text}"


def fmt_compact(value):
    """1 250 000 → 1,25 млн ₸ (for chart axes / small labels)."""
    value = float(value or 0)
    a = abs(value)
    if a >= 1_000_000:
        text = f"{value / 1_000_000:.2f}".rstrip("0").rstrip(".") + " млн"
    elif a >= 1_000:
        text = f"{value / 1_000:.1f}".rstrip("0").rstrip(".") + " тыс"
    else:
        text = f"{value:.0f}"
    return text.replace(".", ",") + f"{NBSP}₸"


def to_date(value):
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def fmt_date(value, relative=True, with_year=None):
    d = to_date(value)
    today = date.today()
    if relative:
        if d == today:
            return "Сегодня"
        if d == today - timedelta(days=1):
            return "Вчера"
    show_year = with_year if with_year is not None else d.year != today.year
    text = f"{d.day} {MONTHS_GEN[d.month - 1]}"
    return f"{text} {d.year}" if show_year else text


def fmt_date_long(value):
    d = to_date(value)
    label = fmt_date(d)
    if label in ("Сегодня", "Вчера"):
        return f"{label}, {d.day} {MONTHS_GEN[d.month - 1]}"
    return f"{label}, {WEEKDAYS[d.weekday()]}"


# ── month arithmetic ────────────────────────────────────────────────────────────
def parse_month(raw):
    """'2026-12' → (2026, 12). Falls back to the current month on bad input."""
    try:
        d = datetime.strptime(raw or "", "%Y-%m")
        if 2000 <= d.year <= 2100:
            return d.year, d.month
    except ValueError:
        pass
    today = date.today()
    return today.year, today.month


def shift_month(year, month, delta):
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def month_bounds(year, month):
    start = date(year, month, 1)
    ny, nm = shift_month(year, month, 1)
    return start.isoformat(), date(ny, nm, 1).isoformat()


def month_key(year, month):
    return f"{year:04d}-{month:02d}"


def month_title(year, month):
    return f"{MONTHS_NOM[month - 1]} {year}"


def pct(part, whole):
    return round(part / whole * 100) if whole else 0


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many

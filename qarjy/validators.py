"""Server-side form validation.

Each validate_* function returns (clean_data, errors):
  * clean_data — dict with typed values ready for SQL
  * errors     — dict {field_name: "human readable message"}; empty when valid
"""
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from flask import g

from .db import query
from .utils import ACCOUNT_KINDS, CATEGORY_ICONS, PALETTE, to_date

HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
MAX_AMOUNT = Decimal("1000000000")


def _uid():
    return g.user["id"]


def _text(form, field):
    return (form.get(field) or "").strip()


def parse_amount(raw, errors, field="amount", *, allow_zero=False, allow_negative=False,
                 label="Сумма"):
    raw = (raw or "").strip()
    cleaned = re.sub(r"[\s  ₸]", "", raw).replace(",", ".")
    if not cleaned:
        errors[field] = f"{label}: обязательное поле"
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        errors[field] = f"{label} должна быть числом, например 12500 или 990,50"
        return None
    if not value.is_finite():
        errors[field] = f"{label} должна быть числом"
        return None
    if value.as_tuple().exponent < -2:
        errors[field] = "Не больше двух знаков после запятой"
        return None
    if value < 0 and not allow_negative:
        errors[field] = f"{label} не может быть отрицательной"
        return None
    if value == 0 and not allow_zero:
        errors[field] = f"{label} должна быть больше нуля"
        return None
    if abs(value) > MAX_AMOUNT:
        errors[field] = "Слишком большое значение — максимум 1 000 000 000 ₸"
        return None
    return float(value)


def parse_date(raw, errors, field="date", *, required=True, label="Дата"):
    raw = (raw or "").strip()
    if not raw:
        if required:
            errors[field] = f"{label}: обязательное поле"
        return None
    try:
        value = to_date(raw)
    except ValueError:
        errors[field] = f"{label} указана неверно — используйте формат ГГГГ-ММ-ДД"
        return None
    if value.year < 2000:
        errors[field] = f"{label} не может быть раньше 2000 года"
        return None
    if value > date.today() + timedelta(days=366):
        errors[field] = f"{label} слишком далеко в будущем"
        return None
    return value.isoformat()


def parse_int(raw):
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _length(value, field, errors, label, lo, hi, required=True):
    if not value:
        if required:
            errors[field] = f"{label}: обязательное поле"
        return
    if len(value) < lo:
        errors[field] = f"{label}: минимум {lo} символа"
    elif len(value) > hi:
        errors[field] = f"{label}: максимум {hi} символов"


# ── Transactions ────────────────────────────────────────────────────────────────
def validate_transaction(form):
    errors = {}
    description = _text(form, "description")
    note = _text(form, "note")
    _length(description, "description", errors, "Описание", 2, 120)
    if len(note) > 500:
        errors["note"] = "Заметка: максимум 500 символов"

    amount = parse_amount(form.get("amount"), errors)
    tx_date = parse_date(form.get("date"), errors)

    category_id = parse_int(form.get("category_id"))
    category = None
    if category_id is None:
        errors["category_id"] = "Выберите категорию"
    else:
        category = query("SELECT id, type FROM categories WHERE id = ? AND user_id = ?",
                         (category_id, _uid()), one=True)
        if category is None:
            errors["category_id"] = "Такой категории нет — возможно, её удалили"

    tx_type = form.get("type")
    if category is not None and tx_type in ("income", "expense") and category["type"] != tx_type:
        errors["category_id"] = "Категория не подходит к выбранному типу операции"

    account_id = parse_int(form.get("account_id"))
    if account_id is None:
        errors["account_id"] = "Выберите счёт"
    elif query("SELECT 1 FROM accounts WHERE id = ? AND user_id = ?",
               (account_id, _uid()), one=True) is None:
        errors["account_id"] = "Такого счёта нет — возможно, его удалили"

    data = {
        "description": description,
        "note": note or None,
        "amount": amount,
        "date": tx_date,
        "category_id": category_id,
        "account_id": account_id,
    }
    return data, errors


# ── Categories ──────────────────────────────────────────────────────────────────
def validate_category(form, current_id=None):
    errors = {}
    name = _text(form, "name")
    ctype = form.get("type")
    icon = form.get("icon") or "category"
    color = (form.get("color") or "").strip()

    _length(name, "name", errors, "Название", 2, 40)
    if ctype not in ("income", "expense"):
        errors["type"] = "Выберите тип: доход или расход"
    if icon not in CATEGORY_ICONS:
        errors["icon"] = "Выберите иконку из списка"
    if not HEX_COLOR.match(color):
        errors["color"] = "Цвет должен быть в формате #RRGGBB"

    if "name" not in errors and "type" not in errors:
        dup = query(
            "SELECT id FROM categories WHERE ULOWER(name) = ? AND type = ? AND id IS NOT ? "
            "AND user_id = ?", (name.lower(), ctype, current_id, _uid()), one=True,
        )
        if dup:
            errors["name"] = "Категория с таким названием уже есть"

    if current_id is not None and "type" not in errors:
        old = query("SELECT type FROM categories WHERE id = ?", (current_id,), one=True)
        if old and old["type"] != ctype:
            used = query("SELECT COUNT(*) FROM transactions WHERE category_id = ?",
                         (current_id,), one=True)[0]
            if used:
                errors["type"] = (f"Нельзя сменить тип: в категории уже {used} операц. "
                                  "Иначе доходы превратятся в расходы.")

    return {"name": name, "type": ctype, "icon": icon, "color": color.upper()}, errors


# ── Accounts ────────────────────────────────────────────────────────────────────
def validate_account(form, current_id=None):
    errors = {}
    name = _text(form, "name")
    kind = form.get("kind")
    color = (form.get("color") or "").strip()
    _length(name, "name", errors, "Название", 2, 40)
    if kind not in ACCOUNT_KINDS:
        errors["kind"] = "Выберите тип счёта"
    if not HEX_COLOR.match(color):
        errors["color"] = "Цвет должен быть в формате #RRGGBB"
    balance = parse_amount(form.get("initial_balance") or "0", errors, "initial_balance",
                           allow_zero=True, allow_negative=True, label="Начальный баланс")
    if "name" not in errors:
        dup = query("SELECT id FROM accounts WHERE ULOWER(name) = ? AND id IS NOT ? AND user_id = ?",
                    (name.lower(), current_id, _uid()), one=True)
        if dup:
            errors["name"] = "Счёт с таким названием уже есть"
    return {"name": name, "kind": kind, "color": color.upper(), "initial_balance": balance}, errors


# ── Budgets ─────────────────────────────────────────────────────────────────────
def validate_budget(form, current_id=None):
    errors = {}
    category_id = parse_int(form.get("category_id"))
    limit = parse_amount(form.get("monthly_limit"), errors, "monthly_limit", label="Лимит")
    if category_id is None:
        errors["category_id"] = "Выберите категорию расходов"
    else:
        cat = query("SELECT type FROM categories WHERE id = ? AND user_id = ?",
                    (category_id, _uid()), one=True)
        if cat is None:
            errors["category_id"] = "Такой категории нет"
        elif cat["type"] != "expense":
            errors["category_id"] = "Бюджет можно задать только для категории расходов"
        else:
            dup = query("SELECT id FROM budgets WHERE category_id = ? AND id IS NOT ?",
                        (category_id, current_id), one=True)
            if dup:
                errors["category_id"] = "Для этой категории бюджет уже задан — отредактируйте его"
    return {"category_id": category_id, "monthly_limit": limit}, errors


__all__ = [
    "validate_transaction", "validate_category", "validate_account", "validate_budget",
    "parse_date", "parse_int", "PALETTE", "CATEGORY_ICONS",
]

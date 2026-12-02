"""Demo data: 3 accounts, 15 categories, ~6 months of realistic transactions, 5 budgets.

Dates are generated relative to *today*, so the dashboard always looks alive.
Runs only when the database is empty — your own records are never overwritten.
"""
import random
from datetime import date, timedelta

from .utils import shift_month

ACCOUNTS = [
    ("Kaspi Gold", "card", 85000, "#EA4335"),
    ("Наличные", "cash", 30000, "#34A853"),
    ("Накопления", "savings", 400000, "#9B72CB"),
]

CATEGORIES = [
    # name, type, icon, color
    ("Продукты", "expense", "shopping_cart", "#34A853"),
    ("Кафе и рестораны", "expense", "restaurant", "#FA7B17"),
    ("Кофе", "expense", "local_cafe", "#D96570"),
    ("Транспорт", "expense", "directions_bus", "#12B5CB"),
    ("Такси", "expense", "local_taxi", "#FBBC04"),
    ("Аренда жилья", "expense", "home", "#4285F4"),
    ("Коммунальные услуги", "expense", "bolt", "#A142F4"),
    ("Связь и интернет", "expense", "wifi", "#1A73E8"),
    ("Развлечения", "expense", "movie", "#F538A0"),
    ("Здоровье", "expense", "medical_services", "#EA4335"),
    ("Одежда", "expense", "checkroom", "#9B72CB"),
    ("Образование", "expense", "school", "#5F6368"),
    ("Зарплата", "income", "work", "#34A853"),
    ("Фриланс", "income", "laptop_mac", "#4285F4"),
    ("Кэшбэк", "income", "redeem", "#FBBC04"),
    ("Проценты по вкладу", "income", "savings", "#9B72CB"),
]

BUDGETS = [
    ("Продукты", 90000),
    ("Кафе и рестораны", 35000),
    ("Такси", 15000),
    ("Развлечения", 25000),
    ("Одежда", 40000),
]

SHOPS = ["Magnum", "Small", "Galmart", "Anvar", "Арзан", "Рынок"]
CAFES = ["Rumi", "Del Papa", "Тюбетейка", "Бахандi", "Kitchen", "Navat"]
COFFEE = ["Coffee Boom", "Starbucks", "Кофейня у дома", "Zebra Coffee"]
FUN = ["Кинотеатр", "Боулинг", "Концерт", "Steam", "Музей", "Квиз"]
HEALTH = ["Аптека", "Стоматолог", "Анализы"]
CLOTHES = ["Zara", "LC Waikiki", "Кроссовки", "Uniqlo"]
EDU = ["Курс по UX/UI", "Книги", "Английский язык", "Coursera"]
FREELANCE = ["Логотип для кофейни", "Дизайн баннеров", "Лендинг для клиента", "Презентация"]


def seed_if_empty(db):
    if db.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]:
        return False

    rnd = random.Random(2026)
    acc = {}
    for name, kind, bal, color in ACCOUNTS:
        acc[name] = db.execute(
            "INSERT INTO accounts (name, kind, initial_balance, color) VALUES (?,?,?,?)",
            (name, kind, bal, color)).lastrowid
    cat = {}
    for name, ctype, icon, color in CATEGORIES:
        cat[name] = db.execute(
            "INSERT INTO categories (name, type, icon, color) VALUES (?,?,?,?)",
            (name, ctype, icon, color)).lastrowid
    for name, limit in BUDGETS:
        db.execute("INSERT INTO budgets (category_id, monthly_limit) VALUES (?,?)",
                   (cat[name], limit))

    today = date.today()
    rows = []

    def add(d, category, amount, description, account="Kaspi Gold", note=None):
        if d <= today:
            rows.append((acc[account], cat[category], round(amount, -1) or amount,
                         d.isoformat(), description, note))

    def day(y, m, d):
        # clamp to month length
        while True:
            try:
                return date(y, m, d)
            except ValueError:
                d -= 1

    for back in range(5, -1, -1):
        y, m = shift_month(today.year, today.month, -back)
        add(day(y, m, 1), "Зарплата", 480000, "Зарплата", note="Основная работа")
        add(day(y, m, 2), "Аренда жилья", 180000, "Аренда квартиры")
        add(day(y, m, 10), "Коммунальные услуги", rnd.randint(14, 26) * 1000, "Свет, вода, газ")
        add(day(y, m, 12), "Связь и интернет", 7990, "Мобильная связь + интернет")
        add(day(y, m, 28), "Проценты по вкладу", 400000 * 0.14 / 12, "Капитализация процентов",
            "Накопления")
        add(day(y, m, 18), "Кэшбэк", rnd.randint(3, 9) * 1000, "Кэшбэк за покупки")
        if rnd.random() < 0.7:
            add(day(y, m, rnd.randint(8, 26)), "Фриланс", rnd.randint(6, 18) * 10000,
                rnd.choice(FREELANCE), note="Оплата от клиента")
        add(day(y, m, 15), "Фриланс", rnd.randint(2, 4) * 10000, "Частный заказ",
            "Наличные", note="Оплата наличными")
        # weekly bazaar run paid in cash
        add(day(y, m, 6), "Продукты", rnd.randint(9, 14) * 1000, "Закупка на неделю", "Наличные")

        for _ in range(rnd.randint(7, 10)):
            add(day(y, m, rnd.randint(1, 28)), "Продукты", rnd.randint(25, 160) * 100,
                rnd.choice(SHOPS))
        for _ in range(rnd.randint(3, 6)):
            add(day(y, m, rnd.randint(1, 28)), "Кафе и рестораны", rnd.randint(30, 120) * 100,
                rnd.choice(CAFES))
        for _ in range(rnd.randint(5, 9)):
            add(day(y, m, rnd.randint(1, 28)), "Кофе", rnd.randint(9, 22) * 100,
                rnd.choice(COFFEE), rnd.choice(["Kaspi Gold", "Наличные"]))
        add(day(y, m, 3), "Транспорт", 4000, "Проездной ONAY")
        for _ in range(rnd.randint(2, 5)):
            add(day(y, m, rnd.randint(1, 28)), "Такси", rnd.randint(12, 45) * 100, "Yandex Go")
        for _ in range(rnd.randint(1, 3)):
            add(day(y, m, rnd.randint(1, 28)), "Развлечения", rnd.randint(25, 110) * 100,
                rnd.choice(FUN))
        if rnd.random() < 0.5:
            add(day(y, m, rnd.randint(1, 28)), "Здоровье", rnd.randint(30, 250) * 100,
                rnd.choice(HEALTH))
        if rnd.random() < 0.55:
            add(day(y, m, rnd.randint(1, 28)), "Одежда", rnd.randint(80, 350) * 100,
                rnd.choice(CLOTHES))
        if rnd.random() < 0.4:
            add(day(y, m, rnd.randint(1, 28)), "Образование", rnd.randint(50, 250) * 100,
                rnd.choice(EDU))

    # make sure the current month has something fresh to show
    add(today, "Кофе", 1490, "Coffee Boom", note="Латте на овсяном")
    add(today - timedelta(days=1), "Продукты", 12840, "Magnum")

    rows.sort(key=lambda r: r[3])
    db.executemany(
        "INSERT INTO transactions (account_id, category_id, amount, date, description, note) "
        "VALUES (?,?,?,?,?,?)", rows)
    db.commit()
    return True

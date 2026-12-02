"""Demo data: admin + 3 clients; the main demo client has 6 months of realistic history.

Dates are generated relative to *today*, so the dashboard always looks alive.
Runs only when the database is empty — your own records are never overwritten.
"""
import random
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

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


DEMO_USERS = [
    # name, email, password, role, months of history, seed, salary
    ("Администратор", "admin@qarjy.kz", "admin123", "admin", 0, 0, 0),
    ("Демо-пользователь", "demo@qarjy.kz", "demo123", "user", 6, 2026, 480000),
    ("Аружан Сейтказы", "aruzhan@example.kz", "aruzhan123", "user", 3, 7, 350000),
    ("Данияр Ахметов", "daniyar@example.kz", "daniyar123", "user", 2, 11, 620000),
]

# starter set for every newly registered user
STARTER_CATEGORIES = ["Продукты", "Кафе и рестораны", "Транспорт", "Аренда жилья",
                      "Коммунальные услуги", "Связь и интернет", "Развлечения", "Здоровье",
                      "Одежда", "Зарплата", "Фриланс"]


def create_user(db, name, email, password, role="user"):
    return db.execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
        (name, email.lower(), generate_password_hash(password), role)).lastrowid


def create_starter_data(db, user_id):
    """Default categories and a cash wallet for a brand-new user."""
    for name, ctype, icon, color in CATEGORIES:
        if name in STARTER_CATEGORIES:
            db.execute("INSERT INTO categories (user_id, name, type, icon, color) VALUES (?,?,?,?,?)",
                       (user_id, name, ctype, icon, color))
    db.execute("INSERT INTO accounts (user_id, name, kind, initial_balance, color) "
               "VALUES (?, 'Наличные', 'cash', 0, '#34A853')", (user_id,))


def ensure_admin(db):
    if not db.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone():
        if db.execute("SELECT 1 FROM users WHERE email = 'admin@qarjy.kz'").fetchone():
            db.execute("UPDATE users SET role = 'admin' WHERE email = 'admin@qarjy.kz'")
        else:
            create_user(db, "Администратор", "admin@qarjy.kz", "admin123", "admin")
        db.commit()


def seed_if_empty(db):
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        ensure_admin(db)
        return False
    for name, email, password, role, months, seed, salary in DEMO_USERS:
        uid = create_user(db, name, email, password, role)
        if months:
            create_demo_data(db, uid, months, random.Random(seed), salary)
        else:
            create_starter_data(db, uid)
    db.commit()
    return True


def create_demo_data(db, user_id, months, rnd, salary):
    acc = {}
    for name, kind, bal, color in ACCOUNTS:
        acc[name] = db.execute(
            "INSERT INTO accounts (user_id, name, kind, initial_balance, color) VALUES (?,?,?,?,?)",
            (user_id, name, kind, bal, color)).lastrowid
    cat = {}
    for name, ctype, icon, color in CATEGORIES:
        cat[name] = db.execute(
            "INSERT INTO categories (user_id, name, type, icon, color) VALUES (?,?,?,?,?)",
            (user_id, name, ctype, icon, color)).lastrowid
    for name, limit in BUDGETS:
        db.execute("INSERT INTO budgets (user_id, category_id, monthly_limit) VALUES (?,?,?)",
                   (user_id, cat[name], limit))

    today = date.today()
    rows = []

    def add(d, category, amount, description, account="Kaspi Gold", note=None):
        if d <= today:
            rows.append((user_id, acc[account], cat[category], round(amount, -1) or amount,
                         d.isoformat(), description, note))

    def day(y, m, d):
        # clamp to month length
        while True:
            try:
                return date(y, m, d)
            except ValueError:
                d -= 1

    for back in range(months - 1, -1, -1):
        y, m = shift_month(today.year, today.month, -back)
        add(day(y, m, 1), "Зарплата", salary, "Зарплата", note="Основная работа")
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

    rows.sort(key=lambda r: r[4])
    db.executemany(
        "INSERT INTO transactions (user_id, account_id, category_id, amount, date, description, note) "
        "VALUES (?,?,?,?,?,?,?)", rows)

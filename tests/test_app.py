"""End-to-end CRUD tests through the web interface (python -m pytest)."""
import sqlite3
from datetime import date

import pytest

from qarjy import create_app


@pytest.fixture()
def app(tmp_path):
    return create_app({"DATABASE": str(tmp_path / "test.sqlite3"), "CSRF_ENABLED": False,
                       "TESTING": True})


def login(client, email="demo@qarjy.kz", password="demo123"):
    return client.post("/login", data={"email": email, "password": password})


@pytest.fixture()
def client(app):
    c = app.test_client()
    login(c)
    return c


@pytest.fixture()
def admin(app):
    c = app.test_client()
    login(c, "admin@qarjy.kz", "admin123")
    return c


def db_rows(app, sql, args=()):
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return rows


def test_pages_open(client):
    for url in ["/", "/dashboard", "/profile/", "/transactions/", "/transactions/new", "/categories/", "/categories/new",
                "/accounts/", "/accounts/new", "/budgets/", "/budgets/new"]:
        assert client.get(url).status_code == 200, url


def test_seed_has_enough_records(app):
    assert db_rows(app, "SELECT COUNT(*) n FROM transactions")[0]["n"] >= 10
    assert db_rows(app, "SELECT COUNT(*) n FROM categories")[0]["n"] >= 10


def test_transaction_crud(app, client):
    cat = db_rows(app, "SELECT id FROM categories WHERE name='Продукты' AND user_id=2")[0]["id"]
    acc = db_rows(app, "SELECT id FROM accounts WHERE user_id=2 LIMIT 1")[0]["id"]
    today = date.today().isoformat()

    # Create
    r = client.post("/transactions/new", data={"type": "expense", "amount": "12 500,50",
                    "description": "Тестовая покупка", "date": today,
                    "category_id": cat, "account_id": acc}, follow_redirects=True)
    assert r.status_code == 200 and "Тестовая покупка" in r.text
    row = db_rows(app, "SELECT * FROM transactions WHERE description='Тестовая покупка'")[0]
    assert row["amount"] == 12500.5

    # Read + search
    assert "Тестовая покупка" in client.get("/transactions/?q=тестовая").text

    # Update
    client.post(f"/transactions/{row['id']}/edit", data={"type": "expense", "amount": "999",
                "description": "Изменённая покупка", "date": today,
                "category_id": cat, "account_id": acc})
    row = db_rows(app, "SELECT * FROM transactions WHERE id=?", (row["id"],))[0]
    assert row["description"] == "Изменённая покупка" and row["amount"] == 999

    # Delete
    client.post(f"/transactions/{row['id']}/delete")
    assert not db_rows(app, "SELECT * FROM transactions WHERE id=?", (row["id"],))


@pytest.mark.parametrize("amount,message", [
    ("", "обязательное поле"), ("abc", "должна быть числом"), ("-5", "отрицательной"),
    ("0", "больше нуля"), ("1.234", "двух знаков"),
])
def test_transaction_validation(app, client, amount, message):
    before = db_rows(app, "SELECT COUNT(*) n FROM transactions")[0]["n"]
    r = client.post("/transactions/new", data={"amount": amount, "description": "x",
                                                "date": "bad-date"})
    assert r.status_code == 422
    assert message in r.text
    assert "минимум 2 символа" in r.text and "формат ГГГГ-ММ-ДД" in r.text
    assert db_rows(app, "SELECT COUNT(*) n FROM transactions")[0]["n"] == before


def test_category_crud_and_protection(app, client):
    client.post("/categories/new", data={"name": "Путешествия", "type": "expense",
                                          "icon": "flight", "color": "#4285F4"})
    cat = db_rows(app, "SELECT * FROM categories WHERE name='Путешествия'")[0]
    # duplicate name is rejected
    r = client.post("/categories/new", data={"name": "путешествия", "type": "expense",
                                              "icon": "flight", "color": "#4285F4"})
    assert r.status_code == 422 and "уже есть" in r.text
    client.post(f"/categories/{cat['id']}/edit", data={"name": "Отпуск", "type": "expense",
                                                        "icon": "flight", "color": "#EA4335"})
    assert db_rows(app, "SELECT name FROM categories WHERE id=?", (cat["id"],))[0]["name"] == "Отпуск"
    client.post(f"/categories/{cat['id']}/delete")
    assert not db_rows(app, "SELECT * FROM categories WHERE id=?", (cat["id"],))

    # a category with transactions can't be deleted
    used = db_rows(app, "SELECT id FROM categories WHERE name='Продукты' AND user_id=2")[0]["id"]
    r = client.post(f"/categories/{used}/delete", follow_redirects=True)
    assert "Нельзя удалить" in r.text
    assert db_rows(app, "SELECT * FROM categories WHERE id=?", (used,))


def test_account_and_budget_crud(app, client):
    client.post("/accounts/new", data={"name": "Депозит Halyk", "kind": "deposit",
                                        "initial_balance": "1000000", "color": "#34A853"})
    acc = db_rows(app, "SELECT * FROM accounts WHERE name='Депозит Halyk'")[0]
    assert acc["initial_balance"] == 1_000_000
    client.post(f"/accounts/{acc['id']}/delete")
    assert not db_rows(app, "SELECT * FROM accounts WHERE id=?", (acc["id"],))

    cat = db_rows(app, "SELECT id FROM categories WHERE name='Здоровье' AND user_id=2")[0]["id"]
    client.post("/budgets/new", data={"category_id": cat, "monthly_limit": "20000"})
    b = db_rows(app, "SELECT * FROM budgets WHERE category_id=?", (cat,))[0]
    client.post(f"/budgets/{b['id']}/edit", data={"category_id": cat, "monthly_limit": "30000"})
    assert db_rows(app, "SELECT monthly_limit FROM budgets WHERE id=?", (b["id"],))[0][0] == 30000
    # income categories can't have budgets
    inc = db_rows(app, "SELECT id FROM categories WHERE type='income' AND user_id=2 LIMIT 1")[0]["id"]
    r = client.post("/budgets/new", data={"category_id": inc, "monthly_limit": "100"})
    assert r.status_code == 422
    client.post(f"/budgets/{b['id']}/delete")
    assert not db_rows(app, "SELECT * FROM budgets WHERE id=?", (b["id"],))


def test_persistence_after_restart(tmp_path):
    path = str(tmp_path / "persist.sqlite3")
    app1 = create_app({"DATABASE": path, "CSRF_ENABLED": False})
    c1 = app1.test_client()
    login(c1)
    c1.post("/accounts/new", data={"name": "Сейф", "kind": "cash",
                                   "initial_balance": "5", "color": "#4285F4"})
    app2 = create_app({"DATABASE": path, "CSRF_ENABLED": False})  # "restart"
    c2 = app2.test_client()
    login(c2)
    assert "Сейф" in c2.get("/accounts/").text


def test_errors_and_csrf(tmp_path):
    app = create_app({"DATABASE": str(tmp_path / "c.sqlite3")})
    c = app.test_client()
    assert c.get("/transactions/99999/edit").status_code == 302  # not logged in → login page
    r = c.post("/login", data={"email": "demo@qarjy.kz", "password": "demo123"})
    assert r.status_code == 400 and "Сессия формы истекла" in r.text


# ── authentication, isolation, admin ──────────────────────────────────────────
def test_guest_is_redirected_to_login(app):
    c = app.test_client()
    assert c.get("/").status_code == 200            # landing is public
    r = c.get("/dashboard")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_login_errors(app):
    c = app.test_client()
    r = c.post("/login", data={"email": "demo@qarjy.kz", "password": "wrong1"})
    assert r.status_code == 401 and "Неверный email или пароль" in r.text
    r = c.post("/login", data={"email": "", "password": ""})
    assert "Введите email" in r.text and "Введите пароль" in r.text


def test_register_validation_and_success(app):
    c = app.test_client()
    r = c.post("/register", data={"name": "A", "email": "bad", "password": "abc",
                                  "confirm": "x"})
    assert r.status_code == 422
    for msg in ("от 2 до 40", "name@example.com", "минимум 6", "согласие"):
        assert msg in r.text
    r = c.post("/register", data={"name": "Тест", "email": "demo@qarjy.kz",
                                  "password": "secret1", "confirm": "secret1", "agree": "1"})
    assert "уже зарегистрирован" in r.text
    r = c.post("/register", data={"name": "Тест", "email": "new@qarjy.kz", "password": "secret1",
                                  "confirm": "secret1", "agree": "1"}, follow_redirects=True)
    assert r.status_code == 200 and "Аккаунт создан" in r.text
    user = db_rows(app, "SELECT * FROM users WHERE email='new@qarjy.kz'")[0]
    assert user["password_hash"] != "secret1"             # stored as hash
    assert db_rows(app, "SELECT COUNT(*) n FROM categories WHERE user_id=?", (user["id"],))[0]["n"] > 5


def test_users_see_only_their_data(app):
    c = app.test_client()
    login(c, "aruzhan@example.kz", "aruzhan123")
    demo_tx = db_rows(app, "SELECT id FROM transactions WHERE user_id=2 LIMIT 1")[0]["id"]
    assert c.get(f"/transactions/{demo_tx}/edit").status_code == 404
    c.post(f"/transactions/{demo_tx}/delete")
    assert db_rows(app, "SELECT 1 FROM transactions WHERE id=?", (demo_tx,))


def test_admin_access_and_user_crud(app, client, admin):
    assert client.get("/admin/").status_code == 403       # regular client
    for url in ("/admin/", "/admin/users", "/admin/server", "/admin/users/new"):
        assert admin.get(url).status_code == 200
    admin.post("/admin/users/new", data={"name": "Новый", "email": "n@qarjy.kz", "role": "user",
                                         "is_active": "1", "password": "pass12", "confirm": "pass12"})
    u = db_rows(app, "SELECT * FROM users WHERE email='n@qarjy.kz'")[0]
    admin.post(f"/admin/users/{u['id']}/edit", data={"name": "Новый", "email": "n@qarjy.kz",
                                                     "role": "user"})   # unchecked → blocked
    assert db_rows(app, "SELECT is_active FROM users WHERE id=?", (u["id"],))[0][0] == 0
    c = app.test_client()
    assert "заблокирован" in login(c, "n@qarjy.kz", "pass12").text
    admin.post(f"/admin/users/{u['id']}/delete")
    assert not db_rows(app, "SELECT 1 FROM users WHERE id=?", (u["id"],))
    # admin can't block or delete himself
    me = db_rows(app, "SELECT id FROM users WHERE email='admin@qarjy.kz'")[0]["id"]
    r = admin.post(f"/admin/users/{me}/edit", data={"name": "A1", "email": "admin@qarjy.kz",
                                                    "role": "user"})
    assert r.status_code == 422
    admin.post(f"/admin/users/{me}/delete")
    assert db_rows(app, "SELECT 1 FROM users WHERE id=?", (me,))


def test_profile_password_change(app, client):
    r = client.post("/profile/", data={"action": "password", "current": "nope",
                                       "password": "newpass1", "confirm": "newpass1"})
    assert "Текущий пароль указан неверно" in r.text
    client.post("/profile/", data={"action": "password", "current": "demo123",
                                   "password": "newpass1", "confirm": "newpass1"})
    c = app.test_client()
    assert login(c, "demo@qarjy.kz", "newpass1").status_code == 302

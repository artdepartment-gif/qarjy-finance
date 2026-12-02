"""End-to-end CRUD tests through the web interface (python -m pytest)."""
import sqlite3
from datetime import date

import pytest

from qarjy import create_app


@pytest.fixture()
def app(tmp_path):
    return create_app({"DATABASE": str(tmp_path / "test.sqlite3"), "CSRF_ENABLED": False,
                       "TESTING": True})


@pytest.fixture()
def client(app):
    return app.test_client()


def db_rows(app, sql, args=()):
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return rows


def test_pages_open(client):
    for url in ["/", "/transactions/", "/transactions/new", "/categories/", "/categories/new",
                "/accounts/", "/accounts/new", "/budgets/", "/budgets/new"]:
        assert client.get(url).status_code == 200, url


def test_seed_has_enough_records(app):
    assert db_rows(app, "SELECT COUNT(*) n FROM transactions")[0]["n"] >= 10
    assert db_rows(app, "SELECT COUNT(*) n FROM categories")[0]["n"] >= 10


def test_transaction_crud(app, client):
    cat = db_rows(app, "SELECT id FROM categories WHERE name='Продукты'")[0]["id"]
    acc = db_rows(app, "SELECT id FROM accounts LIMIT 1")[0]["id"]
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
    used = db_rows(app, "SELECT id FROM categories WHERE name='Продукты'")[0]["id"]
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

    cat = db_rows(app, "SELECT id FROM categories WHERE name='Здоровье'")[0]["id"]
    client.post("/budgets/new", data={"category_id": cat, "monthly_limit": "20000"})
    b = db_rows(app, "SELECT * FROM budgets WHERE category_id=?", (cat,))[0]
    client.post(f"/budgets/{b['id']}/edit", data={"category_id": cat, "monthly_limit": "30000"})
    assert db_rows(app, "SELECT monthly_limit FROM budgets WHERE id=?", (b["id"],))[0][0] == 30000
    # income categories can't have budgets
    inc = db_rows(app, "SELECT id FROM categories WHERE type='income' LIMIT 1")[0]["id"]
    r = client.post("/budgets/new", data={"category_id": inc, "monthly_limit": "100"})
    assert r.status_code == 422
    client.post(f"/budgets/{b['id']}/delete")
    assert not db_rows(app, "SELECT * FROM budgets WHERE id=?", (b["id"],))


def test_persistence_after_restart(tmp_path):
    path = str(tmp_path / "persist.sqlite3")
    app1 = create_app({"DATABASE": path, "CSRF_ENABLED": False})
    app1.test_client().post("/accounts/new", data={"name": "Сейф", "kind": "cash",
                                                   "initial_balance": "5", "color": "#4285F4"})
    app2 = create_app({"DATABASE": path})  # "restart"
    assert "Сейф" in app2.test_client().get("/accounts/").text


def test_errors_and_csrf(tmp_path):
    app = create_app({"DATABASE": str(tmp_path / "c.sqlite3")})
    c = app.test_client()
    assert c.get("/transactions/99999/edit").status_code == 404
    r = c.post("/accounts/new", data={"name": "X"})
    assert r.status_code == 400 and "Сессия формы истекла" in r.text

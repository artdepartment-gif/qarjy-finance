# Qarjy — Personal Finance Management System

**Qarjy** (қаржы — «финансы» по-казахски) — веб-приложение для учёта личных финансов: доходы, расходы, счета, категории и месячные бюджеты. Дизайн в стиле **Google Material Design 3** и **Gemini**.

> Final Web Project · Web Programming · Database-Driven Website

![Обзор](docs/screenshots/dashboard.png)

## Стек

| Слой | Технология |
|---|---|
| Язык | Python 3.10+ |
| Фреймворк | Flask 3 (Blueprints, Jinja2) |
| База данных | SQLite (файл `instance/qarjy.sqlite3`) |
| Интерфейс | HTML + CSS (Material 3 tokens) + Vanilla JS, без сторонних библиотек |
| Шрифты | Google Sans Flex, Roboto Flex, Material Symbols Rounded (лежат в проекте — работает без интернета) |
| Тесты | pytest |

## Запуск в VS Code

```bash
# 1. открыть папку проекта в VS Code, затем в терминале:
python -m venv .venv

# 2. активировать окружение
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux

# 3. установить зависимости
pip install -r requirements.txt

# 4. запустить
python run.py
```

Откройте **http://127.0.0.1:5000**. При первом запуске база создаётся автоматически и заполняется демо-данными (≈190 операций за 6 месяцев).

Или: вкладка **Run and Debug** → «Qarjy: запустить сайт» (F5).

Полезные команды:

```bash
flask --app run init-db     # создать таблицы
flask --app run seed-db     # заполнить пустую базу демо-данными
flask --app run reset-db    # удалить всё и заполнить заново
pip install -r requirements-dev.txt && python -m pytest   # тесты
```

## База данных

Четыре связанные таблицы (внешние ключи с `PRAGMA foreign_keys = ON`):

```mermaid
erDiagram
    accounts   ||--o{ transactions : "account_id"
    categories ||--o{ transactions : "category_id"
    categories ||--o| budgets      : "category_id"

    accounts {
        INTEGER id PK
        TEXT name UK
        TEXT kind "card | cash | savings | deposit"
        REAL initial_balance
        TEXT color
    }
    categories {
        INTEGER id PK
        TEXT name
        TEXT type "income | expense"
        TEXT icon
        TEXT color
    }
    transactions {
        INTEGER id PK
        INTEGER account_id FK
        INTEGER category_id FK
        REAL amount "CHECK > 0"
        TEXT date
        TEXT description
        TEXT note
    }
    budgets {
        INTEGER id PK
        INTEGER category_id FK
        REAL monthly_limit
    }
```

Схема — в [`qarjy/schema.sql`](qarjy/schema.sql). Баланс счёта не хранится, а считается SQL-запросом: `начальный баланс + доходы − расходы`.

## Соответствие требованиям

| № | Требование | Где реализовано |
|---|---|---|
| 1 | Web-интерфейс, навигация | 5 разделов: Обзор, Операции, Категории, Счета, Бюджеты; navigation rail + нижняя навигация на телефоне |
| 2 | Подключение к БД | `qarjy/db.py` — SQLite |
| 3 | ≥ 2 связанные таблицы | 4 таблицы, 3 связи (см. ER-диаграмму) |
| 4 | Create | Формы «Новая операция / категория / счёт / бюджет» |
| 5 | Read | Списки, дашборд с графиками |
| 6 | Update | Кнопка ✏️ у каждой записи |
| 7 | Delete | Кнопка 🗑 + диалог подтверждения |
| 8 | Валидация | В браузере (JS) **и** на сервере (`qarjy/validators.py`): обязательные поля, числа, ≤ 2 знака после запятой, даты, длина, уникальность, тип категории |
| 9 | Ошибки | Понятные сообщения под полями, баннер, snackbar-уведомления, страницы 400/404/500, защита от удаления связанных записей |
| 10 | Сохранение данных | SQLite-файл; при перезапуске данные остаются (есть тест) |
| — | Поиск и фильтры | Операции: поиск по тексту, тип, категория, счёт, период, сортировка, пагинация |
| — | Адаптивность | Desktop / планшет / телефон, светлая и тёмная тема |
| — | ≥ 10 тестовых записей | ~190 операций, 16 категорий, 3 счёта, 5 бюджетов |

## Дизайн

- Цветовые роли, формы, типографика и motion из **Material 3**; тёмная тема в палитре Gemini (`#131314`).
- Gemini-градиент (синий → фиолетовый → розовый) в приветствии, логотипе и карточке «Умная аналитика» с анимированной рамкой.
- Компоненты: navigation rail с индикатором, FAB, outlined text fields с плавающей подписью, segmented buttons, filter chips, snackbar, dialog, ripple-эффект.
- Счета — карточки в стиле Google Wallet; графики нарисованы на чистом SVG.
- «Умная аналитика» — подсказки, рассчитанные по правилам из ваших данных (главная статья расходов, сравнение с прошлым месяцем, превышение бюджетов, доля сбережений, прогноз). Внешний ИИ не используется.

| Тёмная тема | Форма операции |
|---|---|
| ![](docs/screenshots/dashboard-dark.png) | ![](docs/screenshots/transaction-form.png) |
| **Бюджеты** | **Валидация** |
| ![](docs/screenshots/budgets.png) | ![](docs/screenshots/validation.png) |

## Структура

```
qarjy-finance/
├── run.py                  # точка входа
├── requirements.txt
├── qarjy/
│   ├── __init__.py         # create_app, CSRF, обработчики ошибок
│   ├── db.py               # подключение к SQLite, CLI-команды
│   ├── schema.sql          # таблицы
│   ├── seed.py             # демо-данные
│   ├── validators.py       # серверная валидация форм
│   ├── services.py         # аналитика, балансы, бюджеты
│   ├── utils.py            # форматирование ₸, даты по-русски
│   ├── views/              # dashboard, transactions, categories, accounts, budgets
│   ├── templates/          # Jinja2-шаблоны
│   └── static/             # css, js, шрифты, иконка
└── tests/test_app.py       # 12 тестов: CRUD, валидация, сохранение
```

## Безопасность

Параметризованные SQL-запросы (защита от SQL-инъекций), CSRF-токен во всех формах, экранирование в шаблонах, проверка редиректов `next`.

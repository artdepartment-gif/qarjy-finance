# Qarjy — Personal Finance Management System

**Qarjy** (қаржы — «финансы» по-казахски) — многопользовательское веб-приложение для учёта личных финансов: доходы, расходы, счета, категории и месячные бюджеты. Есть лендинг, регистрация и вход по паролю, личный кабинет клиента и админ-панель. Дизайн в стиле **Google Material Design 3** и **Gemini**.

### Демо-доступ

| Роль | Email | Пароль |
|---|---|---|
| Администратор | `admin@qarjy.kz` | `admin123` |
| Клиент с данными за 6 месяцев | `demo@qarjy.kz` | `demo123` |
| Клиенты | `aruzhan@example.kz`, `daniyar@example.kz` | `aruzhan123`, `daniyar123` |

На странице входа есть кнопки «Клиент» и «Администратор» — вход в один клик.

### Разделы

| Раздел | Адрес | Доступ |
|---|---|---|
| Лендинг | `/` | все |
| Вход / регистрация | `/login`, `/register` | гости |
| Кабинет клиента: обзор, операции, категории, счета, бюджеты, профиль | `/dashboard`, `/transactions/`, `/categories/`, `/accounts/`, `/budgets/`, `/profile/` | после входа; каждый видит только свои данные |
| Админ-панель: обзор, пользователи (CRUD, блокировка, роли), сервер и БД | `/admin/`, `/admin/users`, `/admin/server` | только роль `admin` |

> Final Web Project · Web Programming · Database-Driven Website

![Лендинг](docs/screenshots/landing.png)

## Стек

| Слой | Технология |
|---|---|
| Язык | Python 3.10+ |
| Фреймворк | Flask 3 (Blueprints, Jinja2) |
| База данных | SQLite (файл `instance/qarjy.sqlite3`) |
| Интерфейс | HTML + CSS (Material 3 tokens) + Vanilla JS, без сторонних библиотек |
| Шрифты | Onest (латиница, кириллица, казахские буквы, ₸) и Material Symbols Rounded — лежат в проекте, работает без интернета |
| Тесты | pytest |

## Запуск в VS Code (macOS)

```bash
cd qarjy-finance
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py            # или: PORT=8000 python run.py, если порт 5000 занят AirPlay
```

Windows: `python -m venv .venv`, затем `.venv\Scripts\activate`.

Откройте **http://127.0.0.1:5000**. При первом запуске база создаётся автоматически и заполняется демо-данными (≈190 операций за 6 месяцев).

Или: вкладка **Run and Debug** → «Qarjy: запустить сайт» (F5).

Полезные команды:

```bash
flask --app run init-db     # создать таблицы
flask --app run seed-db     # заполнить пустую базу демо-данными
flask --app run reset-db    # удалить всё и заполнить заново
pip install -r requirements-dev.txt && python -m pytest   # тесты
```

## Публикация в интернете

**Временная ссылка прямо с компьютера (Cloudflare Tunnel)** — сайт работает, пока открыт терминал:

```bash
brew install cloudflared
PORT=8000 python run.py                        # в первом окне терминала
cloudflared tunnel --url http://127.0.0.1:8000  # во втором окне
```

В выводе появится адрес вида `https://случайные-слова.trycloudflare.com`.

**Бесплатный хостинг Render** (домен `qarjy-finance.onrender.com`):

1. Загрузите проект на GitHub.
2. На [render.com](https://render.com) → **New → Blueprint** → выберите репозиторий. Настройки берутся из `render.yaml`.
3. Через 2–3 минуты сайт доступен по адресу `https://qarjy-finance.onrender.com` (или похожему).

На бесплатном тарифе Render диск временный: после перезапуска сервиса база вернётся к демо-данным. Для защиты проекта это нормально; на своём компьютере данные сохраняются всегда.

## База данных

Пять связанных таблиц (внешние ключи с `PRAGMA foreign_keys = ON`). У каждой записи есть `user_id` — так данные пользователей изолированы:

```mermaid
erDiagram
    users      ||--o{ accounts     : "user_id"
    users      ||--o{ categories   : "user_id"
    users      ||--o{ transactions : "user_id"
    users      ||--o{ budgets      : "user_id"
    accounts   ||--o{ transactions : "account_id"
    categories ||--o{ transactions : "category_id"
    categories ||--o| budgets      : "category_id"

    users {
        INTEGER id PK
        TEXT name
        TEXT email UK
        TEXT password_hash
        TEXT role "user | admin"
        INTEGER is_active
    }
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

Схема — в [`qarjy/schema.sql`](qarjy/schema.sql). Старая база (без пользователей) переносится автоматически при запуске: её данные получает demo-пользователь. Баланс счёта не хранится, а считается SQL-запросом: `начальный баланс + доходы − расходы`.

## Соответствие требованиям

| № | Требование | Где реализовано |
|---|---|---|
| 1 | Web-интерфейс, навигация | 5 разделов: Обзор, Операции, Категории, Счета, Бюджеты; navigation rail + нижняя навигация на телефоне |
| 2 | Подключение к БД | `qarjy/db.py` — SQLite |
| 3 | ≥ 2 связанные таблицы | 5 таблиц, 7 связей (см. ER-диаграмму) |
| 4 | Create | Формы «Новая операция / категория / счёт / бюджет», регистрация, создание пользователя в админке |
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
- Gemini-градиент (синий → фиолетовый → розовый) в приветствии и логотипе.
- Компоненты: navigation rail с индикатором, FAB, outlined text fields с плавающей подписью, segmented buttons, filter chips, snackbar, dialog, ripple-эффект.
- Счета — карточки в стиле Google Wallet; графики нарисованы на чистом SVG.
- «Аналитика месяца» — подсказки, рассчитанные по правилам из ваших данных (главная статья расходов, сравнение с прошлым месяцем, превышение бюджетов, доля сбережений, прогноз). Внешний ИИ не используется.

| Кабинет клиента | Админ-панель |
|---|---|
| ![](docs/screenshots/dashboard.png) | ![](docs/screenshots/admin.png) |
| **Вход** | **Сервер и база данных** |
| ![](docs/screenshots/login.png) | ![](docs/screenshots/admin-server.png) |
| **Тёмная тема** | **Форма операции** |
| ![](docs/screenshots/dashboard-dark.png) | ![](docs/screenshots/transaction-form.png) |
| **Бюджеты** | **Операции** |
| ![](docs/screenshots/budgets.png) | ![](docs/screenshots/transactions.png) |

## Структура

```
qarjy-finance/
├── run.py                  # точка входа
├── requirements.txt
├── render.yaml           # настройки хостинга Render
├── qarjy/
│   ├── __init__.py         # create_app, CSRF, обработчики ошибок
│   ├── auth.py             # вход, регистрация, выход, проверка доступа
│   ├── db.py               # подключение к SQLite, CLI-команды
│   ├── schema.sql          # таблицы
│   ├── seed.py             # демо-данные
│   ├── validators.py       # серверная валидация форм
│   ├── services.py         # аналитика, балансы, бюджеты
│   ├── utils.py            # форматирование ₸, даты по-русски
│   ├── views/              # public (лендинг), dashboard, transactions, categories,
│   │                       # accounts, budgets, profile, admin
│   ├── templates/          # Jinja2-шаблоны
│   └── static/             # css, js, шрифты, иконка
└── tests/test_app.py       # 18 тестов: CRUD, валидация, вход, изоляция данных, админка
```

## Безопасность

- Пароли хранятся только как хеш (`werkzeug.security`, scrypt/pbkdf2), проверка сложности: ≥ 6 символов, буквы и цифры.
- Сессия в подписанной cookie (`HttpOnly`, `SameSite=Lax`), выход — только POST-запросом.
- Каждый SQL-запрос кабинета фильтруется по `user_id`: чужую запись нельзя открыть, изменить или удалить (вернётся 404).
- Админ-панель закрыта для клиентов (403); администратор не может заблокировать или удалить сам себя.
- Параметризованные SQL-запросы (защита от SQL-инъекций), CSRF-токен во всех формах, экранирование в шаблонах, проверка редиректов `next`.

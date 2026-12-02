-- Qarjy · Personal Finance Management System
-- SQLite schema v2. Five related tables:
--
--   users 1 ─── * accounts     1 ─── * transactions
--   users 1 ─── * categories   1 ─── * transactions
--   users 1 ─── * budgets      * ─── 1 categories
--
-- Every user sees only rows with his own user_id.
-- Statements are idempotent (IF NOT EXISTS), so data persists between restarts.

PRAGMA foreign_keys = ON;

-- People who can sign in. Passwords are stored only as salted hashes.
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    last_login_at TEXT
);

-- Wallets / bank accounts where money is kept
CREATE TABLE IF NOT EXISTS accounts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name            TEXT    NOT NULL COLLATE NOCASE,
    kind            TEXT    NOT NULL CHECK (kind IN ('card', 'cash', 'savings', 'deposit')),
    initial_balance REAL    NOT NULL DEFAULT 0,
    color           TEXT    NOT NULL DEFAULT '#4285F4',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (user_id, name)
);

-- Income / expense categories
CREATE TABLE IF NOT EXISTS categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name       TEXT    NOT NULL COLLATE NOCASE,
    type       TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    icon       TEXT    NOT NULL DEFAULT 'category',
    color      TEXT    NOT NULL DEFAULT '#4285F4',
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (user_id, name, type)
);

-- Money movements. Direction (income / expense) comes from the category.
CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id)      ON DELETE CASCADE,
    account_id  INTEGER NOT NULL REFERENCES accounts (id)   ON DELETE RESTRICT,
    category_id INTEGER NOT NULL REFERENCES categories (id) ON DELETE RESTRICT,
    amount      REAL    NOT NULL CHECK (amount > 0),
    date        TEXT    NOT NULL,               -- ISO format YYYY-MM-DD
    description TEXT    NOT NULL,
    note        TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_transactions_user     ON transactions (user_id, date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions (category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_account  ON transactions (account_id);

-- Monthly spending limit per expense category
CREATE TABLE IF NOT EXISTS budgets (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    category_id   INTEGER NOT NULL UNIQUE REFERENCES categories (id) ON DELETE CASCADE,
    monthly_limit REAL    NOT NULL CHECK (monthly_limit > 0),
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

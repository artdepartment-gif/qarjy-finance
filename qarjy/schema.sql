-- Qarjy · Personal Finance Management System
-- SQLite schema. Four related tables:
--   accounts 1 ─── * transactions * ─── 1 categories 1 ─── 0..1 budgets
-- Every statement is idempotent (IF NOT EXISTS), so data persists between restarts.

PRAGMA foreign_keys = ON;

-- Wallets / bank accounts where money is kept
CREATE TABLE IF NOT EXISTS accounts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    kind            TEXT    NOT NULL CHECK (kind IN ('card', 'cash', 'savings', 'deposit')),
    initial_balance REAL    NOT NULL DEFAULT 0,
    color           TEXT    NOT NULL DEFAULT '#4285F4',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Income / expense categories
CREATE TABLE IF NOT EXISTS categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL COLLATE NOCASE,
    type       TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    icon       TEXT    NOT NULL DEFAULT 'category',
    color      TEXT    NOT NULL DEFAULT '#4285F4',
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (name, type)
);

-- Money movements. Direction (income / expense) comes from the category.
CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id  INTEGER NOT NULL REFERENCES accounts (id)   ON DELETE RESTRICT,
    category_id INTEGER NOT NULL REFERENCES categories (id) ON DELETE RESTRICT,
    amount      REAL    NOT NULL CHECK (amount > 0),
    date        TEXT    NOT NULL,               -- ISO format YYYY-MM-DD
    description TEXT    NOT NULL,
    note        TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_transactions_date     ON transactions (date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions (category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_account  ON transactions (account_id);

-- Monthly spending limit per expense category
CREATE TABLE IF NOT EXISTS budgets (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id   INTEGER NOT NULL UNIQUE REFERENCES categories (id) ON DELETE CASCADE,
    monthly_limit REAL    NOT NULL CHECK (monthly_limit > 0),
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

"""Підключення до БД та схема даних (SRS розділ 8).

Для лабораторної роботи використано SQLite (не потребує окремого сервера).
Доступ до даних ізольовано шаром репозиторіїв, тож перехід на PostgreSQL
зводиться до заміни цього модуля та SQL-діалекту в репозиторіях.
"""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS user (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'UAH',
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS account (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user(id),
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','archived')),
    initial_balance INTEGER NOT NULL CHECK (initial_balance >= 0),
    current_balance INTEGER NOT NULL,
    UNIQUE (user_id, name)
);

CREATE TABLE IF NOT EXISTS category (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user(id),
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('income','expense')),
    UNIQUE (user_id, type, name)
);

CREATE TABLE IF NOT EXISTS "transaction" (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES user(id),
    account_id INTEGER NOT NULL REFERENCES account(id),
    category_id INTEGER NOT NULL REFERENCES category(id),
    type TEXT NOT NULL CHECK (type IN ('income','expense')),
    amount INTEGER NOT NULL CHECK (amount > 0),
    date TEXT NOT NULL,
    comment TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tx_user_date ON "transaction"(user_id, date);
CREATE INDEX IF NOT EXISTS idx_tx_account_date ON "transaction"(account_id, date);

CREATE TABLE IF NOT EXISTS transfer (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user(id),
    from_account_id INTEGER NOT NULL REFERENCES account(id),
    to_account_id INTEGER NOT NULL REFERENCES account(id),
    amount INTEGER NOT NULL CHECK (amount > 0),
    date TEXT NOT NULL,
    comment TEXT NOT NULL DEFAULT '',
    CHECK (from_account_id <> to_account_id)
);

CREATE TABLE IF NOT EXISTS budget (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user(id),
    category_id INTEGER NOT NULL REFERENCES category(id),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
    threshold INTEGER NOT NULL DEFAULT 80 CHECK (threshold BETWEEN 1 AND 100),
    last_state TEXT NOT NULL DEFAULT 'normal'
);

CREATE TABLE IF NOT EXISTS notification (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user(id),
    budget_id INTEGER NOT NULL REFERENCES budget(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    event_type TEXT NOT NULL,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class Database:
    """Обгортка над з'єднанням із підтримкою ACID-транзакцій."""

    def __init__(self, path=":memory:"):
        # isolation_level=None: транзакціями керуємо вручну (BEGIN/COMMIT)
        self.conn = sqlite3.connect(path, check_same_thread=False,
                                    isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        # Вбудований LOWER() у SQLite працює лише з латиницею, тому для
        # регістронезалежного пошуку кирилиці (FR-012) реєструємо власну функцію.
        self.conn.create_function("ulower", 1, lambda s: s.lower() if s else s)
        self.conn.executescript(SCHEMA)

    def transaction(self):
        """Контекстний менеджер: COMMIT при успіху, ROLLBACK при помилці."""
        return _Tx(self.conn)


class _Tx:
    """BEGIN ... COMMIT / ROLLBACK (SyRS-010, QA-REL-002)."""

    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        self.conn.execute("BEGIN")
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        self.conn.execute("ROLLBACK" if exc_type else "COMMIT")
        return False

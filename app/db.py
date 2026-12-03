"""Слой работы с базой данных SQLite и инициализации схемы."""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)
DEFAULT_DB_PATH = BASE_DIR / "budget.db"
TEST_DB_PATH = BASE_DIR / "test_budget.db"

DEFAULT_CATEGORIES: list[tuple[str, str]] = [
    ("Зарплата", "income"),
    ("Подработка", "income"),
    ("Подарки", "income"),
    ("Другое", "income"),
    ("Еда", "expense"),
    ("Транспорт", "expense"),
    ("Жилье", "expense"),
    ("Развлечения", "expense"),
    ("Здоровье", "expense"),
    ("Другое", "expense"),
]


class _ManagedConnection:
    """Обертка над sqlite3.Connection, закрывающая соединение при выходе из with."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def __getattr__(self, name: str):
        return getattr(self._conn, name)

    def __enter__(self) -> _ManagedConnection:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()


class Database:
    """Обертка над подключением к SQLite с поддержкой внешних ключей."""

    def __init__(self, db_path: str | os.PathLike[str] = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)

    def connect(self) -> _ManagedConnection:
        """Открывает соединение с БД и включает проверку FOREIGN KEY."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return _ManagedConnection(conn)

    def initialize(self) -> None:
        """Создает таблицы, индексы и заполняет стандартные категории."""
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    login TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_categories_default
                    ON categories (name, type)
                    WHERE user_id IS NULL;

                CREATE UNIQUE INDEX IF NOT EXISTS idx_categories_user
                    ON categories (user_id, name, type)
                    WHERE user_id IS NOT NULL;

                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    category_id INTEGER NOT NULL,
                    amount REAL NOT NULL CHECK (amount > 0),
                    date TEXT NOT NULL,
                    comment TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    category_id INTEGER NOT NULL,
                    month TEXT NOT NULL,
                    limit_amount REAL NOT NULL CHECK (limit_amount > 0),
                    UNIQUE (user_id, category_id, month),
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE RESTRICT
                );
                """
            )
            conn.executemany(
                """
                INSERT OR IGNORE INTO categories (user_id, name, type)
                VALUES (NULL, ?, ?)
                """,
                DEFAULT_CATEGORIES,
            )
            conn.commit()

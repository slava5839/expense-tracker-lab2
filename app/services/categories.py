"""Сервис управления стандартными и пользовательскими категориями."""

from __future__ import annotations

import sqlite3

from app.db import Database

VALID_CATEGORY_TYPES = ("income", "expense")


def validate_category(name: str, category_type: str) -> tuple[str, str]:
    """Проверяет название и тип категории."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Название категории не может быть пустым.")
    if len(clean_name) > 50:
        raise ValueError("Название категории не должно превышать 50 символов.")
    if category_type not in VALID_CATEGORY_TYPES:
        raise ValueError("Тип категории должен быть 'income' или 'expense'.")
    return clean_name, category_type


class CategoryService:
    """Операции с категориями доходов и расходов."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def list_categories(
        self,
        user_id: int,
        category_type: str | None = None,
    ) -> list[dict]:
        """Возвращает стандартные и личные категории пользователя."""
        query = """
            SELECT id, user_id, name, type
            FROM categories
            WHERE (user_id IS NULL OR user_id = ?)
        """
        params: list[object] = [user_id]
        if category_type is not None:
            if category_type not in VALID_CATEGORY_TYPES:
                raise ValueError("Некорректный тип категории.")
            query += " AND type = ?"
            params.append(category_type)
        query += " ORDER BY user_id IS NOT NULL, name ASC"

        with self.db.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": row["id"],
                "user_id": row["user_id"],
                "name": row["name"],
                "type": row["type"],
                "is_default": row["user_id"] is None,
            }
            for row in rows
        ]

    def get_category(self, category_id: int, user_id: int) -> dict | None:
        """Возвращает категорию, если она доступна текущему пользователю."""
        with self.db.connect() as conn:
            row = conn.execute(
                """
                SELECT id, user_id, name, type
                FROM categories
                WHERE id = ? AND (user_id IS NULL OR user_id = ?)
                """,
                (category_id, user_id),
            ).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "user_id": row["user_id"],
            "name": row["name"],
            "type": row["type"],
            "is_default": row["user_id"] is None,
        }

    def create_category(
        self,
        user_id: int,
        name: str,
        category_type: str,
    ) -> dict:
        """Создает пользовательскую категорию."""
        clean_name, clean_type = validate_category(name, category_type)
        with self.db.connect() as conn:
            existing_default = conn.execute(
                """
                SELECT id FROM categories
                WHERE user_id IS NULL AND LOWER(name) = LOWER(?) AND type = ?
                """,
                (clean_name, clean_type),
            ).fetchone()
            if existing_default is not None:
                raise ValueError(
                    f"Стандартная категория «{clean_name}» уже существует."
                )
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO categories (user_id, name, type)
                    VALUES (?, ?, ?)
                    """,
                    (user_id, clean_name, clean_type),
                )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                raise ValueError(
                    f"Категория «{clean_name}» уже существует."
                ) from exc

        return {
            "id": cursor.lastrowid,
            "user_id": user_id,
            "name": clean_name,
            "type": clean_type,
            "is_default": False,
        }

    def delete_category(self, user_id: int, category_id: int) -> None:
        """Удаляет пользовательскую категорию, если по ней нет операций и бюджетов."""
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT id, user_id, name FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Категория не найдена.")
            if row["user_id"] is None:
                raise ValueError("Стандартные категории удалять нельзя.")
            if row["user_id"] != user_id:
                raise ValueError("Нет доступа к удалению этой категории.")

            tx_count = conn.execute(
                "SELECT COUNT(*) FROM transactions WHERE category_id = ?",
                (category_id,),
            ).fetchone()[0]
            budget_count = conn.execute(
                "SELECT COUNT(*) FROM budgets WHERE category_id = ?",
                (category_id,),
            ).fetchone()[0]
            if tx_count > 0 or budget_count > 0:
                raise ValueError(
                    "Нельзя удалить категорию, по которой есть операции или бюджеты. "
                    "Сначала измените категорию у связанных записей."
                )

            conn.execute(
                "DELETE FROM categories WHERE id = ? AND user_id = ?",
                (category_id, user_id),
            )
            conn.commit()

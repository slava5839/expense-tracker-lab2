"""Фича 2: месячные бюджеты по категориям расходов с порогами 80% и 100%."""

from __future__ import annotations

import re

from app.db import Database
from app.services.transactions import parse_amount

WARNING_THRESHOLD_PERCENT = 80.0
EXCEEDED_THRESHOLD_PERCENT = 100.0
MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def validate_month(month: str) -> str:
    """Проверяет формат месяца YYYY-MM."""
    clean = month.strip()
    if not MONTH_PATTERN.match(clean):
        raise ValueError("Месяц должен быть указан в формате ГГГГ-ММ (например, 2026-11).")
    return clean


def evaluate_budget_status(limit_amount: float, spent_amount: float) -> dict:
    """Изолированный расчет остатка, процента использования и статуса бюджета.

    Пороги фиксированы:
    - < 80% -> 'normal'
    - >= 80% и < 100% -> 'warning'
    - >= 100% -> 'exceeded'
    """
    if limit_amount <= 0:
        raise ValueError("Лимит бюджета должен быть больше нуля.")
    if spent_amount < 0:
        raise ValueError("Сумма расходов не может быть отрицательной.")

    spent = round(spent_amount, 2)
    limit = round(limit_amount, 2)
    remaining = round(limit - spent, 2)
    percent = round((spent / limit) * 100.0, 1)
    overspend = round(max(0.0, spent - limit), 2)

    if percent >= EXCEEDED_THRESHOLD_PERCENT:
        status = "exceeded"
        if overspend > 0:
            status_label = f"Превышен (+{overspend:.2f} ₽)"
        else:
            status_label = "Лимит исчерпан (100%)"
    elif percent >= WARNING_THRESHOLD_PERCENT:
        status = "warning"
        status_label = "Близко к лимиту (>=80%)"
    else:
        status = "normal"
        status_label = "В пределах нормы"

    return {
        "limit_amount": limit,
        "spent_amount": spent,
        "remaining": remaining,
        "overspend": overspend,
        "usage_percent": percent,
        "status": status,
        "status_label": status_label,
    }


class BudgetService:
    """Управление месячными бюджетами по категориям расходов."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def set_budget(
        self,
        user_id: int,
        category_id: int,
        month: str,
        raw_limit: str | float | int,
    ) -> dict:
        """Создает или обновляет бюджет (разрешено только для категорий расходов)."""
        clean_month = validate_month(month)
        limit_amount = parse_amount(raw_limit)

        with self.db.connect() as conn:
            cat = conn.execute(
                """
                SELECT id, name, type FROM categories
                WHERE id = ? AND (user_id IS NULL OR user_id = ?)
                """,
                (category_id, user_id),
            ).fetchone()
            if cat is None:
                raise ValueError("Категория не найдена.")
            if cat["type"] != "expense":
                raise ValueError("Бюджет можно задавать только для категорий расходов.")

            conn.execute(
                """
                INSERT INTO budgets (user_id, category_id, month, limit_amount)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (user_id, category_id, month)
                DO UPDATE SET limit_amount = excluded.limit_amount
                """,
                (user_id, category_id, clean_month, limit_amount),
            )
            conn.commit()

            row = conn.execute(
                """
                SELECT id, user_id, category_id, month, limit_amount
                FROM budgets
                WHERE user_id = ? AND category_id = ? AND month = ?
                """,
                (user_id, category_id, clean_month),
            ).fetchone()
            return dict(row)

    def delete_budget(self, user_id: int, budget_id: int) -> None:
        """Удаляет бюджет, не затрагивая финансовые операции."""
        with self.db.connect() as conn:
            cursor = conn.execute(
                "DELETE FROM budgets WHERE id = ? AND user_id = ?",
                (budget_id, user_id),
            )
            conn.commit()
            if cursor.rowcount == 0:
                raise ValueError("Бюджет не найден.")

    def get_monthly_budgets(self, user_id: int, month: str) -> list[dict]:
        """Возвращает бюджеты пользователя за месяц с расчетом факта и статусов."""
        clean_month = validate_month(month)
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    b.id,
                    b.category_id,
                    c.name AS category_name,
                    b.month,
                    b.limit_amount,
                    COALESCE(SUM(t.amount), 0.0) AS spent_amount
                FROM budgets b
                JOIN categories c ON b.category_id = c.id
                LEFT JOIN transactions t
                    ON t.user_id = b.user_id
                    AND t.category_id = b.category_id
                    AND substr(t.date, 1, 7) = b.month
                WHERE b.user_id = ? AND b.month = ? AND c.type = 'expense'
                GROUP BY b.id, b.category_id, c.name, b.month, b.limit_amount
                ORDER BY c.name ASC
                """,
                (user_id, clean_month),
            ).fetchall()

        results: list[dict] = []
        for row in rows:
            metrics = evaluate_budget_status(row["limit_amount"], row["spent_amount"])
            results.append(
                {
                    "id": row["id"],
                    "category_id": row["category_id"],
                    "category_name": row["category_name"],
                    "month": row["month"],
                    **metrics,
                }
            )
        return results

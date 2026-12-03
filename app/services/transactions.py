"""Фича 1: учет финансовых операций, валидация, фильтрация и расчет баланса."""

from __future__ import annotations

from datetime import datetime

from app.db import Database


def parse_amount(raw_amount: str | float | int) -> float:
    """Проверяет и преобразует сумму в положительное число с 2 знаками."""
    if isinstance(raw_amount, str):
        normalized = raw_amount.strip().replace(",", ".").replace(" ", "")
        if not normalized:
            raise ValueError("Введите сумму операции.")
        try:
            value = float(normalized)
        except ValueError as exc:
            raise ValueError("Сумма должна быть числом.") from exc
    else:
        value = float(raw_amount)

    if value <= 0:
        raise ValueError("Сумма должна быть больше нуля.")
    return round(value, 2)


def parse_date_to_iso(raw_date: str) -> str:
    """Принимает дату в формате ДД.ММ.ГГГГ или YYYY-MM-DD и возвращает YYYY-MM-DD."""
    clean = raw_date.strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(clean, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError("Дата должна быть указана в формате ДД.ММ.ГГГГ.")


def format_iso_to_display(iso_date: str) -> str:
    """Преобразует дату YYYY-MM-DD в формат ДД.ММ.ГГГГ для интерфейса."""
    return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%d.%m.%Y")


def filter_transactions_list(
    transactions: list[dict],
    tx_type: str | None = None,
    category_id: int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search_text: str | None = None,
) -> list[dict]:
    """Изолированная функция фильтрации списка операций (для unit-тестов и UI)."""
    iso_from = parse_date_to_iso(date_from) if date_from and date_from.strip() else None
    iso_to = parse_date_to_iso(date_to) if date_to and date_to.strip() else None
    if iso_from and iso_to and iso_from > iso_to:
        raise ValueError("Дата начала периода не может быть позже даты окончания.")

    query = search_text.strip().lower() if search_text else ""
    result: list[dict] = []
    for item in transactions:
        if tx_type and item["type"] != tx_type:
            continue
        if category_id is not None and item["category_id"] != category_id:
            continue
        if iso_from and item["date"] < iso_from:
            continue
        if iso_to and item["date"] > iso_to:
            continue
        if query:
            haystack = f"{item.get('comment', '')} {item.get('category_name', '')}".lower()
            if query not in haystack:
                continue
        result.append(item)
    return result


def calculate_summary(transactions: list[dict]) -> dict[str, float]:
    """Вычисляет общие доходы, расходы и итоговый баланс по выборке операций."""
    income = round(
        sum(item["amount"] for item in transactions if item["type"] == "income"),
        2,
    )
    expense = round(
        sum(item["amount"] for item in transactions if item["type"] == "expense"),
        2,
    )
    return {
        "income": income,
        "expense": expense,
        "balance": round(income - expense, 2),
        "count": len(transactions),
    }


class TransactionService:
    """CRUD-операции с финансовыми транзакциями в SQLite."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def _ensure_category_accessible(
        self,
        conn,
        user_id: int,
        category_id: int,
        expected_type: str | None = None,
    ) -> None:
        row = conn.execute(
            """
            SELECT id, type FROM categories
            WHERE id = ? AND (user_id IS NULL OR user_id = ?)
            """,
            (category_id, user_id),
        ).fetchone()
        if row is None:
            raise ValueError("Выбранная категория не найдена или недоступна.")
        if expected_type and row["type"] != expected_type:
            raise ValueError("Тип категории не соответствует выбранному типу операции.")

    def create_transaction(
        self,
        user_id: int,
        category_id: int,
        raw_amount: str | float | int,
        raw_date: str,
        comment: str = "",
        expected_type: str | None = None,
    ) -> int:
        """Создает новую финансовую операцию и возвращает ее ID."""
        amount = parse_amount(raw_amount)
        iso_date = parse_date_to_iso(raw_date)
        clean_comment = comment.strip()

        with self.db.connect() as conn:
            self._ensure_category_accessible(conn, user_id, category_id, expected_type)
            cursor = conn.execute(
                """
                INSERT INTO transactions (user_id, category_id, amount, date, comment)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, category_id, amount, iso_date, clean_comment),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def update_transaction(
        self,
        user_id: int,
        transaction_id: int,
        category_id: int,
        raw_amount: str | float | int,
        raw_date: str,
        comment: str = "",
        expected_type: str | None = None,
    ) -> None:
        """Обновляет существующую операцию текущего пользователя."""
        amount = parse_amount(raw_amount)
        iso_date = parse_date_to_iso(raw_date)
        clean_comment = comment.strip()

        with self.db.connect() as conn:
            self._ensure_category_accessible(conn, user_id, category_id, expected_type)
            cursor = conn.execute(
                """
                UPDATE transactions
                SET category_id = ?, amount = ?, date = ?, comment = ?
                WHERE id = ? AND user_id = ?
                """,
                (category_id, amount, iso_date, clean_comment, transaction_id, user_id),
            )
            conn.commit()
            if cursor.rowcount == 0:
                raise ValueError("Операция не найдена или недоступна.")

    def delete_transaction(self, user_id: int, transaction_id: int) -> None:
        """Удаляет операцию текущего пользователя."""
        with self.db.connect() as conn:
            cursor = conn.execute(
                "DELETE FROM transactions WHERE id = ? AND user_id = ?",
                (transaction_id, user_id),
            )
            conn.commit()
            if cursor.rowcount == 0:
                raise ValueError("Операция не найдена или недоступна.")

    def list_transactions(
        self,
        user_id: int,
        tx_type: str | None = None,
        category_id: int | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        search_text: str | None = None,
    ) -> list[dict]:
        """Возвращает список операций пользователя с применением фильтров."""
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    t.id,
                    t.user_id,
                    t.category_id,
                    c.name AS category_name,
                    c.type AS type,
                    t.amount,
                    t.date,
                    t.comment
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.user_id = ?
                ORDER BY t.date DESC, t.id DESC
                """,
                (user_id,),
            ).fetchall()

        all_items = [dict(row) for row in rows]
        return filter_transactions_list(
            all_items,
            tx_type=tx_type,
            category_id=category_id,
            date_from=date_from,
            date_to=date_to,
            search_text=search_text,
        )

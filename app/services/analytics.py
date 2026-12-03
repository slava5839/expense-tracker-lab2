"""Фича 3: аналитика доходов и расходов, сравнение с прошлым месяцем и экспорт CSV."""

from __future__ import annotations

import csv
from pathlib import Path

from app.db import Database
from app.services.budgets import BudgetService, validate_month
from app.services.transactions import format_iso_to_display


def get_previous_month(month: str) -> str:
    """Возвращает предыдущий месяц в формате YYYY-MM."""
    clean = validate_month(month)
    year, month_num = map(int, clean.split("-"))
    if month_num == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month_num - 1:02d}"


def get_last_n_months(month: str, count: int = 6) -> list[str]:
    """Возвращает список из N месяцев по возрастанию, заканчивая указанным."""
    clean = validate_month(month)
    months = [clean]
    cur = clean
    for _ in range(count - 1):
        cur = get_previous_month(cur)
        months.append(cur)
    months.reverse()
    return months


def calculate_category_shares(totals: dict[str, float]) -> list[dict]:
    """Вычисляет сумму и долю (%) каждой категории в общей сумме."""
    grand_total = sum(v for v in totals.values() if v > 0)
    if grand_total <= 0:
        return []
    shares = [
        {
            "category": name,
            "amount": round(amount, 2),
            "share_percent": round((amount / grand_total) * 100.0, 1),
        }
        for name, amount in totals.items()
        if amount > 0
    ]
    shares.sort(key=lambda item: item["amount"], reverse=True)
    return shares


def compare_periods(
    current_totals: dict[str, float],
    previous_totals: dict[str, float],
    budget_map: dict[str, dict] | None = None,
) -> list[dict]:
    """Сравнивает выбранный месяц с предыдущим по каждой категории.

    При нулевом значении прошлого месяца вместо ошибки выводится
    «нет базы для сравнения».
    """
    budget_lookup = budget_map or {}
    all_categories = sorted(
        set(current_totals.keys()) | set(previous_totals.keys())
    )
    grand_current = sum(v for v in current_totals.values() if v > 0)

    rows: list[dict] = []
    for name in all_categories:
        cur_val = round(current_totals.get(name, 0.0), 2)
        prev_val = round(previous_totals.get(name, 0.0), 2)
        diff = round(cur_val - prev_val, 2)
        share = round((cur_val / grand_current) * 100.0, 1) if grand_current > 0 else 0.0

        if prev_val == 0:
            change_percent = None
            change_display = "нет базы для сравнения"
        else:
            change_percent = round((diff / prev_val) * 100.0, 1)
            sign = "+" if change_percent > 0 else ""
            change_display = f"{sign}{change_percent:.1f}%"

        budget_info = budget_lookup.get(name)
        rows.append(
            {
                "category": name,
                "current_amount": cur_val,
                "previous_amount": prev_val,
                "diff_amount": diff,
                "change_percent": change_percent,
                "change_display": change_display,
                "share_percent": share,
                "budget_limit": budget_info["limit_amount"] if budget_info else None,
                "budget_usage_percent": (
                    budget_info["usage_percent"] if budget_info else None
                ),
            }
        )

    rows.sort(key=lambda item: item["current_amount"], reverse=True)
    return rows


def export_transactions_to_csv(
    filepath: str | Path,
    transactions: list[dict],
) -> int:
    """Экспортирует список операций в CSV (UTF-8-SIG, разделитель ';')."""
    headers = ["Дата", "Тип", "Категория", "Сумма", "Комментарий"]
    type_labels = {"income": "Доход", "expense": "Расход"}
    with open(filepath, mode="w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file, delimiter=";")
        writer.writerow(headers)
        for item in transactions:
            writer.writerow(
                [
                    format_iso_to_display(item["date"]),
                    type_labels.get(item["type"], item["type"]),
                    item["category_name"],
                    f"{item['amount']:.2f}",
                    item.get("comment", ""),
                ]
            )
    return len(transactions)


def export_analytics_to_csv(
    filepath: str | Path,
    comparison_rows: list[dict],
    month: str,
    prev_month: str,
    tx_type: str,
) -> int:
    """Экспортирует сравнительную аналитику и сведения о бюджетах в CSV."""
    type_label = "Расходы" if tx_type == "expense" else "Доходы"
    headers = [
        "Категория",
        f"{type_label} ({month})",
        f"{type_label} ({prev_month})",
        "Разница",
        "Изменение (%)",
        "Доля (%)",
        "Лимит бюджета",
        "Использование бюджета (%)",
    ]
    with open(filepath, mode="w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file, delimiter=";")
        writer.writerow(headers)
        for row in comparison_rows:
            writer.writerow(
                [
                    row["category"],
                    f"{row['current_amount']:.2f}",
                    f"{row['previous_amount']:.2f}",
                    f"{row['diff_amount']:.2f}",
                    row["change_display"],
                    f"{row['share_percent']:.1f}%",
                    (
                        f"{row['budget_limit']:.2f}"
                        if row["budget_limit"] is not None
                        else "—"
                    ),
                    (
                        f"{row['budget_usage_percent']:.1f}%"
                        if row["budget_usage_percent"] is not None
                        else "—"
                    ),
                ]
            )
    return len(comparison_rows)


class AnalyticsService:
    """Аналитика доходов и расходов с привязкой к SQLite."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self.budget_service = BudgetService(db)

    def _category_totals_for_month(
        self,
        user_id: int,
        month: str,
        tx_type: str,
    ) -> dict[str, float]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT c.name, SUM(t.amount) AS total
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.user_id = ?
                  AND c.type = ?
                  AND substr(t.date, 1, 7) = ?
                GROUP BY c.id, c.name
                """,
                (user_id, tx_type, month),
            ).fetchall()
        return {row["name"]: round(float(row["total"]), 2) for row in rows}

    def get_month_summary(self, user_id: int, month: str) -> dict[str, float]:
        """Возвращает общие доходы, расходы и баланс за выбранный месяц."""
        clean_month = validate_month(month)
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT c.type, COALESCE(SUM(t.amount), 0.0) AS total
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.user_id = ? AND substr(t.date, 1, 7) = ?
                GROUP BY c.type
                """,
                (user_id, clean_month),
            ).fetchall()
        totals = {"income": 0.0, "expense": 0.0}
        for row in rows:
            totals[row["type"]] = round(float(row["total"]), 2)
        totals["balance"] = round(totals["income"] - totals["expense"], 2)
        return totals

    def get_period_comparison(
        self,
        user_id: int,
        month: str,
        tx_type: str = "expense",
    ) -> dict:
        """Сравнивает выбранный месяц с предыдущим по доходам или расходам."""
        clean_month = validate_month(month)
        prev_month = get_previous_month(clean_month)
        current_totals = self._category_totals_for_month(user_id, clean_month, tx_type)
        previous_totals = self._category_totals_for_month(user_id, prev_month, tx_type)

        budget_map: dict[str, dict] = {}
        if tx_type == "expense":
            for b_row in self.budget_service.get_monthly_budgets(user_id, clean_month):
                budget_map[b_row["category_name"]] = b_row

        comparison = compare_periods(current_totals, previous_totals, budget_map)
        shares = calculate_category_shares(current_totals)
        return {
            "month": clean_month,
            "previous_month": prev_month,
            "type": tx_type,
            "rows": comparison,
            "shares": shares,
            "summary": self.get_month_summary(user_id, clean_month),
        }

    def get_six_month_dynamics(self, user_id: int, month: str) -> list[dict]:
        """Возвращает доходы, расходы и баланс за последние 6 месяцев."""
        months = get_last_n_months(month, count=6)
        dynamics: list[dict] = []
        for m_str in months:
            summary = self.get_month_summary(user_id, m_str)
            dynamics.append(
                {
                    "month": m_str,
                    "income": summary["income"],
                    "expense": summary["expense"],
                    "balance": summary["balance"],
                }
            )
        return dynamics

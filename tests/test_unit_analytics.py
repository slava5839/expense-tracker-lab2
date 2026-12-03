"""Unit-тесты изолированной логики аналитики, сравнения периодов и CSV-экспорта."""

from __future__ import annotations

import csv
from pathlib import Path
import tempfile
import unittest

from app.services.analytics import (
    calculate_category_shares,
    compare_periods,
    export_analytics_to_csv,
    export_transactions_to_csv,
    get_last_n_months,
    get_previous_month,
)


class TestAnalyticsUnit(unittest.TestCase):
    """Проверка расчетов долей, сравнения месяцев и экспорта CSV."""

    def test_previous_month_and_last_six_months(self) -> None:
        self.assertEqual(get_previous_month("2026-11"), "2026-10")
        self.assertEqual(get_previous_month("2026-01"), "2025-12")
        self.assertEqual(
            get_last_n_months("2026-03", count=6),
            ["2025-10", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03"],
        )

    def test_calculate_category_shares(self) -> None:
        shares = calculate_category_shares({"Еда": 3000.0, "Транспорт": 1000.0})
        self.assertEqual(len(shares), 2)
        self.assertEqual(shares[0]["category"], "Еда")
        self.assertEqual(shares[0]["share_percent"], 75.0)
        self.assertEqual(shares[1]["share_percent"], 25.0)
        self.assertEqual(calculate_category_shares({}), [])

    def test_compare_periods_with_zero_base(self) -> None:
        current = {"Еда": 6000.0, "Развлечения": 2000.0}
        previous = {"Еда": 4000.0, "Транспорт": 1000.0}
        rows = compare_periods(current, previous)
        by_name = {row["category"]: row for row in rows}

        self.assertEqual(by_name["Еда"]["diff_amount"], 2000.0)
        self.assertEqual(by_name["Еда"]["change_percent"], 50.0)
        self.assertEqual(by_name["Еда"]["change_display"], "+50.0%")

        # Новая категория без данных в прошлом месяце -> без деления на 0
        self.assertIsNone(by_name["Развлечения"]["change_percent"])
        self.assertEqual(
            by_name["Развлечения"]["change_display"],
            "нет базы для сравнения",
        )

        # Категория была в прошлом месяце, но 0 в текущем -> -100%
        self.assertEqual(by_name["Транспорт"]["change_percent"], -100.0)
        self.assertEqual(by_name["Транспорт"]["change_display"], "-100.0%")

    def test_export_csv_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tx_path = Path(tmp_dir) / "ops.csv"
            tx_rows = [
                {
                    "date": "2026-11-18",
                    "type": "expense",
                    "category_name": "Еда",
                    "amount": 550.0,
                    "comment": "Обед",
                }
            ]
            written = export_transactions_to_csv(tx_path, tx_rows)
            self.assertEqual(written, 1)
            with open(tx_path, encoding="utf-8-sig") as f:
                data = list(csv.reader(f, delimiter=";"))
            self.assertEqual(data[0][0], "Дата")
            self.assertEqual(data[1], ["18.11.2026", "Расход", "Еда", "550.00", "Обед"])

            an_path = Path(tmp_dir) / "analytics.csv"
            comp = compare_periods({"Еда": 5000.0}, {"Еда": 4000.0})
            written_an = export_analytics_to_csv(
                an_path, comp, "2026-11", "2026-10", "expense"
            )
            self.assertEqual(written_an, 1)
            self.assertTrue(an_path.exists())


if __name__ == "__main__":
    unittest.main()

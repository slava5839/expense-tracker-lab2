"""Unit-тесты изолированной бизнес-логики бюджетов (пороги 80% и 100%)."""

from __future__ import annotations

import unittest

from app.services.budgets import evaluate_budget_status, validate_month


class TestBudgetsUnit(unittest.TestCase):
    """Проверка расчетов остатка, процентов и предупреждений без БД."""

    def test_validate_month(self) -> None:
        self.assertEqual(validate_month("2026-11"), "2026-11")
        for bad_month in ("2026-00", "2026-13", "11.2026", "2026-1"):
            with self.assertRaises(ValueError):
                validate_month(bad_month)

    def test_budget_status_normal(self) -> None:
        result = evaluate_budget_status(limit_amount=10000.0, spent_amount=5000.0)
        self.assertEqual(result["remaining"], 5000.0)
        self.assertEqual(result["usage_percent"], 50.0)
        self.assertEqual(result["overspend"], 0.0)
        self.assertEqual(result["status"], "normal")

    def test_budget_status_warning_at_80_percent(self) -> None:
        result = evaluate_budget_status(limit_amount=10000.0, spent_amount=8000.0)
        self.assertEqual(result["remaining"], 2000.0)
        self.assertEqual(result["usage_percent"], 80.0)
        self.assertEqual(result["status"], "warning")

    def test_budget_status_exceeded_at_and_above_100_percent(self) -> None:
        exact = evaluate_budget_status(limit_amount=5000.0, spent_amount=5000.0)
        self.assertEqual(exact["usage_percent"], 100.0)
        self.assertEqual(exact["status"], "exceeded")
        self.assertEqual(exact["overspend"], 0.0)

        over = evaluate_budget_status(limit_amount=5000.0, spent_amount=6250.0)
        self.assertEqual(over["remaining"], -1250.0)
        self.assertEqual(over["overspend"], 1250.0)
        self.assertEqual(over["usage_percent"], 125.0)
        self.assertEqual(over["status"], "exceeded")

    def test_budget_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_budget_status(limit_amount=0.0, spent_amount=100.0)
        with self.assertRaises(ValueError):
            evaluate_budget_status(limit_amount=1000.0, spent_amount=-10.0)


if __name__ == "__main__":
    unittest.main()

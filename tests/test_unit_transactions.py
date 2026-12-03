"""Unit-тесты изолированной бизнес-логики операций, валидации и фильтрации."""

from __future__ import annotations

import unittest

from app.auth import hash_password, validate_credentials, verify_password
from app.services.categories import validate_category
from app.services.transactions import (
    calculate_summary,
    filter_transactions_list,
    format_iso_to_display,
    parse_amount,
    parse_date_to_iso,
)


class TestTransactionsUnit(unittest.TestCase):
    """Проверка валидации, фильтрации и подсчета баланса без обращения к БД."""

    def setUp(self) -> None:
        self.sample_tx = [
            {
                "id": 1,
                "category_id": 1,
                "category_name": "Зарплата",
                "type": "income",
                "amount": 60000.0,
                "date": "2026-11-05",
                "comment": "Аванс за ноябрь",
            },
            {
                "id": 2,
                "category_id": 5,
                "category_name": "Еда",
                "type": "expense",
                "amount": 1500.5,
                "date": "2026-11-10",
                "comment": "Продукты в магазине",
            },
            {
                "id": 3,
                "category_id": 6,
                "category_name": "Транспорт",
                "type": "expense",
                "amount": 800.0,
                "date": "2026-10-20",
                "comment": "Проездной билет",
            },
        ]

    def test_parse_amount_valid(self) -> None:
        self.assertEqual(parse_amount("1250,5"), 1250.5)
        self.assertEqual(parse_amount(" 3 000.00 "), 3000.0)
        self.assertEqual(parse_amount(42), 42.0)

    def test_parse_amount_invalid(self) -> None:
        for bad_value in ("", "abc", "0", "-100", -5):
            with self.assertRaises(ValueError):
                parse_amount(bad_value)

    def test_parse_and_format_date(self) -> None:
        self.assertEqual(parse_date_to_iso("18.11.2026"), "2026-11-18")
        self.assertEqual(parse_date_to_iso("2026-11-18"), "2026-11-18")
        self.assertEqual(format_iso_to_display("2026-11-18"), "18.11.2026")
        with self.assertRaises(ValueError):
            parse_date_to_iso("31.02.2026")

    def test_filter_by_type_and_search(self) -> None:
        expenses = filter_transactions_list(self.sample_tx, tx_type="expense")
        self.assertEqual(len(expenses), 2)

        by_text = filter_transactions_list(self.sample_tx, search_text="продукт")
        self.assertEqual([t["id"] for t in by_text], [2])

    def test_filter_by_date_range_and_invalid_range(self) -> None:
        nov_only = filter_transactions_list(
            self.sample_tx,
            date_from="01.11.2026",
            date_to="30.11.2026",
        )
        self.assertEqual([t["id"] for t in nov_only], [1, 2])

        with self.assertRaises(ValueError):
            filter_transactions_list(
                self.sample_tx,
                date_from="20.11.2026",
                date_to="01.11.2026",
            )

    def test_calculate_summary(self) -> None:
        summary = calculate_summary(self.sample_tx)
        self.assertEqual(summary["income"], 60000.0)
        self.assertEqual(summary["expense"], 2300.5)
        self.assertEqual(summary["balance"], 57699.5)
        self.assertEqual(summary["count"], 3)

    def test_password_hashing_and_validation(self) -> None:
        login, pwd = validate_credentials("  student1  ", "secret123")
        self.assertEqual(login, "student1")
        hashed = hash_password(pwd)
        self.assertNotEqual(hashed, pwd)
        self.assertTrue(verify_password("secret123", hashed))
        self.assertFalse(verify_password("wrongpass", hashed))

        with self.assertRaises(ValueError):
            validate_credentials("ab", "1234")
        with self.assertRaises(ValueError):
            validate_credentials("user name", "1234")
        with self.assertRaises(ValueError):
            validate_credentials("valid_user", "123")

    def test_validate_category(self) -> None:
        self.assertEqual(validate_category("  Кофе  ", "expense"), ("Кофе", "expense"))
        with self.assertRaises(ValueError):
            validate_category("   ", "expense")
        with self.assertRaises(ValueError):
            validate_category("Тест", "unknown")


if __name__ == "__main__":
    unittest.main()

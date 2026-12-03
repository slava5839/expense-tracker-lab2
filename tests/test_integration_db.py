"""Интеграционные тесты взаимодействия с изолированной БД test_budget.db."""

from __future__ import annotations

from pathlib import Path
import unittest

from app.auth import AuthService
from app.db import TEST_DB_PATH, Database
from app.services.analytics import AnalyticsService
from app.services.budgets import BudgetService
from app.services.categories import CategoryService
from app.services.transactions import TransactionService


class TestDatabaseIntegration(unittest.TestCase):
    """Интеграционные тесты регистрации, авторизации и всех фич на test_budget.db."""

    def setUp(self) -> None:
        self.db_path = Path(TEST_DB_PATH)
        if self.db_path.exists():
            self.db_path.unlink()
        self.db = Database(self.db_path)
        self.db.initialize()

        self.auth = AuthService(self.db)
        self.categories = CategoryService(self.db)
        self.transactions = TransactionService(self.db)
        self.budgets = BudgetService(self.db)
        self.analytics = AnalyticsService(self.db)

    def tearDown(self) -> None:
        if self.db_path.exists():
            self.db_path.unlink()

    def test_register_and_authenticate_flow(self) -> None:
        user = self.auth.register("nikita_test", "pass1234")
        self.assertGreater(user["id"], 0)
        self.assertEqual(user["login"], "nikita_test")

        # Успешная авторизация
        logged_in = self.auth.authenticate("nikita_test", "pass1234")
        self.assertEqual(logged_in["id"], user["id"])

        # Дубликат логина запрещен
        with self.assertRaises(ValueError):
            self.auth.register("nikita_test", "another123")

        # Неверный пароль и несуществующий пользователь
        with self.assertRaises(ValueError):
            self.auth.authenticate("nikita_test", "wrongpass")
        with self.assertRaises(ValueError):
            self.auth.authenticate("ghost_user", "pass1234")

    def test_default_categories_idempotent_and_user_isolation(self) -> None:
        # Повторная инициализация не создает дубликаты
        self.db.initialize()
        u1 = self.auth.register("user_one", "pass1234")
        u2 = self.auth.register("user_two", "pass1234")

        default_count = len(self.categories.list_categories(u1["id"]))
        self.assertEqual(default_count, 10)

        custom_cat = self.categories.create_category(u1["id"], "Подписки", "expense")
        u1_names = [c["name"] for c in self.categories.list_categories(u1["id"])]
        u2_names = [c["name"] for c in self.categories.list_categories(u2["id"])]

        self.assertIn("Подписки", u1_names)
        self.assertNotIn("Подписки", u2_names)

        # Стандартные категории удалить нельзя
        food_cat = next(
            c for c in self.categories.list_categories(u1["id"], "expense") if c["name"] == "Еда"
        )
        with self.assertRaises(ValueError):
            self.categories.delete_category(u1["id"], food_cat["id"])

        # Неиспользуемую личную категорию можно удалить
        self.categories.delete_category(u1["id"], custom_cat["id"])

    def test_transactions_crud_and_restrict_category_delete(self) -> None:
        user = self.auth.register("tx_user", "pass1234")
        custom_cat = self.categories.create_category(user["id"], "Кофейни", "expense")

        tx_id = self.transactions.create_transaction(
            user_id=user["id"],
            category_id=custom_cat["id"],
            raw_amount="450",
            raw_date="15.11.2026",
            comment="Капучино",
            expected_type="expense",
        )

        # Нельзя удалить категорию, пока есть связанная операция (RESTRICT)
        with self.assertRaises(ValueError):
            self.categories.delete_category(user["id"], custom_cat["id"])

        # Обновление и удаление операции
        self.transactions.update_transaction(
            user_id=user["id"],
            transaction_id=tx_id,
            category_id=custom_cat["id"],
            raw_amount="500",
            raw_date="16.11.2026",
            comment="Капучино и круассан",
            expected_type="expense",
        )
        items = self.transactions.list_transactions(user["id"])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["amount"], 500.0)

        self.transactions.delete_transaction(user["id"], tx_id)
        # Теперь категорию можно удалить
        self.categories.delete_category(user["id"], custom_cat["id"])

    def test_budgets_expense_only_and_thresholds(self) -> None:
        user = self.auth.register("budget_user", "pass1234")
        income_cat = self.categories.list_categories(user["id"], "income")[0]
        expense_cat = next(
            c for c in self.categories.list_categories(user["id"], "expense") if c["name"] == "Еда"
        )

        # Бюджет для категории доходов должен отклоняться
        with self.assertRaises(ValueError):
            self.budgets.set_budget(user["id"], income_cat["id"], "2026-11", 50000)

        # Задаем бюджет 10000 и тратим 8500 -> статус warning
        self.budgets.set_budget(user["id"], expense_cat["id"], "2026-11", 10000)
        self.transactions.create_transaction(
            user["id"], expense_cat["id"], 8500, "10.11.2026", "Продукты"
        )
        rows = self.budgets.get_monthly_budgets(user["id"], "2026-11")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "warning")
        self.assertEqual(rows[0]["usage_percent"], 85.0)

        # Добавляем еще 2000 -> статус exceeded (+500)
        self.transactions.create_transaction(
            user["id"], expense_cat["id"], 2000, "12.11.2026", "Ужин"
        )
        rows_after = self.budgets.get_monthly_budgets(user["id"], "2026-11")
        self.assertEqual(rows_after[0]["status"], "exceeded")
        self.assertEqual(rows_after[0]["overspend"], 500.0)

    def test_analytics_period_comparison_and_dynamics(self) -> None:
        user = self.auth.register("an_user", "pass1234")
        food = next(
            c for c in self.categories.list_categories(user["id"], "expense") if c["name"] == "Еда"
        )
        salary = next(
            c for c in self.categories.list_categories(user["id"], "income") if c["name"] == "Зарплата"
        )

        # Октябрь: Еда 4000, Зарплата 50000
        self.transactions.create_transaction(user["id"], food["id"], 4000, "10.10.2026")
        self.transactions.create_transaction(user["id"], salary["id"], 50000, "05.10.2026")
        # Ноябрь: Еда 5000 (+25%), Зарплата 55000 (+10%)
        self.transactions.create_transaction(user["id"], food["id"], 5000, "10.11.2026")
        self.transactions.create_transaction(user["id"], salary["id"], 55000, "05.11.2026")

        exp_report = self.analytics.get_period_comparison(user["id"], "2026-11", "expense")
        self.assertEqual(exp_report["previous_month"], "2026-10")
        self.assertEqual(exp_report["rows"][0]["change_display"], "+25.0%")

        inc_report = self.analytics.get_period_comparison(user["id"], "2026-11", "income")
        self.assertEqual(inc_report["rows"][0]["change_display"], "+10.0%")

        dynamics = self.analytics.get_six_month_dynamics(user["id"], "2026-11")
        self.assertEqual(len(dynamics), 6)
        self.assertEqual(dynamics[-1]["month"], "2026-11")
        self.assertEqual(dynamics[-1]["balance"], 50000.0)


if __name__ == "__main__":
    unittest.main()

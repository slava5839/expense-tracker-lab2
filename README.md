# Трекер личных расходов (Лабораторная работа № 2)

Desktop-приложение на **Python 3 + Tkinter (`ttk`) + SQLite + Matplotlib** с отдельным проектом автотестов (`pytest` / `unittest`).

## Учтенные правки преподавателя
1. Из таблицы `budgets` удалено поле `warning_percent` — пороги предупреждения (**80%**) и превышения (**100%**) фиксированы в бизнес-логике (`app/services/budgets.py`).
2. Бюджеты разрешены **только для категорий расходов (`type = 'expense'`)** — ограничение действует и в UI, и в `BudgetService.set_budget()`.
3. На вкладке «Аналитика» выбирается **один месяц (`ГГГГ-ММ`)**, а предыдущий месяц вычисляется автоматически для сравнения.

## Установка и запуск

```bash
pip install -r requirements.txt
python -m app.main
```

При первом запуске автоматически создается основная база `budget.db` и заполняется стандартными категориями (`user_id IS NULL`).

## Запуск тестов (независимо через консоль)

Все тесты находятся в отдельной директории `tests/` и используют изолированную базу `test_budget.db`, которая автоматически создается и удаляется при каждом прогоне:

```bash
pytest -v
```

Или без установки `pytest` (через встроенный `unittest`):

```bash
python -m unittest discover -s tests -v
```

## Распределение модулей для коммитов команды в Git

1. **Базовый коммит (каркас):** `app/db.py`, `app/auth.py`, `app/ui/auth_window.py`, `app/ui/main_window.py`, `app/main.py`, `requirements.txt`.
2. **Участник 1 (Фича 1 — Операции и категории):** `app/services/categories.py`, `app/services/transactions.py`, `app/ui/tab_operations.py`, `app/ui/tab_categories.py`, `tests/test_unit_transactions.py`.
3. **Участник 2 (Фича 2 — Бюджеты):** `app/services/budgets.py`, `app/ui/tab_budgets.py`, `tests/test_unit_budgets.py`.
4. **Участник 3 (Фича 3 — Аналитика, экспорт CSV и интеграционные тесты):** `app/services/analytics.py`, `app/ui/tab_analytics.py`, `tests/test_unit_analytics.py`, `tests/test_integration_db.py`.

"""Главное окно приложения в минималистичном стиле Apple."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from app.db import Database
from app.services.analytics import AnalyticsService
from app.services.budgets import BudgetService
from app.services.categories import CategoryService
from app.services.transactions import TransactionService
from app.ui.tab_analytics import AnalyticsTab
from app.ui.tab_budgets import BudgetsTab
from app.ui.tab_categories import CategoriesTab
from app.ui.tab_operations import OperationsTab
from app.ui.theme import ACCENT_BLUE, BG_APP, BG_CARD, BORDER_COLOR

HELP_TEXT = (
    "Трекер личных расходов — краткое руководство:\n\n"
    "1. Вкладка «Операции»: добавляйте, редактируйте и удаляйте доходы и расходы. "
    "При выборе типа операции список категорий обновляется автоматически. "
    "Используйте верхнюю панель для фильтрации и поиска.\n\n"
    "2. Вкладка «Бюджеты»: задавайте месячные лимиты для категорий расходов. "
    "При достижении 80% лимита строка выделяется предупреждением, "
    "при 100% и выше — отображается превышение и перерасход.\n\n"
    "3. Вкладка «Аналитика»: выберите месяц (сравнение выполняется автоматически "
    "с предыдущим месяцем) и переключите «Расходы / Доходы». Доступны графики "
    "долей и динамики за 6 месяцев, а также экспорт в CSV.\n\n"
    "4. Вкладка «Категории»: просматривайте стандартные категории и создавайте "
    "собственные. Удалить можно только личную категорию без связанных операций."
)


class MainWindow:
    """Контейнер главного окна с хедером, 4 вкладками и строкой состояния."""

    def __init__(
        self,
        root: tk.Tk,
        db: Database,
        user: dict,
        on_logout: Callable[[], None],
    ) -> None:
        self.root = root
        self.db = db
        self.user = user
        self.on_logout = on_logout

        self.category_service = CategoryService(db)
        self.tx_service = TransactionService(db)
        self.budget_service = BudgetService(db)
        self.analytics_service = AnalyticsService(db)

        self.status_summary_var = tk.StringVar(value="")
        self.status_message_var = tk.StringVar(value="Готово к работе.")

        self._build_ui()
        self.refresh_all("Вход выполнен успешно.")

    def _build_ui(self) -> None:
        for widget in self.root.winfo_children():
            widget.destroy()

        self.root.title(f"Трекер личных расходов — {self.user['login']}")
        self.root.geometry("1100x740")
        self.root.minsize(960, 650)
        self.root.configure(bg=BG_APP)

        # Системное меню (Файл, Справка, Выйти)
        menu_bar = tk.Menu(self.root)
        file_menu = tk.Menu(menu_bar, tearoff=0)
        file_menu.add_command(
            label="Экспорт операций в CSV...",
            command=lambda: self.operations_tab.export_csv(),
        )
        file_menu.add_separator()
        file_menu.add_command(label="Выйти из аккаунта", command=self._handle_logout)
        file_menu.add_command(label="Закрыть приложение", command=self.root.destroy)

        menu_bar.add_cascade(label="Файл", menu=file_menu)
        menu_bar.add_command(label="Справка", command=self._show_help)
        menu_bar.add_command(label="Выйти", command=self._handle_logout)
        self.root.config(menu=menu_bar)

        # Минималистичная верхняя панель в стиле Apple
        header_bar = tk.Frame(self.root, bg=BG_CARD, height=54)
        header_bar.pack(fill=tk.X, side=tk.TOP)
        tk.Frame(self.root, bg=BORDER_COLOR, height=1).pack(fill=tk.X, side=tk.TOP)

        header_inner = ttk.Frame(header_bar, style="Header.TFrame", padding=(18, 10))
        header_inner.pack(fill=tk.X)

        ttk.Label(
            header_inner,
            text="Трекер расходов",
            style="AppTitle.TLabel",
        ).pack(side=tk.LEFT)

        ttk.Label(
            header_inner,
            text=f"  •  {self.user['login']}",
            style="CardMuted.TLabel",
        ).pack(side=tk.LEFT, pady=(2, 0))

        ttk.Button(
            header_inner,
            text="Выйти",
            style="Ghost.TButton",
            command=self._handle_logout,
        ).pack(side=tk.RIGHT)

        ttk.Button(
            header_inner,
            text="Справка",
            style="Ghost.TButton",
            command=self._show_help,
        ).pack(side=tk.RIGHT, padx=(0, 6))

        # Основная рабочая область с вкладками
        body = ttk.Frame(self.root, padding=(16, 12, 16, 8))
        body.pack(fill=tk.BOTH, expand=True)

        self.notebook = ttk.Notebook(body)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.operations_tab = OperationsTab(
            self.notebook,
            self.user,
            self.tx_service,
            self.category_service,
            on_data_changed=self.refresh_all,
            on_summary_updated=self._update_status_summary,
        )
        self.budgets_tab = BudgetsTab(
            self.notebook,
            self.user,
            self.budget_service,
            self.category_service,
            on_data_changed=self.refresh_all,
        )
        self.analytics_tab = AnalyticsTab(
            self.notebook,
            self.user,
            self.analytics_service,
            on_status_message=self._set_status_message,
        )
        self.categories_tab = CategoriesTab(
            self.notebook,
            self.user,
            self.category_service,
            on_data_changed=self.refresh_all,
        )

        self.notebook.add(self.operations_tab, text="Операции")
        self.notebook.add(self.budgets_tab, text="Бюджеты")
        self.notebook.add(self.analytics_tab, text="Аналитика")
        self.notebook.add(self.categories_tab, text="Категории")

        # Нижняя строка состояния с тонким разделителем
        tk.Frame(self.root, bg=BORDER_COLOR, height=1).pack(fill=tk.X, side=tk.BOTTOM)
        status_bar = ttk.Frame(self.root, style="Status.TFrame", padding=(16, 7))
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

        ttk.Label(
            status_bar,
            textvariable=self.status_summary_var,
            style="Muted.TLabel",
        ).pack(side=tk.LEFT)

        ttk.Label(
            status_bar,
            textvariable=self.status_message_var,
            style="Muted.TLabel",
            foreground=ACCENT_BLUE,
        ).pack(side=tk.RIGHT)

    def refresh_all(self, message: str = "") -> None:
        """Синхронизирует данные на всех четырех вкладках."""
        self.operations_tab.refresh()
        self.budgets_tab.refresh()
        self.analytics_tab.refresh()
        self.categories_tab.refresh()
        if message:
            self._set_status_message(message)

    def _update_status_summary(self, summary: dict) -> None:
        self.status_summary_var.set(
            f"Пользователь: {self.user['login']}   •   "
            f"Записей: {summary['count']}   •   "
            f"Доходы: +{summary['income']:.2f} ₽   •   "
            f"Расходы: -{summary['expense']:.2f} ₽   •   "
            f"Баланс: {summary['balance']:+.2f} ₽"
        )

    def _set_status_message(self, message: str) -> None:
        self.status_message_var.set(message)

    def _show_help(self) -> None:
        messagebox.showinfo("Справка", HELP_TEXT, parent=self.root)

    def _handle_logout(self) -> None:
        self.on_logout()

"""Вкладка «Бюджеты»: таблица, полоски прогресса на Canvas и цветные бейджи."""

from __future__ import annotations

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from app.services.budgets import BudgetService
from app.services.categories import CategoryService
from app.ui.theme import (
    BG_CARD,
    BORDER_COLOR,
    COLOR_AMBER,
    COLOR_GREEN,
    COLOR_RED,
    FONT_FAMILY,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    create_card,
)

STATUS_BADGE_STYLES = {
    "normal": ("#E8F7EE", COLOR_GREEN, "В норме"),
    "warning": ("#FFF4E5", COLOR_AMBER, "Близко к лимиту"),
    "exceeded": ("#FDECEC", COLOR_RED, "Превышен"),
}


class BudgetsTab(ttk.Frame):
    """Вкладка планирования месячных бюджетов только для категорий расходов."""

    def __init__(
        self,
        master: ttk.Notebook,
        user: dict,
        budget_service: BudgetService,
        category_service: CategoryService,
        on_data_changed: Callable[[str], None],
    ) -> None:
        super().__init__(master, padding=(0, 8, 0, 0))
        self.user = user
        self.budget_service = budget_service
        self.category_service = category_service
        self.on_data_changed = on_data_changed

        self.expense_categories: list[dict] = []
        self.current_budgets: list[dict] = []
        self.selected_budget_id: int | None = None

        self.month_var = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self.category_var = tk.StringVar()
        self.limit_var = tk.StringVar()
        self.alert_var = tk.StringVar(value="")

        self._build_ui()

    def _build_ui(self) -> None:
        # 1. Верхняя карточка выбора месяца и предупреждений
        top_outer, top = create_card(self, padding=12)
        top_outer.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(top, text="Месяц (ГГГГ-ММ)", style="CardMuted.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Entry(top, textvariable=self.month_var, width=10).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(top, text="Показать", style="Accent.TButton", command=self.refresh).pack(
            side=tk.LEFT, padx=(0, 16)
        )

        self.alert_label = ttk.Label(
            top,
            textvariable=self.alert_var,
            style="Card.TLabel",
            foreground=COLOR_RED,
            font=(FONT_FAMILY, 10, "bold"),
        )
        self.alert_label.pack(side=tk.LEFT)

        # 2. Таблица бюджетов в карточке
        tbl_outer, tbl_box = create_card(self, padding=10)
        tbl_outer.pack(fill=tk.X, pady=(0, 10))

        cols = ("category", "limit", "spent", "remaining", "percent", "status")
        self.tree = ttk.Treeview(
            tbl_box,
            columns=cols,
            show="headings",
            selectmode="browse",
            height=5,
        )
        self.tree.heading("category", text="Категория расходов")
        self.tree.heading("limit", text="Лимит (₽)")
        self.tree.heading("spent", text="Потрачено (₽)")
        self.tree.heading("remaining", text="Остаток (₽)")
        self.tree.heading("percent", text="Использовано")
        self.tree.heading("status", text="Статус")

        self.tree.column("category", width=180, anchor=tk.W)
        self.tree.column("limit", width=115, anchor=tk.E)
        self.tree.column("spent", width=115, anchor=tk.E)
        self.tree.column("remaining", width=115, anchor=tk.E)
        self.tree.column("percent", width=110, anchor=tk.CENTER)
        self.tree.column("status", width=210, anchor=tk.W)

        self.tree.tag_configure("normal", foreground=COLOR_GREEN)
        self.tree.tag_configure("warning", foreground=COLOR_AMBER)
        self.tree.tag_configure("exceeded", foreground=COLOR_RED)

        scrollbar = ttk.Scrollbar(tbl_box, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.X, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # 3. Карточка визуальных прогресс-баров (tk.Canvas) и цветных бейджей
        prog_outer, prog_box = create_card(self, padding=12)
        prog_outer.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        ttk.Label(
            prog_box,
            text="Визуальное исполнение бюджетов",
            style="SectionTitle.TLabel",
        ).pack(anchor=tk.W, pady=(0, 8))

        canvas_wrap = tk.Frame(prog_box, bg=BG_CARD)
        canvas_wrap.pack(fill=tk.BOTH, expand=True)

        self.cards_canvas = tk.Canvas(
            canvas_wrap,
            bg=BG_CARD,
            highlightthickness=0,
            bd=0,
        )
        cards_scroll = ttk.Scrollbar(
            canvas_wrap, orient=tk.VERTICAL, command=self.cards_canvas.yview
        )
        self.cards_canvas.configure(yscrollcommand=cards_scroll.set)
        self.cards_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        cards_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.cards_inner = tk.Frame(self.cards_canvas, bg=BG_CARD)
        self.cards_window_id = self.cards_canvas.create_window(
            (0, 0), window=self.cards_inner, anchor="nw"
        )
        self.cards_inner.bind(
            "<Configure>",
            lambda _e: self.cards_canvas.configure(
                scrollregion=self.cards_canvas.bbox("all")
            ),
        )
        self.cards_canvas.bind(
            "<Configure>",
            lambda e: self.cards_canvas.itemconfigure(
                self.cards_window_id, width=e.width
            ),
        )

        # 4. Нижняя карточка управления лимитом (только категории расходов)
        form_outer, form = create_card(self, padding=12)
        form_outer.pack(fill=tk.X)

        ttk.Label(form, text="Категория расходов", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10)
        )
        ttk.Label(form, text="Месячный лимит (₽)", style="CardMuted.TLabel").grid(
            row=0, column=1, sticky=tk.W, padx=(0, 10)
        )

        self.cat_cb = ttk.Combobox(
            form,
            textvariable=self.category_var,
            state="readonly",
            width=24,
        )
        self.cat_cb.grid(row=1, column=0, sticky=tk.EW, padx=(0, 10), pady=(3, 0))

        ttk.Entry(form, textvariable=self.limit_var, width=16).grid(
            row=1, column=1, sticky=tk.EW, padx=(0, 12), pady=(3, 0)
        )

        ttk.Button(
            form,
            text="Сохранить бюджет",
            style="Accent.TButton",
            command=self._save_budget,
        ).grid(row=1, column=2, padx=(0, 8), pady=(3, 0))

        ttk.Button(
            form,
            text="Удалить бюджет",
            style="Danger.TButton",
            command=self._delete_budget,
        ).grid(row=1, column=3, pady=(3, 0))

    def refresh(self) -> None:
        """Обновляет таблицу бюджетов и карточки с прогресс-барами."""
        self.expense_categories = self.category_service.list_categories(
            self.user["id"],
            category_type="expense",
        )
        names = [cat["name"] for cat in self.expense_categories]
        self.cat_cb["values"] = names
        if names and self.category_var.get() not in names:
            self.category_var.set(names[0])

        try:
            self.current_budgets = self.budget_service.get_monthly_budgets(
                self.user["id"],
                self.month_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка периода", str(exc), parent=self)
            return

        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        warnings_count = 0
        exceeded_count = 0
        for row in self.current_budgets:
            if row["status"] == "warning":
                warnings_count += 1
            elif row["status"] == "exceeded":
                exceeded_count += 1
            self.tree.insert(
                "",
                tk.END,
                iid=str(row["id"]),
                values=(
                    row["category_name"],
                    f"{row['limit_amount']:.2f}",
                    f"{row['spent_amount']:.2f}",
                    f"{row['remaining']:.2f}",
                    f"{row['usage_percent']:.1f}%",
                    row["status_label"],
                ),
                tags=(row["status"],),
            )

        alerts: list[str] = []
        if exceeded_count:
            alerts.append(f"Превышен лимит: {exceeded_count}")
        if warnings_count:
            alerts.append(f"Близко к лимиту (>=80%): {warnings_count}")
        self.alert_var.set("  •  ".join(alerts))

        self._render_progress_cards()

    def _render_progress_cards(self) -> None:
        """Рисует полоски прогресса (tk.Canvas) и цветные бейджи по каждому бюджету."""
        for child in self.cards_inner.winfo_children():
            child.destroy()

        if not self.current_budgets:
            tk.Label(
                self.cards_inner,
                text="Задайте лимит ниже, чтобы увидеть прогресс по категориям расходов.",
                bg=BG_CARD,
                fg=TEXT_SECONDARY,
                font=(FONT_FAMILY, 9),
            ).pack(anchor=tk.W, pady=8)
            return

        for row in self.current_budgets:
            badge_bg, badge_fg, badge_text = STATUS_BADGE_STYLES[row["status"]]
            item_box = tk.Frame(
                self.cards_inner,
                bg="#FAFAFC",
                highlightbackground=BORDER_COLOR,
                highlightthickness=1,
                padx=12,
                pady=8,
            )
            item_box.pack(fill=tk.X, pady=(0, 8))

            # Верхняя строка: название + сумма + цветной бейдж
            top_line = tk.Frame(item_box, bg="#FAFAFC")
            top_line.pack(fill=tk.X)

            tk.Label(
                top_line,
                text=row["category_name"],
                bg="#FAFAFC",
                fg=TEXT_PRIMARY,
                font=(FONT_FAMILY, 10, "bold"),
            ).pack(side=tk.LEFT)

            # Цветной бейдж статуса с процентом
            tk.Label(
                top_line,
                text=f" {badge_text} • {row['usage_percent']:.0f}% ",
                bg=badge_bg,
                fg=badge_fg,
                font=(FONT_FAMILY, 9, "bold"),
                padx=8,
                pady=2,
            ).pack(side=tk.RIGHT)

            # Полоска прогресса на tk.Canvas
            bar_canvas = tk.Canvas(
                item_box,
                height=10,
                bg="#E5E5EA",
                highlightthickness=0,
                bd=0,
            )
            bar_canvas.pack(fill=tk.X, pady=(7, 5))
            ratio = min(max(row["usage_percent"] / 100.0, 0.0), 1.0)
            bar_canvas.bind(
                "<Configure>",
                lambda e, c=bar_canvas, r=ratio, col=badge_fg: self._draw_progress_bar(
                    c, e.width, e.height, r, col
                ),
            )

            # Нижняя строка: потрачено / лимит и остаток
            bottom_line = tk.Frame(item_box, bg="#FAFAFC")
            bottom_line.pack(fill=tk.X)

            tk.Label(
                bottom_line,
                text=(
                    f"{row['spent_amount']:,.0f} ₽ / {row['limit_amount']:,.0f} ₽"
                    .replace(",", " ")
                ),
                bg="#FAFAFC",
                fg=TEXT_PRIMARY,
                font=(FONT_FAMILY, 9, "bold"),
            ).pack(side=tk.LEFT)

            if row["remaining"] >= 0:
                rem_text = f"Осталось: {row['remaining']:,.0f} ₽".replace(",", " ")
                rem_color = TEXT_SECONDARY
            else:
                rem_text = f"Перерасход: {abs(row['remaining']):,.0f} ₽".replace(",", " ")
                rem_color = COLOR_RED

            tk.Label(
                bottom_line,
                text=rem_text,
                bg="#FAFAFC",
                fg=rem_color,
                font=(FONT_FAMILY, 9),
            ).pack(side=tk.RIGHT)

    def _draw_progress_bar(
        self,
        canvas: tk.Canvas,
        width: int,
        height: int,
        ratio: float,
        fill_color: str,
    ) -> None:
        canvas.delete("all")
        if width <= 2:
            return
        canvas.create_rectangle(0, 0, width, height, fill="#E5E5EA", outline="")
        fill_w = int(width * ratio)
        if fill_w > 0:
            canvas.create_rectangle(0, 0, fill_w, height, fill=fill_color, outline="")

    def _on_select(self, _event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        self.selected_budget_id = int(sel[0])
        row = next((b for b in self.current_budgets if b["id"] == self.selected_budget_id), None)
        if row is None:
            return
        self.category_var.set(row["category_name"])
        self.limit_var.set(f"{row['limit_amount']:.2f}")

    def _save_budget(self) -> None:
        cat_name = self.category_var.get()
        cat = next((c for c in self.expense_categories if c["name"] == cat_name), None)
        if cat is None:
            messagebox.showerror("Ошибка", "Выберите категорию расходов.", parent=self)
            return

        try:
            self.budget_service.set_budget(
                user_id=self.user["id"],
                category_id=cat["id"],
                month=self.month_var.get(),
                raw_limit=self.limit_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка сохранения бюджета", str(exc), parent=self)
            return

        self.limit_var.set("")
        self.selected_budget_id = None
        self.on_data_changed(f"Бюджет по категории «{cat_name}» сохранен.")

    def _delete_budget(self) -> None:
        if self.selected_budget_id is None:
            messagebox.showwarning("Внимание", "Выберите бюджет в таблице.", parent=self)
            return
        if not messagebox.askyesno(
            "Подтверждение",
            "Удалить выбранный бюджет? Финансовые операции сохранятся.",
            parent=self,
        ):
            return
        try:
            self.budget_service.delete_budget(self.user["id"], self.selected_budget_id)
        except ValueError as exc:
            messagebox.showerror("Ошибка удаления", str(exc), parent=self)
            return

        self.selected_budget_id = None
        self.limit_var.set("")
        self.on_data_changed("Бюджет удален.")

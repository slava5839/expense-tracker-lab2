"""Вкладка «Операции» в минималистичном стиле Apple."""

from __future__ import annotations

from datetime import date
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from app.services.analytics import export_transactions_to_csv
from app.services.categories import CategoryService
from app.services.transactions import (
    TransactionService,
    calculate_summary,
    format_iso_to_display,
)
from app.ui.theme import COLOR_GREEN, COLOR_RED, create_card

TYPE_TO_LABEL = {"expense": "Расход", "income": "Доход"}
LABEL_TO_TYPE = {"Расход": "expense", "Доход": "income"}


class OperationsTab(ttk.Frame):
    """Вкладка работы с операциями, фильтрами и экспортом CSV."""

    def __init__(
        self,
        master: ttk.Notebook,
        user: dict,
        tx_service: TransactionService,
        category_service: CategoryService,
        on_data_changed: Callable[[str], None],
        on_summary_updated: Callable[[dict], None],
    ) -> None:
        super().__init__(master, padding=(0, 8, 0, 0))
        self.user = user
        self.tx_service = tx_service
        self.category_service = category_service
        self.on_data_changed = on_data_changed
        self.on_summary_updated = on_summary_updated

        self.selected_tx_id: int | None = None
        self.current_transactions: list[dict] = []
        self.form_categories: list[dict] = []
        self.filter_categories: list[dict] = []

        self.filter_type_var = tk.StringVar(value="Все")
        self.filter_cat_var = tk.StringVar(value="Все")
        self.filter_from_var = tk.StringVar()
        self.filter_to_var = tk.StringVar()
        self.filter_search_var = tk.StringVar()

        self.form_type_var = tk.StringVar(value="Расход")
        self.form_cat_var = tk.StringVar()
        self.form_amount_var = tk.StringVar()
        self.form_date_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        self.form_comment_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        # 1. Карточка фильтров сверху
        filt_outer, filt = create_card(self, padding=12)
        filt_outer.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(filt, text="Тип", style="CardMuted.TLabel").grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        ttk.Label(filt, text="Категория", style="CardMuted.TLabel").grid(row=0, column=1, sticky=tk.W, padx=(0, 8))
        ttk.Label(filt, text="С (ДД.ММ.ГГГГ)", style="CardMuted.TLabel").grid(row=0, column=2, sticky=tk.W, padx=(0, 8))
        ttk.Label(filt, text="По (ДД.ММ.ГГГГ)", style="CardMuted.TLabel").grid(row=0, column=3, sticky=tk.W, padx=(0, 8))
        ttk.Label(filt, text="Поиск по комментарию", style="CardMuted.TLabel").grid(row=0, column=4, sticky=tk.W, padx=(0, 8))

        type_cb = ttk.Combobox(
            filt,
            textvariable=self.filter_type_var,
            values=("Все", "Расход", "Доход"),
            state="readonly",
            width=10,
        )
        type_cb.grid(row=1, column=0, sticky=tk.EW, padx=(0, 8), pady=(3, 0))
        type_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_table())

        self.filter_cat_cb = ttk.Combobox(
            filt,
            textvariable=self.filter_cat_var,
            state="readonly",
            width=18,
        )
        self.filter_cat_cb.grid(row=1, column=1, sticky=tk.EW, padx=(0, 8), pady=(3, 0))
        self.filter_cat_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_table())

        ttk.Entry(filt, textvariable=self.filter_from_var, width=12).grid(
            row=1, column=2, sticky=tk.EW, padx=(0, 8), pady=(3, 0)
        )
        ttk.Entry(filt, textvariable=self.filter_to_var, width=12).grid(
            row=1, column=3, sticky=tk.EW, padx=(0, 8), pady=(3, 0)
        )
        ttk.Entry(filt, textvariable=self.filter_search_var, width=20).grid(
            row=1, column=4, sticky=tk.EW, padx=(0, 8), pady=(3, 0)
        )

        ttk.Button(filt, text="Найти", style="Accent.TButton", command=self.refresh_table).grid(
            row=1, column=5, padx=(0, 6), pady=(3, 0)
        )
        ttk.Button(filt, text="Сбросить", command=self._reset_filters).grid(
            row=1, column=6, pady=(3, 0)
        )
        filt.columnconfigure(4, weight=1)

        # 2. Карточка таблицы операций в центре
        tbl_outer, tbl_box = create_card(self, padding=10)
        tbl_outer.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        columns = ("date", "type", "category", "amount", "comment")
        self.tree = ttk.Treeview(
            tbl_box,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("date", text="Дата")
        self.tree.heading("type", text="Тип")
        self.tree.heading("category", text="Категория")
        self.tree.heading("amount", text="Сумма (₽)")
        self.tree.heading("comment", text="Комментарий")

        self.tree.column("date", width=110, anchor=tk.CENTER)
        self.tree.column("type", width=95, anchor=tk.CENTER)
        self.tree.column("category", width=165, anchor=tk.W)
        self.tree.column("amount", width=130, anchor=tk.E)
        self.tree.column("comment", width=330, anchor=tk.W)

        self.tree.tag_configure("income", foreground=COLOR_GREEN)
        self.tree.tag_configure("expense", foreground=COLOR_RED)

        scrollbar = ttk.Scrollbar(tbl_box, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_row_select)

        # 3. Карточка формы добавления/редактирования снизу
        form_outer, form = create_card(self, padding=12)
        form_outer.pack(fill=tk.X)

        ttk.Label(form, text="Тип", style="CardMuted.TLabel").grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        ttk.Label(form, text="Категория", style="CardMuted.TLabel").grid(row=0, column=1, sticky=tk.W, padx=(0, 8))
        ttk.Label(form, text="Сумма (₽)", style="CardMuted.TLabel").grid(row=0, column=2, sticky=tk.W, padx=(0, 8))
        ttk.Label(form, text="Дата (ДД.ММ.ГГГГ)", style="CardMuted.TLabel").grid(row=0, column=3, sticky=tk.W, padx=(0, 8))
        ttk.Label(form, text="Комментарий", style="CardMuted.TLabel").grid(row=0, column=4, sticky=tk.W)

        form_type_cb = ttk.Combobox(
            form,
            textvariable=self.form_type_var,
            values=("Расход", "Доход"),
            state="readonly",
            width=10,
        )
        form_type_cb.grid(row=1, column=0, sticky=tk.EW, padx=(0, 8), pady=(3, 0))
        form_type_cb.bind("<<ComboboxSelected>>", lambda _e: self._reload_form_categories())

        self.form_cat_cb = ttk.Combobox(
            form,
            textvariable=self.form_cat_var,
            state="readonly",
            width=18,
        )
        self.form_cat_cb.grid(row=1, column=1, sticky=tk.EW, padx=(0, 8), pady=(3, 0))

        ttk.Entry(form, textvariable=self.form_amount_var, width=13).grid(
            row=1, column=2, sticky=tk.EW, padx=(0, 8), pady=(3, 0)
        )
        ttk.Entry(form, textvariable=self.form_date_var, width=13).grid(
            row=1, column=3, sticky=tk.EW, padx=(0, 8), pady=(3, 0)
        )
        ttk.Entry(form, textvariable=self.form_comment_var).grid(
            row=1, column=4, sticky=tk.EW, pady=(3, 0)
        )
        form.columnconfigure(4, weight=1)

        btn_bar = ttk.Frame(form, style="Card.TFrame")
        btn_bar.grid(row=2, column=0, columnspan=5, sticky=tk.EW, pady=(12, 0))

        ttk.Button(
            btn_bar,
            text="Сохранить операцию",
            style="Accent.TButton",
            command=self._save_transaction,
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(
            btn_bar,
            text="Удалить",
            style="Danger.TButton",
            command=self._delete_transaction,
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(btn_bar, text="Очистить", command=self._clear_form).pack(
            side=tk.LEFT
        )
        ttk.Button(btn_bar, text="Экспорт в CSV", command=self.export_csv).pack(
            side=tk.RIGHT
        )

    def refresh(self) -> None:
        """Обновляет списки категорий и таблицу операций."""
        self._reload_filter_categories()
        self._reload_form_categories()
        self.refresh_table()

    def _reload_filter_categories(self) -> None:
        self.filter_categories = self.category_service.list_categories(self.user["id"])
        names = ["Все"] + [
            f"{cat['name']} ({TYPE_TO_LABEL[cat['type']]})"
            for cat in self.filter_categories
        ]
        self.filter_cat_cb["values"] = names
        if self.filter_cat_var.get() not in names:
            self.filter_cat_var.set("Все")

    def _reload_form_categories(self, preserve_category_id: int | None = None) -> None:
        selected_type = LABEL_TO_TYPE[self.form_type_var.get()]
        self.form_categories = self.category_service.list_categories(
            self.user["id"],
            category_type=selected_type,
        )
        names = [cat["name"] for cat in self.form_categories]
        self.form_cat_cb["values"] = names
        if preserve_category_id is not None:
            for cat in self.form_categories:
                if cat["id"] == preserve_category_id:
                    self.form_cat_var.set(cat["name"])
                    return
        if names and self.form_cat_var.get() not in names:
            self.form_cat_var.set(names[0])
        elif not names:
            self.form_cat_var.set("")

    def _selected_filter_category_id(self) -> int | None:
        label = self.filter_cat_var.get()
        if label == "Все":
            return None
        for cat in self.filter_categories:
            if f"{cat['name']} ({TYPE_TO_LABEL[cat['type']]})" == label:
                return cat["id"]
        return None

    def _selected_form_category_id(self) -> int | None:
        name = self.form_cat_var.get()
        for cat in self.form_categories:
            if cat["name"] == name:
                return cat["id"]
        return None

    def refresh_table(self) -> None:
        """Загружает отфильтрованные операции и обновляет строку состояния."""
        tx_type = LABEL_TO_TYPE.get(self.filter_type_var.get())
        try:
            self.current_transactions = self.tx_service.list_transactions(
                user_id=self.user["id"],
                tx_type=tx_type,
                category_id=self._selected_filter_category_id(),
                date_from=self.filter_from_var.get(),
                date_to=self.filter_to_var.get(),
                search_text=self.filter_search_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка фильтрации", str(exc), parent=self)
            return

        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        for item in self.current_transactions:
            sign = "+" if item["type"] == "income" else "-"
            self.tree.insert(
                "",
                tk.END,
                iid=str(item["id"]),
                values=(
                    format_iso_to_display(item["date"]),
                    TYPE_TO_LABEL[item["type"]],
                    item["category_name"],
                    f"{sign}{item['amount']:.2f}",
                    item["comment"],
                ),
                tags=(item["type"],),
            )

        summary = calculate_summary(self.current_transactions)
        self.on_summary_updated(summary)

    def _reset_filters(self) -> None:
        self.filter_type_var.set("Все")
        self.filter_cat_var.set("Все")
        self.filter_from_var.set("")
        self.filter_to_var.set("")
        self.filter_search_var.set("")
        self.refresh_table()

    def _on_row_select(self, _event) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        tx_id = int(selection[0])
        tx = next((item for item in self.current_transactions if item["id"] == tx_id), None)
        if tx is None:
            return
        self.selected_tx_id = tx_id
        self.form_type_var.set(TYPE_TO_LABEL[tx["type"]])
        self._reload_form_categories(preserve_category_id=tx["category_id"])
        self.form_amount_var.set(f"{tx['amount']:.2f}")
        self.form_date_var.set(format_iso_to_display(tx["date"]))
        self.form_comment_var.set(tx["comment"])

    def _clear_form(self) -> None:
        self.selected_tx_id = None
        self.tree.selection_remove(self.tree.selection())
        self.form_amount_var.set("")
        self.form_date_var.set(date.today().strftime("%d.%m.%Y"))
        self.form_comment_var.set("")

    def _save_transaction(self) -> None:
        category_id = self._selected_form_category_id()
        if category_id is None:
            messagebox.showerror("Ошибка", "Выберите категорию.", parent=self)
            return
        expected_type = LABEL_TO_TYPE[self.form_type_var.get()]

        try:
            if self.selected_tx_id is None:
                self.tx_service.create_transaction(
                    user_id=self.user["id"],
                    category_id=category_id,
                    raw_amount=self.form_amount_var.get(),
                    raw_date=self.form_date_var.get(),
                    comment=self.form_comment_var.get(),
                    expected_type=expected_type,
                )
                msg = "Операция добавлена."
            else:
                self.tx_service.update_transaction(
                    user_id=self.user["id"],
                    transaction_id=self.selected_tx_id,
                    category_id=category_id,
                    raw_amount=self.form_amount_var.get(),
                    raw_date=self.form_date_var.get(),
                    comment=self.form_comment_var.get(),
                    expected_type=expected_type,
                )
                msg = "Операция обновлена."
        except ValueError as exc:
            messagebox.showerror("Ошибка сохранения", str(exc), parent=self)
            return

        self._clear_form()
        self.on_data_changed(msg)

    def _delete_transaction(self) -> None:
        if self.selected_tx_id is None:
            messagebox.showwarning("Внимание", "Выберите операцию для удаления.", parent=self)
            return
        if not messagebox.askyesno(
            "Подтверждение удаления",
            "Вы уверены, что хотите удалить выбранную операцию?",
            parent=self,
        ):
            return
        try:
            self.tx_service.delete_transaction(self.user["id"], self.selected_tx_id)
        except ValueError as exc:
            messagebox.showerror("Ошибка удаления", str(exc), parent=self)
            return

        self._clear_form()
        self.on_data_changed("Операция удалена.")

    def export_csv(self) -> None:
        """Выгружает текущую выборку операций в CSV."""
        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Экспорт операций в CSV",
            defaultextension=".csv",
            filetypes=[("CSV файлы", "*.csv")],
            initialfile="operations_report.csv",
        )
        if not filepath:
            return
        count = export_transactions_to_csv(filepath, self.current_transactions)
        messagebox.showinfo("Экспорт завершен", f"Выгружено операций: {count}.", parent=self)
        self.on_data_changed(f"Экспортировано операций в CSV: {count}.")

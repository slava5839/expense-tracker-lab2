"""Вкладка «Категории» в минималистичном стиле Apple."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from app.services.categories import CategoryService
from app.ui.theme import create_card

TYPE_TO_LABEL = {"expense": "Расход", "income": "Доход"}
LABEL_TO_TYPE = {"Расход": "expense", "Доход": "income"}


class CategoriesTab(ttk.Frame):
    """Вкладка просмотра стандартных и управления личными категориями."""

    def __init__(
        self,
        master: ttk.Notebook,
        user: dict,
        category_service: CategoryService,
        on_data_changed: Callable[[str], None],
    ) -> None:
        super().__init__(master, padding=(0, 8, 0, 0))
        self.user = user
        self.category_service = category_service
        self.on_data_changed = on_data_changed

        self.categories: list[dict] = []
        self.name_var = tk.StringVar()
        self.type_var = tk.StringVar(value="Расход")

        self._build_ui()

    def _build_ui(self) -> None:
        tbl_outer, tbl_box = create_card(self, padding=10)
        tbl_outer.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        cols = ("name", "type", "scope")
        self.tree = ttk.Treeview(
            tbl_box,
            columns=cols,
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("name", text="Название категории")
        self.tree.heading("type", text="Тип")
        self.tree.heading("scope", text="Вид")

        self.tree.column("name", width=260, anchor=tk.W)
        self.tree.column("type", width=130, anchor=tk.CENTER)
        self.tree.column("scope", width=200, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(tbl_box, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        form_outer, form = create_card(self, padding=12)
        form_outer.pack(fill=tk.X)

        ttk.Label(form, text="Название новой категории", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10)
        )
        ttk.Label(form, text="Тип", style="CardMuted.TLabel").grid(
            row=0, column=1, sticky=tk.W, padx=(0, 10)
        )

        ttk.Entry(form, textvariable=self.name_var, width=28).grid(
            row=1, column=0, sticky=tk.EW, padx=(0, 10), pady=(3, 0)
        )
        ttk.Combobox(
            form,
            textvariable=self.type_var,
            values=("Расход", "Доход"),
            state="readonly",
            width=14,
        ).grid(row=1, column=1, sticky=tk.EW, padx=(0, 12), pady=(3, 0))

        ttk.Button(
            form,
            text="Добавить категорию",
            style="Accent.TButton",
            command=self._add_category,
        ).grid(row=1, column=2, padx=(0, 8), pady=(3, 0))
        ttk.Button(
            form,
            text="Удалить выбранную",
            style="Danger.TButton",
            command=self._delete_category,
        ).grid(row=1, column=3, pady=(3, 0))

    def refresh(self) -> None:
        """Перезагружает список стандартных и личных категорий."""
        self.categories = self.category_service.list_categories(self.user["id"])
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        for cat in self.categories:
            scope = "Стандартная (общая)" if cat["is_default"] else "Пользовательская"
            self.tree.insert(
                "",
                tk.END,
                iid=str(cat["id"]),
                values=(cat["name"], TYPE_TO_LABEL[cat["type"]], scope),
            )

    def _add_category(self) -> None:
        try:
            created = self.category_service.create_category(
                user_id=self.user["id"],
                name=self.name_var.get(),
                category_type=LABEL_TO_TYPE[self.type_var.get()],
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка создания", str(exc), parent=self)
            return

        self.name_var.set("")
        self.on_data_changed(f"Добавлена категория «{created['name']}».")

    def _delete_category(self) -> None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите категорию для удаления.", parent=self)
            return
        cat_id = int(selection[0])
        if not messagebox.askyesno(
            "Подтверждение удаления",
            "Удалить выбранную пользовательскую категорию?",
            parent=self,
        ):
            return
        try:
            self.category_service.delete_category(self.user["id"], cat_id)
        except ValueError as exc:
            messagebox.showerror("Удаление невозможно", str(exc), parent=self)
            return

        self.on_data_changed("Категория удалена.")

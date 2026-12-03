"""Окно входа и регистрации пользователей в минималистичном стиле Apple."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from app.auth import AuthService
from app.ui.theme import BG_APP, FONT_FAMILY, create_card


class AuthWindow(tk.Toplevel):
    """Модальное окно авторизации и регистрации."""

    def __init__(
        self,
        master: tk.Tk,
        auth_service: AuthService,
        on_success: Callable[[dict], None],
    ) -> None:
        super().__init__(master)
        self.auth_service = auth_service
        self.on_success = on_success

        self.title("Трекер личных расходов — Вход")
        self.geometry("430x360")
        self.resizable(False, False)
        self.configure(bg=BG_APP)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.login_var = tk.StringVar()
        self.password_var = tk.StringVar()

        self._build_ui()
        self._center_window()
        self.grab_set()
        self.focus_force()

    def _center_window(self) -> None:
        self.update_idletasks()
        w, h = 430, 360
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _build_ui(self) -> None:
        wrapper = ttk.Frame(self, padding=24)
        wrapper.pack(fill=tk.BOTH, expand=True)

        card_outer, card = create_card(wrapper, padding=24)
        card_outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            card,
            text="Трекер расходов",
            style="AppTitle.TLabel",
            font=(FONT_FAMILY, 17, "bold"),
        ).pack(anchor=tk.W)

        ttk.Label(
            card,
            text="Войдите в аккаунт или создайте новый профиль",
            style="CardMuted.TLabel",
        ).pack(anchor=tk.W, pady=(2, 18))

        ttk.Label(card, text="Логин", style="CardMuted.TLabel").pack(anchor=tk.W)
        login_entry = ttk.Entry(card, textvariable=self.login_var)
        login_entry.pack(fill=tk.X, pady=(4, 12))
        login_entry.focus_set()

        ttk.Label(card, text="Пароль", style="CardMuted.TLabel").pack(anchor=tk.W)
        password_entry = ttk.Entry(card, textvariable=self.password_var, show="•")
        password_entry.pack(fill=tk.X, pady=(4, 20))
        password_entry.bind("<Return>", lambda _event: self._handle_login())

        ttk.Button(
            card,
            text="Войти",
            style="Accent.TButton",
            command=self._handle_login,
        ).pack(fill=tk.X, pady=(0, 8))

        ttk.Button(
            card,
            text="Создать аккаунт",
            command=self._handle_register,
        ).pack(fill=tk.X)

    def _handle_login(self) -> None:
        try:
            user = self.auth_service.authenticate(
                self.login_var.get(),
                self.password_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка входа", str(exc), parent=self)
            return

        self.destroy()
        self.on_success(user)

    def _handle_register(self) -> None:
        try:
            user = self.auth_service.register(
                self.login_var.get(),
                self.password_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка регистрации", str(exc), parent=self)
            return

        messagebox.showinfo(
            "Регистрация завершена",
            f"Пользователь «{user['login']}» успешно зарегистрирован.",
            parent=self,
        )
        self.destroy()
        self.on_success(user)

    def _on_close(self) -> None:
        self.master.destroy()

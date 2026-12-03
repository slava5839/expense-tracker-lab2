"""Точка входа desktop-приложения «Трекер личных расходов»."""

from __future__ import annotations

import tkinter as tk

from app.auth import AuthService
from app.db import DEFAULT_DB_PATH, Database
from app.ui.auth_window import AuthWindow
from app.ui.main_window import MainWindow
from app.ui.theme import apply_apple_theme


class ExpenseTrackerApp:
    """Управляет жизненным циклом окон входа и главного интерфейса."""

    def __init__(self, db_path=DEFAULT_DB_PATH) -> None:
        self.db = Database(db_path)
        self.db.initialize()
        self.auth_service = AuthService(self.db)

        self.root = tk.Tk()
        apply_apple_theme(self.root)
        self.root.withdraw()
        self._open_auth()

    def _open_auth(self) -> None:
        self.root.withdraw()
        AuthWindow(self.root, self.auth_service, on_success=self._open_main)

    def _open_main(self, user: dict) -> None:
        self.root.deiconify()
        MainWindow(self.root, self.db, user, on_logout=self._open_auth)

    def run(self) -> None:
        """Запускает главный цикл Tkinter."""
        self.root.mainloop()


def main() -> None:
    """Запуск приложения."""
    app = ExpenseTrackerApp()
    app.run()


if __name__ == "__main__":
    main()

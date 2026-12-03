"""Минималистичная светлая тема в стиле Apple (macOS Light) для Tkinter/ttk."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

# Палитра Apple Light Mode
BG_APP = "#F5F5F7"
BG_CARD = "#FFFFFF"
BG_SUBTLE = "#EFEFF4"
BORDER_COLOR = "#E5E5EA"
BORDER_FOCUS = "#0071E3"

TEXT_PRIMARY = "#1D1D1F"
TEXT_SECONDARY = "#6E6E73"

ACCENT_BLUE = "#0071E3"
ACCENT_BLUE_HOVER = "#0077ED"
ACCENT_BLUE_ACTIVE = "#005BB5"
SELECTION_BG = "#E8F2FF"

COLOR_GREEN = "#1F8A3E"
COLOR_AMBER = "#B86200"
COLOR_RED = "#D93025"

# Палитра Apple для графиков Matplotlib
APPLE_CHART_COLORS = [
    "#0071E3",
    "#34C759",
    "#FF9500",
    "#AF52DE",
    "#FF3B30",
    "#5AC8FA",
    "#FF2D55",
    "#5856D6",
]


def get_font_family() -> str:
    """Подбирает системный шрифт в стиле Apple под текущую ОС."""
    if sys.platform == "darwin":
        return "SF Pro Display"
    if sys.platform.startswith("win"):
        return "Segoe UI"
    return "DejaVu Sans"


FONT_FAMILY = get_font_family()


def apply_apple_theme(root: tk.Misc) -> ttk.Style:
    """Применяет минималистичную светлую тему Apple ко всем виджетам ttk."""
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    root.configure(bg=BG_APP)
    root.option_add("*Font", (FONT_FAMILY, 10))
    root.option_add("*Background", BG_APP)
    root.option_add("*Foreground", TEXT_PRIMARY)

    # Базовые контейнеры и метки
    style.configure("TFrame", background=BG_APP)
    style.configure("Card.TFrame", background=BG_CARD)
    style.configure("Header.TFrame", background=BG_CARD)
    style.configure("Status.TFrame", background=BG_APP)

    style.configure(
        "TLabel",
        background=BG_APP,
        foreground=TEXT_PRIMARY,
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "Card.TLabel",
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "Muted.TLabel",
        background=BG_APP,
        foreground=TEXT_SECONDARY,
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "CardMuted.TLabel",
        background=BG_CARD,
        foreground=TEXT_SECONDARY,
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "SectionTitle.TLabel",
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        font=(FONT_FAMILY, 11, "bold"),
    )
    style.configure(
        "AppTitle.TLabel",
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        font=(FONT_FAMILY, 14, "bold"),
    )
    style.configure(
        "KpiValue.TLabel",
        background=BG_CARD,
        foreground=TEXT_PRIMARY,
        font=(FONT_FAMILY, 14, "bold"),
    )

    # Кнопки: основная синяя (Accent), вторичная светлая (Secondary), удаление (Danger)
    style.configure(
        "TButton",
        background=BG_SUBTLE,
        foreground=TEXT_PRIMARY,
        borderwidth=0,
        focusthickness=0,
        padding=(14, 7),
        font=(FONT_FAMILY, 10),
    )
    style.map(
        "TButton",
        background=[("active", "#E2E2E8"), ("pressed", "#D6D6DE")],
        foreground=[("disabled", TEXT_SECONDARY)],
    )

    style.configure(
        "Accent.TButton",
        background=ACCENT_BLUE,
        foreground="#FFFFFF",
        borderwidth=0,
        focusthickness=0,
        padding=(16, 8),
        font=(FONT_FAMILY, 10, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[("active", ACCENT_BLUE_HOVER), ("pressed", ACCENT_BLUE_ACTIVE)],
        foreground=[("active", "#FFFFFF"), ("pressed", "#FFFFFF")],
    )

    style.configure(
        "Danger.TButton",
        background="#FDECEC",
        foreground=COLOR_RED,
        borderwidth=0,
        focusthickness=0,
        padding=(14, 7),
        font=(FONT_FAMILY, 10),
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#FAD7D7"), ("pressed", "#F5C2C2")],
    )

    style.configure(
        "Ghost.TButton",
        background=BG_CARD,
        foreground=ACCENT_BLUE,
        borderwidth=0,
        focusthickness=0,
        padding=(10, 5),
        font=(FONT_FAMILY, 10),
    )
    style.map(
        "Ghost.TButton",
        background=[("active", BG_SUBTLE)],
    )

    # Поля ввода и выпадающие списки
    style.configure(
        "TEntry",
        fieldbackground="#FFFFFF",
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_COLOR,
        lightcolor=BORDER_COLOR,
        darkcolor=BORDER_COLOR,
        insertcolor=ACCENT_BLUE,
        padding=(8, 6),
        relief="flat",
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", BORDER_FOCUS)],
        lightcolor=[("focus", BORDER_FOCUS)],
        darkcolor=[("focus", BORDER_FOCUS)],
    )

    style.configure(
        "TCombobox",
        fieldbackground="#FFFFFF",
        background="#FFFFFF",
        foreground=TEXT_PRIMARY,
        bordercolor=BORDER_COLOR,
        lightcolor=BORDER_COLOR,
        darkcolor=BORDER_COLOR,
        arrowcolor=TEXT_SECONDARY,
        padding=(8, 5),
        relief="flat",
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", "#FFFFFF")],
        bordercolor=[("focus", BORDER_FOCUS)],
        selectbackground=[("readonly", "#FFFFFF")],
        selectforeground=[("readonly", TEXT_PRIMARY)],
    )

    # Вкладки Notebook в стиле минималистичного сегментированного меню
    style.configure(
        "TNotebook",
        background=BG_APP,
        borderwidth=0,
        tabmargins=(0, 0, 0, 8),
    )
    style.configure(
        "TNotebook.Tab",
        background=BG_SUBTLE,
        foreground=TEXT_SECONDARY,
        borderwidth=0,
        padding=(18, 8),
        font=(FONT_FAMILY, 10),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", BG_CARD), ("active", "#EAEAF0")],
        foreground=[("selected", ACCENT_BLUE), ("active", TEXT_PRIMARY)],
        font=[("selected", (FONT_FAMILY, 10, "bold"))],
    )

    # Таблицы Treeview с воздухом и мягким выделением
    style.configure(
        "Treeview",
        background=BG_CARD,
        fieldbackground=BG_CARD,
        foreground=TEXT_PRIMARY,
        borderwidth=0,
        relief="flat",
        rowheight=30,
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "Treeview.Heading",
        background=BG_APP,
        foreground=TEXT_SECONDARY,
        borderwidth=0,
        relief="flat",
        padding=(10, 8),
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map(
        "Treeview",
        background=[("selected", SELECTION_BG)],
        foreground=[("selected", TEXT_PRIMARY)],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", BG_SUBTLE)],
    )

    # Полоса прокрутки
    style.configure(
        "Vertical.TScrollbar",
        background=BORDER_COLOR,
        troughcolor=BG_CARD,
        borderwidth=0,
        arrowsize=0,
    )

    return style


def create_card(
    parent: tk.Misc,
    padding: int = 14,
) -> tuple[tk.Frame, ttk.Frame]:
    """Создает белую карточку с тонкой рамкой в стиле Apple.

    Возвращает кортеж (outer_border_frame, inner_content_frame).
    """
    outer = tk.Frame(
        parent,
        bg=BG_CARD,
        highlightbackground=BORDER_COLOR,
        highlightthickness=1,
        bd=0,
    )
    inner = ttk.Frame(outer, style="Card.TFrame", padding=padding)
    inner.pack(fill=tk.BOTH, expand=True)
    return outer, inner

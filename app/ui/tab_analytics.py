"""Вкладка «Аналитика» в минималистичном стиле Apple с кольцом и округлыми столбцами."""

from __future__ import annotations

from datetime import date
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

from app.services.analytics import AnalyticsService, export_analytics_to_csv
from app.ui.theme import (
    ACCENT_BLUE,
    APPLE_CHART_COLORS,
    BG_CARD,
    COLOR_GREEN,
    COLOR_RED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    create_card,
)


class AnalyticsTab(ttk.Frame):
    """Вкладка аналитики: выбор одного месяца, сравнение с предыдущим и графики."""

    def __init__(
        self,
        master: ttk.Notebook,
        user: dict,
        analytics_service: AnalyticsService,
        on_status_message: Callable[[str], None],
    ) -> None:
        super().__init__(master, padding=(0, 8, 0, 0))
        self.user = user
        self.analytics_service = analytics_service
        self.on_status_message = on_status_message

        self.month_var = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self.type_var = tk.StringVar(value="Расходы")
        self.period_hint_var = tk.StringVar(value="")

        self.kpi_income_var = tk.StringVar(value="+0.00 ₽")
        self.kpi_expense_var = tk.StringVar(value="-0.00 ₽")
        self.kpi_balance_var = tk.StringVar(value="0.00 ₽")

        self.last_report: dict | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        # 1. Панель управления
        ctrl_outer, ctrl = create_card(self, padding=12)
        ctrl_outer.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(ctrl, text="Месяц (ГГГГ-ММ)", style="CardMuted.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Entry(ctrl, textvariable=self.month_var, width=10).pack(
            side=tk.LEFT, padx=(0, 12)
        )

        ttk.Label(ctrl, text="Показатель", style="CardMuted.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )
        type_cb = ttk.Combobox(
            ctrl,
            textvariable=self.type_var,
            values=("Расходы", "Доходы"),
            state="readonly",
            width=11,
        )
        type_cb.pack(side=tk.LEFT, padx=(0, 10))
        type_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        ttk.Button(ctrl, text="Обновить", style="Accent.TButton", command=self.refresh).pack(
            side=tk.LEFT, padx=(0, 12)
        )
        ttk.Label(ctrl, textvariable=self.period_hint_var, style="CardMuted.TLabel").pack(
            side=tk.LEFT
        )
        ttk.Button(ctrl, text="Экспорт в CSV", command=self._export_csv).pack(
            side=tk.RIGHT
        )

        # 2. Три минималистичные KPI-карточки в ряд
        kpi_row = ttk.Frame(self)
        kpi_row.pack(fill=tk.X, pady=(0, 10))
        kpi_row.columnconfigure(0, weight=1)
        kpi_row.columnconfigure(1, weight=1)
        kpi_row.columnconfigure(2, weight=1)

        self._make_kpi_card(kpi_row, 0, "Доходы за месяц", self.kpi_income_var, COLOR_GREEN)
        self._make_kpi_card(kpi_row, 1, "Расходы за месяц", self.kpi_expense_var, COLOR_RED)
        self._make_kpi_card(kpi_row, 2, "Итоговый баланс", self.kpi_balance_var, ACCENT_BLUE)

        # 3. Таблица сравнения
        tbl_outer, tbl_box = create_card(self, padding=10)
        tbl_outer.pack(fill=tk.X, pady=(0, 10))

        cols = ("cat", "cur", "prev", "diff", "change", "share", "limit", "usage")
        self.tree = ttk.Treeview(tbl_box, columns=cols, show="headings", height=5)
        self.tree.heading("cat", text="Категория")
        self.tree.heading("cur", text="Текущий (₽)")
        self.tree.heading("prev", text="Прошлый (₽)")
        self.tree.heading("diff", text="Разница (₽)")
        self.tree.heading("change", text="Изменение")
        self.tree.heading("share", text="Доля")
        self.tree.heading("limit", text="Лимит (₽)")
        self.tree.heading("usage", text="Бюджет")

        self.tree.column("cat", width=135, anchor=tk.W)
        self.tree.column("cur", width=100, anchor=tk.E)
        self.tree.column("prev", width=100, anchor=tk.E)
        self.tree.column("diff", width=95, anchor=tk.E)
        self.tree.column("change", width=155, anchor=tk.CENTER)
        self.tree.column("share", width=70, anchor=tk.CENTER)
        self.tree.column("limit", width=90, anchor=tk.E)
        self.tree.column("usage", width=80, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(tbl_box, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.X, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 4. Графики в белой карточке
        chart_outer, chart_box = create_card(self, padding=8)
        chart_outer.pack(fill=tk.BOTH, expand=True)

        self.figure = Figure(figsize=(8.8, 3.1), dpi=100, facecolor=BG_CARD)
        self.ax_pie = self.figure.add_subplot(1, 2, 1)
        self.ax_dyn = self.figure.add_subplot(1, 2, 2)

        self.canvas = FigureCanvasTkAgg(self.figure, master=chart_box)
        self.canvas.get_tk_widget().configure(bg=BG_CARD, highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _make_kpi_card(
        self,
        parent: ttk.Frame,
        col: int,
        title: str,
        value_var: tk.StringVar,
        color: str,
    ) -> None:
        pad_x = (0, 8) if col < 2 else (0, 0)
        outer, inner = create_card(parent, padding=12)
        outer.grid(row=0, column=col, sticky=tk.EW, padx=pad_x)
        ttk.Label(inner, text=title, style="CardMuted.TLabel").pack(anchor=tk.W)
        ttk.Label(
            inner,
            textvariable=value_var,
            style="KpiValue.TLabel",
            foreground=color,
        ).pack(anchor=tk.W, pady=(2, 0))

    def refresh(self) -> None:
        """Обновляет KPI-карточки, таблицу сравнения и графики."""
        tx_type = "expense" if self.type_var.get() == "Расходы" else "income"
        try:
            report = self.analytics_service.get_period_comparison(
                self.user["id"],
                self.month_var.get(),
                tx_type=tx_type,
            )
            dynamics = self.analytics_service.get_six_month_dynamics(
                self.user["id"],
                self.month_var.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Ошибка периода", str(exc), parent=self)
            return

        self.last_report = report
        self.period_hint_var.set(
            f"Сравнение: {report['month']} к {report['previous_month']}"
        )
        s = report["summary"]
        self.kpi_income_var.set(f"+{s['income']:.2f} ₽")
        self.kpi_expense_var.set(f"-{s['expense']:.2f} ₽")
        self.kpi_balance_var.set(f"{s['balance']:+.2f} ₽")

        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        for row in report["rows"]:
            self.tree.insert(
                "",
                tk.END,
                values=(
                    row["category"],
                    f"{row['current_amount']:.2f}",
                    f"{row['previous_amount']:.2f}",
                    f"{row['diff_amount']:+.2f}",
                    row["change_display"],
                    f"{row['share_percent']:.1f}%",
                    f"{row['budget_limit']:.2f}" if row["budget_limit"] is not None else "—",
                    (
                        f"{row['budget_usage_percent']:.1f}%"
                        if row["budget_usage_percent"] is not None
                        else "—"
                    ),
                ),
            )

        self._draw_charts(report, dynamics)

    def _draw_rounded_bar(
        self,
        ax,
        x_center: float,
        height: float,
        width: float,
        color: str,
        max_y: float,
        alpha: float = 1.0,
    ) -> None:
        """Рисует столбец со скругленными верхушками на осях Matplotlib."""
        if height <= 0:
            return
        left = x_center - width / 2.0
        rounding = min(width * 0.42, height * 0.35, max_y * 0.045)
        patch = FancyBboxPatch(
            (left, 0.0),
            width,
            height,
            boxstyle=f"round,pad=0,rounding_size={rounding}",
            facecolor=color,
            edgecolor="none",
            alpha=alpha,
            mutation_aspect=max_y / 4.0 if max_y > 0 else 1.0,
        )
        ax.add_patch(patch)

    def _draw_charts(self, report: dict, dynamics: list[dict]) -> None:
        self.ax_pie.clear()
        self.ax_dyn.clear()
        self.ax_pie.set_facecolor(BG_CARD)
        self.ax_dyn.set_facecolor(BG_CARD)

        # 1. Кольцевая диаграмма с общей суммой в центре
        is_expense = report["type"] == "expense"
        title_type = "расходов" if is_expense else "доходов"
        center_caption = "РАСХОДЫ" if is_expense else "ДОХОДЫ"
        shares = report["shares"]
        if shares:
            labels = [
                f"{item['category']} ({item['share_percent']:.0f}%)"
                for item in shares
            ]
            values = [item["amount"] for item in shares]
            total_sum = sum(values)
            colors = [
                APPLE_CHART_COLORS[i % len(APPLE_CHART_COLORS)]
                for i in range(len(values))
            ]
            wedges, _ = self.ax_pie.pie(
                values,
                startangle=90,
                colors=colors,
                counterclock=False,
                wedgeprops={"width": 0.34, "edgecolor": BG_CARD, "linewidth": 2.5},
            )
            # Центральный текст внутри кольца (в стиле референса)
            self.ax_pie.text(
                0,
                0.18,
                center_caption,
                ha="center",
                va="center",
                fontsize=7.5,
                fontweight="bold",
                color=TEXT_SECONDARY,
            )
            self.ax_pie.text(
                0,
                -0.02,
                f"{total_sum:,.0f} ₽".replace(",", " "),
                ha="center",
                va="center",
                fontsize=12.5,
                fontweight="bold",
                color=TEXT_PRIMARY,
            )
            self.ax_pie.text(
                0,
                -0.21,
                report["month"],
                ha="center",
                va="center",
                fontsize=7.5,
                color=TEXT_SECONDARY,
            )
            self.ax_pie.legend(
                wedges,
                labels,
                loc="center left",
                bbox_to_anchor=(0.94, 0.5),
                frameon=False,
                fontsize=8,
                labelcolor=TEXT_PRIMARY,
            )
            self.ax_pie.set_title(
                f"Доли {title_type}",
                fontsize=10,
                color=TEXT_PRIMARY,
                fontweight="bold",
                pad=6,
            )
        else:
            self.ax_pie.text(
                0.5,
                0.5,
                "Нет данных за месяц",
                ha="center",
                va="center",
                fontsize=9.5,
                color=TEXT_SECONDARY,
            )
            self.ax_pie.set_axis_off()

        # 2. Столбцы со скругленными верхушками за 6 месяцев
        months = [item["month"] for item in dynamics]
        incomes = [item["income"] for item in dynamics]
        expenses = [item["expense"] for item in dynamics]
        x_pos = list(range(len(months)))
        max_val = max(incomes + expenses + [100.0])

        width = 0.32
        last_idx = len(months) - 1
        for idx in x_pos:
            # Прошлые месяцы — мягкие пастельные тона, текущий месяц — насыщенный акцент
            inc_color = "#34C759" if idx == last_idx else "#A7E9B8"
            exp_color = "#0A2540" if idx == last_idx else "#DCE6F2"
            self._draw_rounded_bar(
                self.ax_dyn, idx - width * 0.56, incomes[idx], width, inc_color, max_val
            )
            self._draw_rounded_bar(
                self.ax_dyn, idx + width * 0.56, expenses[idx], width, exp_color, max_val
            )

        # Пиковая подсказка над текущим расходом, если он > 0
        if expenses and expenses[-1] > 0:
            self.ax_dyn.annotate(
                f"{expenses[-1]:,.0f} ₽".replace(",", " "),
                xy=(last_idx + width * 0.56, expenses[-1]),
                xytext=(0, 6),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.5,
                fontweight="bold",
                color="#FFFFFF",
                bbox={"boxstyle": "round,pad=0.28", "fc": "#0A2540", "ec": "none"},
            )

        # Фиктивные бары только для легенды
        self.ax_dyn.bar([], [], color="#34C759", label="Доходы")
        self.ax_dyn.bar([], [], color="#0A2540", label="Расходы")

        self.ax_dyn.set_xlim(-0.6, len(months) - 0.4)
        self.ax_dyn.set_ylim(0, max_val * 1.22)
        self.ax_dyn.spines["top"].set_visible(False)
        self.ax_dyn.spines["right"].set_visible(False)
        self.ax_dyn.spines["left"].set_visible(False)
        self.ax_dyn.spines["bottom"].set_color("#E5E5EA")
        self.ax_dyn.tick_params(axis="y", length=0, labelsize=8, colors=TEXT_SECONDARY)
        self.ax_dyn.tick_params(axis="x", length=0, labelsize=8, colors=TEXT_SECONDARY)
        self.ax_dyn.set_xticks(x_pos)
        self.ax_dyn.set_xticklabels([m[2:] for m in months])
        self.ax_dyn.set_title(
            "Динамика за 6 месяцев",
            fontsize=10,
            color=TEXT_PRIMARY,
            fontweight="bold",
            pad=6,
        )
        self.ax_dyn.legend(fontsize=8, frameon=False, loc="upper left", ncol=2)
        self.ax_dyn.grid(axis="y", linestyle="--", color="#EBEBF0", alpha=0.9)

        self.figure.tight_layout(pad=1.2)
        self.canvas.draw()

    def _export_csv(self) -> None:
        if self.last_report is None:
            return
        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Экспорт аналитики в CSV",
            defaultextension=".csv",
            filetypes=[("CSV файлы", "*.csv")],
            initialfile=f"analytics_{self.last_report['month']}.csv",
        )
        if not filepath:
            return
        count = export_analytics_to_csv(
            filepath,
            self.last_report["rows"],
            self.last_report["month"],
            self.last_report["previous_month"],
            self.last_report["type"],
        )
        messagebox.showinfo("Экспорт завершен", f"Сохранено строк: {count}.", parent=self)
        self.on_status_message(f"Аналитика экспортирована в CSV ({count} строк).")

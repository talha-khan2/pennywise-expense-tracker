"""Reports page: monthly and yearly summaries, charts, insights and exports."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from .. import analytics, charts, reports as report_module
from ..dates import MONTH_NAMES, shift_month
from ..formatting import format_money
from ..theme import (
    AMBER,
    BG,
    BORDER,
    GREEN,
    MUTED,
    PRIMARY,
    RED,
    SKY,
    SURFACE,
    TEXT,
    TEXT_SECONDARY,
    F,
    status_colors,
)
from ..widgets import Card, ChartHost, HoverButton, PeriodControl, SegmentedControl, StatCard, clear_children, configure_tree_style
from .base import BaseView


class ReportsView(BaseView):
    """Generate, visualise and export monthly or yearly finance reports."""

    def __init__(self, parent: tk.Widget, app: Any) -> None:
        super().__init__(parent, app)
        self.mode = "monthly"
        self.month = app.selected_month
        self.year = int(self.month[:4])
        self._synced_month = app.selected_month
        self.report: dict[str, Any] | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=3, minsize=270)
        self.grid_rowconfigure(3, weight=2, minsize=270)

        # ---- Toolbar -------------------------------------------------
        toolbar = tk.Frame(self, bg=BG)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.segment = SegmentedControl(
            toolbar,
            [("Monthly", "monthly"), ("Yearly", "yearly")],
            self.mode,
            command=self._on_mode,
            min_segment=104,
            height=36,
            bg=BG,
        )
        self.segment.pack(side="left")
        self.period = PeriodControl(
            toolbar,
            value=self.month,
            label_fn=self._period_label,
            menu_fn=self._period_menu,
            step_fn=self._period_step,
            on_change=self._on_period,
            bg=BG,
        )
        self.period.pack(side="left", padx=(14, 0))
        right = tk.Frame(toolbar, bg=BG)
        right.pack(side="right")
        HoverButton(right, text="Export CSV", kind="secondary", size=9, padx=13, pady=6, command=lambda: self._export("csv")).pack(
            side="left", padx=(0, 8)
        )
        HoverButton(right, text="Export HTML", kind="primary", size=9, padx=13, pady=6, command=lambda: self._export("html")).pack(
            side="left"
        )

        # ---- KPI strip -----------------------------------------------
        kpi_row = tk.Frame(self, bg=BG)
        kpi_row.grid(row=1, column=0, sticky="ew")
        for index in range(5):
            kpi_row.grid_columnconfigure(index, weight=1, uniform="report_kpi")
        accents = [GREEN, RED, PRIMARY, AMBER, SKY]
        self.stats: list[StatCard] = []
        for index, accent in enumerate(accents):
            card = StatCard(kpi_row, accent=accent, height=92)
            card.grid(row=0, column=index, sticky="ew", padx=(0, 12) if index < 4 else (0, 0))
            self.stats.append(card)

        # ---- Charts --------------------------------------------------
        chart_row = tk.Frame(self, bg=BG)
        chart_row.grid(row=2, column=0, sticky="nsew", pady=(14, 0))
        chart_row.grid_columnconfigure(0, weight=1, uniform="report_charts")
        chart_row.grid_columnconfigure(1, weight=1, uniform="report_charts")
        chart_row.grid_rowconfigure(0, weight=1)

        self.chart1_card = Card(chart_row, radius=14, padding=16)
        self.chart1_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.chart1_title, self.chart1_subtitle = self._chart_header(self.chart1_card, "Daily spending", "")
        self.chart1_host = ChartHost(self.chart1_card.body)
        self.chart1_host.pack(fill="both", expand=True, pady=(6, 0))

        self.chart2_card = Card(chart_row, radius=14, padding=16)
        self.chart2_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.chart2_title, self.chart2_subtitle = self._chart_header(self.chart2_card, "Where the money went", "")
        self.chart2_host = ChartHost(self.chart2_card.body)
        self.chart2_host.pack(fill="both", expand=True, pady=(6, 0))

        # ---- Insights & table ----------------------------------------
        bottom = tk.Frame(self, bg=BG)
        bottom.grid(row=3, column=0, sticky="nsew", pady=(14, 0))
        bottom.grid_columnconfigure(0, weight=4, minsize=320)
        bottom.grid_columnconfigure(1, weight=7)
        bottom.grid_rowconfigure(0, weight=1)

        insights_card = Card(bottom, radius=14, padding=16)
        insights_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        tk.Label(insights_card.body, text="Insights", font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(fill="x")
        tk.Label(
            insights_card.body,
            text="Patterns worth knowing",
            font=F(8.5),
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x", pady=(2, 8))
        self.insights_list = tk.Frame(insights_card.body, bg=SURFACE)
        self.insights_list.pack(fill="both", expand=True)

        table_card = Card(bottom, radius=14, padding=16)
        table_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        tk.Label(table_card.body, text="Category breakdown", font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(fill="x")
        self.table_subtitle = tk.Label(table_card.body, text="", font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w")
        self.table_subtitle.pack(fill="x", pady=(2, 8))
        self.table_body = tk.Frame(table_card.body, bg=SURFACE)
        self.table_body.pack(fill="both", expand=True)

    def _chart_header(self, card: Card, title: str, subtitle: str) -> tuple[tk.Label, tk.Label]:
        header = tk.Frame(card.body, bg=SURFACE)
        header.pack(fill="x")
        title_lbl = tk.Label(header, text=title, font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w")
        title_lbl.pack(anchor="w")
        sub_lbl = tk.Label(header, text=subtitle, font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w")
        sub_lbl.pack(anchor="w", pady=(2, 0))
        return title_lbl, sub_lbl

    # ------------------------------------------------------------------
    # Period state
    # ------------------------------------------------------------------
    def _period_label(self, value: Any) -> str:
        return self.month_name(value) if self.mode == "monthly" else str(value)

    def _period_menu(self) -> list[tuple[str, Any]]:
        return self.app.month_menu() if self.mode == "monthly" else self.app.year_menu()

    def _period_step(self, value: Any, delta: int) -> Any:
        if self.mode == "monthly":
            return shift_month(value, delta)
        return int(value) + delta

    def _on_period(self, value: Any) -> None:
        if self.mode == "monthly":
            self.month = str(value)
            self.app.set_month(self.month, refresh=False)
        else:
            self.year = int(value)
        self.refresh()

    def _on_mode(self, mode: str) -> None:
        self.mode = mode
        self.segment.set(mode)
        if mode == "monthly":
            self.month = self.app.selected_month
            self.period.set_value(self.month)
        else:
            self.year = int(self.month[:4])
            self.period.set_value(self.year)
        self.refresh()

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        if self.app.selected_month != self._synced_month:
            self._synced_month = self.app.selected_month
            self.month = self.app.selected_month
            self.year = int(self.month[:4])
            self.period.set_value(self.month if self.mode == "monthly" else self.year)

        if self.mode == "monthly":
            report = report_module.build_monthly_report(self.manager, self.month)
            figures = charts.monthly_report_figures(report, self.currency)
            self.chart1_title.configure(text="Daily spending")
            self.chart1_subtitle.configure(text=f"Expenses per day · {report['period_label']}")
            self.chart2_title.configure(text="Where the money went")
            self.chart2_subtitle.configure(text=f"Expense share · {report['period_label']}")
            table_title = "Category breakdown"
            self.table_subtitle.configure(text=f"Expense totals for {report['period_label']}, largest first.")
        else:
            report = report_module.build_yearly_report(self.manager, self.year)
            figures = charts.yearly_report_figures(report, self.currency)
            self.chart1_title.configure(text="Income vs expenses")
            self.chart1_subtitle.configure(text=f"Monthly cash flow · {report['period_label']}")
            self.chart2_title.configure(text="Category breakdown")
            self.chart2_subtitle.configure(text=f"Share of annual spending · {report['period_label']}")
            table_title = "Month-by-month overview"
            self.table_subtitle.configure(text=f"Income, expenses and savings for every month of {report['period_label']}.")
        self.report = report

        summary = report["summary"]
        if self.mode == "monthly":
            self.stats[0].set("Income", self.money(summary["income"]), f"{summary['income_count']} income entries")
            self.stats[1].set("Expenses", self.money(summary["expenses"]), f"{summary['expense_count']} expense entries")
            self.stats[2].set("Net savings", self.money(summary["savings"]), "Income minus expenses")
            self.stats[3].set("Savings rate", f"{float(summary['savings_rate']):.1f}%", "Share of income kept")
            self.stats[4].set("Avg daily spend", self.money(summary["avg_daily"]), f"Across {summary['days_counted']} days")
        else:
            self.stats[0].set("Income", self.money(summary["income"]), f"{summary['income_count']} income entries")
            self.stats[1].set("Expenses", self.money(summary["expenses"]), f"{summary['expense_count']} expense entries")
            self.stats[2].set("Net savings", self.money(summary["savings"]), "Income minus expenses")
            self.stats[3].set("Savings rate", f"{float(summary['savings_rate']):.1f}%", "Share of income kept")
            self.stats[4].set(
                "Avg monthly spend",
                self.money(summary["avg_monthly"]),
                f"Across {summary['months_counted']} active months",
            )

        self.chart1_host.show(figures["cashflow" if self.mode == "yearly" else "daily"])
        self.chart2_host.show(figures["categories"])
        self._render_insights(report["insights"])
        self._render_table(report, table_title)

    def _render_insights(self, insights: list[dict[str, str]]) -> None:
        clear_children(self.insights_list)
        if not insights:
            return
        for item in insights[:3]:
            bullet = tk.Frame(self.insights_list, bg=SURFACE)
            bullet.pack(fill="x", pady=(0, 4))
            dot = tk.Canvas(bullet, width=9, height=9, bg=SURFACE, highlightthickness=0, bd=0)
            dot.pack(side="left", anchor="n", pady=(4, 0))
            color = report_module.INSIGHT_COLORS.get(item.get("tone", "primary"), PRIMARY)
            dot.create_oval(1, 1, 8, 8, fill=color, outline="")
            tk.Label(
                bullet,
                text=item["text"],
                font=F(8),
                fg=TEXT_SECONDARY,
                bg=SURFACE,
                wraplength=330,
                justify="left",
                anchor="w",
            ).pack(side="left", fill="x", expand=True, padx=(9, 0))

    def _render_table(self, report: dict[str, Any], title: str) -> None:
        clear_children(self.table_body)
        frame = tk.Frame(self.table_body, bg=SURFACE)
        frame.pack(fill="both", expand=True)

        if report["kind"] == "monthly":
            columns = ("category", "count", "total", "share")
            headings = [
                ("Category", "w", 155, True),
                ("Transactions", "center", 132, False),
                ("Total spent", "e", 120, False),
                ("Share", "e", 80, False),
            ]
            rows = [
                (
                    str(row.category),
                    str(int(row.count)),
                    self.money(float(row.total)),
                    f"{float(row.share_pct):.1f}%",
                )
                for row in report["categories"].itertuples(index=False)
            ]
            empty_text = "No expenses recorded in this period."
        else:
            columns = ("month", "income", "expenses", "savings", "rate")
            headings = [
                ("Month", "w", 115, True),
                ("Income", "e", 90, False),
                ("Expenses", "e", 90, False),
                ("Net savings", "e", 100, False),
                ("Savings rate", "e", 100, False),
            ]
            rows = []
            for row in report["months"].itertuples(index=False):
                month_number = int(str(row.month)[-2:])
                month_name = f"{MONTH_NAMES[month_number - 1]} {report['year']}"
                rate = f"{float(row.savings_rate):.1f}%" if float(row.income) > 0 else "—"
                rows.append(
                    (
                        month_name,
                        self.money(float(row.income)),
                        self.money(float(row.expenses)),
                        self.money(float(row.savings)),
                        rate,
                    )
                )
            empty_text = "No transactions recorded in this year."

        tree = ttk.Treeview(frame, columns=columns, show="headings", style="Compact.Treeview")
        configure_tree_style(tree, rowheight=31)
        for key, (text, anchor, width, stretch) in zip(columns, headings):
            tree.heading(key, text=text, anchor=anchor)
            tree.column(key, anchor=anchor, width=width, stretch=stretch, minwidth=70)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview, style="Vertical.TScrollbar")
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        for index, values in enumerate(rows):
            parity = "even" if index % 2 == 0 else "odd"
            tags = [parity]
            if report["kind"] == "yearly" and float(report["months"].iloc[index]["savings"]) < 0:
                tags.append("loss")
            tree.insert("", "end", values=values, tags=tuple(tags))

        if not rows:
            overlay = tk.Frame(frame, bg=SURFACE)
            tk.Label(overlay, text=empty_text, font=F(10), fg=MUTED, bg=SURFACE).pack()
            overlay.place(relx=0.5, rely=0.45, anchor="center")

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------
    def _export(self, fmt: str) -> None:
        if self.report is None:
            return
        report = self.report
        if fmt == "csv":
            path = self.ask_save_file(
                "Export report as CSV",
                f"PennyWise_{'Monthly' if report['kind'] == 'monthly' else 'Yearly'}_Report_{report['period']}.csv",
                [("CSV files", "*.csv"), ("All files", "*.*")],
            )
            if not path:
                return
            try:
                report_module.export_report_csv(report, path)
            except Exception as exc:
                self.alert("Export failed", str(exc))
                return
            self.app.toast("Report exported as CSV")
        else:
            path = self.ask_save_file(
                "Export report as HTML",
                f"PennyWise_{'Monthly' if report['kind'] == 'monthly' else 'Yearly'}_Report_{report['period']}.html",
                [("HTML files", "*.html"), ("All files", "*.*")],
            )
            if not path:
                return
            try:
                figures = (
                    charts.monthly_report_figures(report, self.currency)
                    if report["kind"] == "monthly"
                    else charts.yearly_report_figures(report, self.currency)
                )
                report_module.export_report_html(report, figures, path, self.currency)
            except Exception as exc:
                self.alert("Export failed", str(exc))
                return
            self.app.toast("Report exported as HTML")

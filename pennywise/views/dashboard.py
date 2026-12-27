"""Dashboard page: KPI cards, cash-flow chart, category donut, recent activity and budget snapshot."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from .. import analytics, charts, theme
from ..dates import format_month_day, month_bounds, shift_month
from ..dialogs import BudgetDialog
from ..formatting import format_money, initials_for
from ..theme import (
    AMBER,
    AMBER_SOFT,
    BG,
    BORDER,
    GREEN,
    GREEN_SOFT,
    ICONS,
    MUTED,
    PRIMARY,
    PRIMARY_SOFT,
    RED,
    RED_SOFT,
    SURFACE,
    TEXT,
    TEXT_SECONDARY,
    TRACK,
    F,
)
from ..widgets import (
    Card,
    CategoryBadge,
    ChartHost,
    KpiCard,
    LinkButton,
    ProgressBar,
    clear_children,
)
from .base import BaseView


class DashboardView(BaseView):
    """At-a-glance overview for the selected month."""

    def __init__(self, parent: tk.Widget, app: Any) -> None:
        super().__init__(parent, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=3, minsize=320)
        self.grid_rowconfigure(2, weight=2, minsize=220)

        # ---- KPI strip ------------------------------------------------
        kpi_row = tk.Frame(self, bg=BG)
        kpi_row.grid(row=0, column=0, sticky="ew")
        kpi_row.grid_columnconfigure(0, weight=1, uniform="kpi")
        kpi_row.grid_columnconfigure(1, weight=1, uniform="kpi")
        kpi_row.grid_columnconfigure(2, weight=1, uniform="kpi")
        kpi_row.grid_columnconfigure(3, weight=1, uniform="kpi")
        specs = [
            ("Net savings", ICONS["wallet"], PRIMARY, PRIMARY_SOFT),
            ("Total income", ICONS["down"], theme.GREEN, GREEN_SOFT),
            ("Total expenses", ICONS["up"], theme.RED, RED_SOFT),
            ("Savings rate", ICONS["percent"], AMBER, AMBER_SOFT),
        ]
        self.kpis: list[KpiCard] = []
        for index, (title, glyph, color, soft) in enumerate(specs):
            card = KpiCard(kpi_row, title=title, glyph=glyph, color=color, soft=soft, height=116)
            card.grid(row=0, column=index, sticky="ew", padx=(0, 14) if index < 3 else (0, 0))
            self.kpis.append(card)

        # ---- Charts ---------------------------------------------------
        chart_row = tk.Frame(self, bg=BG)
        chart_row.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
        chart_row.grid_columnconfigure(0, weight=11, uniform="charts")
        chart_row.grid_columnconfigure(1, weight=7, uniform="charts")
        chart_row.grid_rowconfigure(0, weight=1)

        self.cashflow_card = Card(chart_row, radius=14, padding=16)
        self.cashflow_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.cashflow_subtitle = self._card_header(self.cashflow_card, "Cash flow", "Income vs expenses")
        self.cashflow_host = ChartHost(self.cashflow_card.body)
        self.cashflow_host.pack(fill="both", expand=True, pady=(6, 0))

        self.donut_card = Card(chart_row, radius=14, padding=16)
        self.donut_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.donut_subtitle = self._card_header(self.donut_card, "Spending by category", "This month")
        self.donut_host = ChartHost(self.donut_card.body)
        self.donut_host.pack(fill="both", expand=True, pady=(6, 0))

        # ---- Bottom row ----------------------------------------------
        bottom_row = tk.Frame(self, bg=BG)
        bottom_row.grid(row=2, column=0, sticky="nsew", pady=(14, 0))
        bottom_row.grid_columnconfigure(0, weight=11, uniform="bottom")
        bottom_row.grid_columnconfigure(1, weight=7, uniform="bottom")
        bottom_row.grid_rowconfigure(0, weight=1)

        self.recent_card = Card(bottom_row, radius=14, padding=16)
        self.recent_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self._card_header(self.recent_card, "Recent transactions", "Latest activity", link_text="View all →", link_command=self._view_transactions)
        self.recent_list = tk.Frame(self.recent_card.body, bg=SURFACE)
        self.recent_list.pack(fill="both", expand=True, pady=(8, 0))

        self.snapshot_card = Card(bottom_row, radius=14, padding=16)
        self.snapshot_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.snapshot_subtitle = self._card_header(
            self.snapshot_card, "Budget snapshot", "Monthly plan", link_text="Manage →", link_command=self._view_budgets
        )
        self.snapshot_list = tk.Frame(self.snapshot_card.body, bg=SURFACE)
        self.snapshot_list.pack(fill="both", expand=True, pady=(8, 0))

    def _card_header(
        self,
        card: Card,
        title: str,
        subtitle: str,
        *,
        link_text: str = "",
        link_command: Any = None,
    ) -> tk.Label:
        header = tk.Frame(card.body, bg=SURFACE)
        header.pack(fill="x")
        left = tk.Frame(header, bg=SURFACE)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(anchor="w")
        subtitle_lbl = tk.Label(left, text=subtitle, font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w")
        subtitle_lbl.pack(anchor="w", pady=(2, 0))
        if link_text and link_command:
            LinkButton(header, link_text, link_command, bg=SURFACE).pack(side="right", anchor="ne")
        return subtitle_lbl

    def _view_transactions(self) -> None:
        self.app.show_page("transactions")

    def _view_budgets(self) -> None:
        self.app.show_page("budgets")

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        month = self.app.selected_month
        current = self.manager.month_summary(month)
        previous = self.manager.previous_month_summary(month)
        comparison = analytics.compare_summaries(current, previous)
        prev_label = self.month_name(shift_month(month, -1), short=True)

        self.kpis[0].set(
            self.money(current["savings"]),
            *self._delta(
                comparison["has_previous"],
                current["savings"],
                previous["savings"],
                comparison["savings_pct"] if float(previous["savings"]) > 0 else None,
                higher_is_good=True,
                prev_label=prev_label,
                special=("▲ Positive", "good") if float(previous["savings"]) <= 0 and current["savings"] > 0 else None,
            ),
        )
        self.kpis[1].set(
            self.money(current["income"]),
            *self._delta(
                comparison["has_previous"],
                current["income"],
                previous["income"],
                comparison["income_pct"],
                higher_is_good=True,
                prev_label=prev_label,
            ),
        )
        self.kpis[2].set(
            self.money(current["expenses"]),
            *self._delta(
                comparison["has_previous"],
                current["expenses"],
                previous["expenses"],
                comparison["expenses_pct"],
                higher_is_good=False,
                prev_label=prev_label,
            ),
        )
        rate_delta = comparison["rate_delta"]
        if comparison["has_previous"] and abs(rate_delta) >= 0.05:
            rate_text = f"{'▲' if rate_delta > 0 else '▼'} {abs(rate_delta):.1f} pts"
            rate_tone = "good" if rate_delta > 0 else "bad"
        else:
            rate_text = "— 0.0 pts" if comparison["has_previous"] else ""
            rate_tone = "neutral"
        self.kpis[3].set(
            f"{float(current['savings_rate']):.1f}%",
            rate_text,
            f"vs {prev_label}" if comparison["has_previous"] else "No prior month",
            rate_tone,
        )

        # Charts
        self.cashflow_subtitle.configure(text=f"Last 6 months ending {self.month_name(month, short=True)}")
        self.cashflow_host.show(charts.cashflow_figure(self.manager.cashflow(month, 6), self.currency))

        start, end = month_bounds(month)
        breakdown = self.manager.breakdown("expense", start, end)
        self.donut_subtitle.configure(text=self.month_name(month))
        self.donut_host.show(charts.category_donut_figure(breakdown, self.currency, max_slices=4))

        self.snapshot_subtitle.configure(text=self.month_name(month))
        self._render_recent(month)
        self._render_snapshot(month)

    @staticmethod
    def _delta(
        has_previous: bool,
        current_value: float,
        previous_value: float,
        pct: float | None,
        *,
        higher_is_good: bool,
        prev_label: str,
        special: tuple[str, str] | None = None,
    ) -> tuple[str, str, str]:
        if not has_previous:
            return "", "No prior month data", "neutral"
        if special is not None:
            return special[0], f"vs {prev_label}", special[1]
        if pct is None:
            if abs(current_value - previous_value) < 0.005:
                return "— 0.0%", f"vs {prev_label}", "neutral"
            return ("▲ New", f"vs {prev_label}", "good" if higher_is_good else "bad")
        if abs(pct) < 0.05:
            return "— 0.0%", f"vs {prev_label}", "neutral"
        arrow = "▲" if pct > 0 else "▼"
        good = (pct > 0) == higher_is_good
        return f"{arrow} {abs(pct):.1f}%", f"vs {prev_label}", "good" if good else "bad"

    def _render_recent(self, month: str) -> None:
        clear_children(self.recent_list)
        df = self.manager.transactions_df()
        month_df = analytics.filter_transactions(df, month=month).head(6)
        colors = {category.name: category.color for category in self.manager.categories}

        if month_df.empty:
            tk.Label(
                self.recent_list,
                text="No transactions recorded for this month yet.",
                font=F(10),
                fg=MUTED,
                bg=SURFACE,
                anchor="center",
            ).pack(fill="both", expand=True)
            return

        for index, row in enumerate(month_df.itertuples(index=False)):
            line = tk.Frame(self.recent_list, bg=SURFACE, height=31)
            line.pack(fill="x")
            line.pack_propagate(False)
            category_color = colors.get(row.category, "#64748B")
            CategoryBadge(line, category_color, str(row.category), size=26).pack(side="left", padx=(0, 10))
            info = tk.Frame(line, bg=SURFACE)
            info.pack(side="left", fill="both", expand=True)
            title = str(row.description).strip() if str(row.description).strip() else str(row.category)
            tk.Label(info, text=title, font=F(9.5, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(anchor="w")
            tx_date = row.date.date() if hasattr(row.date, "date") else row.date
            if str(row.description).strip():
                sub = f"{row.category} · {format_month_day(tx_date)}"
            else:
                sub = f"{format_month_day(tx_date)} · {row.method}"
            tk.Label(info, text=sub, font=F(8), fg=MUTED, bg=SURFACE, anchor="w").pack(anchor="w")
            amount_color = GREEN if row.type == "income" else TEXT
            signed_amount = float(row.amount) if row.type == "income" else -float(row.amount)
            amount_text = format_money(signed_amount, self.currency, signed=True)
            tk.Label(line, text=amount_text, font=F(10, "bold"), fg=amount_color, bg=SURFACE, anchor="e").pack(
                side="right", padx=(8, 0)
            )
            if index < len(month_df) - 1:
                tk.Frame(self.recent_list, bg="#F1F5F9", height=1).pack(fill="x")

    def _render_snapshot(self, month: str) -> None:
        clear_children(self.snapshot_list)
        progress = self.manager.budget_progress(month)
        if progress.empty:
            frame = tk.Frame(self.snapshot_list, bg=SURFACE)
            frame.pack(fill="both", expand=True)
            tk.Label(
                frame,
                text="No budgets set for this month.",
                font=F(10),
                fg=TEXT_SECONDARY,
                bg=SURFACE,
                anchor="center",
            ).pack(pady=(16, 4))
            LinkButton(
                frame,
                "Set your first budget →",
                lambda: BudgetDialog(self.app, month).show(),
                bg=SURFACE,
            ).pack()
            return

        total_budget = float(progress["budget"].sum())
        total_spent = float(progress["spent"].sum())
        pct = (total_spent / total_budget * 100.0) if total_budget > 0 else 0.0
        _soft, strong, bar_color = theme.status_colors(analytics.budget_status(pct))

        summary = tk.Frame(self.snapshot_list, bg=SURFACE)
        summary.pack(fill="x", pady=(0, 8))
        top = tk.Frame(summary, bg=SURFACE)
        top.pack(fill="x")
        tk.Label(top, text="Overall", font=F(9, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(side="left")
        tk.Label(
            top,
            text=f"{pct:.0f}% used",
            font=F(9, "bold"),
            fg=strong,
            bg=SURFACE,
            anchor="e",
        ).pack(side="right")
        overall_bar = ProgressBar(summary, height=7, color=bar_color if total_budget > 0 else TRACK)
        overall_bar.pack(fill="x", pady=(6, 4))
        overall_bar.set_value(min(1.0, pct / 100.0) if total_budget > 0 else 0.0, bar_color)
        tk.Label(
            summary,
            text=f"{format_money(total_spent, self.currency, decimals=0)} of {format_money(total_budget, self.currency, decimals=0)}",
            font=F(8.5),
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x")

        tk.Frame(self.snapshot_list, bg="#F1F5F9", height=1).pack(fill="x", pady=(2, 6))
        for row in progress.head(4).itertuples(index=False):
            item = tk.Frame(self.snapshot_list, bg=SURFACE, height=29)
            item.pack(fill="x")
            item.pack_propagate(False)
            CategoryBadge(item, str(row.color), str(row.category), size=22).pack(side="left", padx=(0, 8))
            tk.Label(item, text=str(row.category), font=F(9), fg=TEXT, bg=SURFACE, width=17, anchor="w").pack(
                side="left", anchor="w"
            )
            amount = f"{format_money(float(row.spent), self.currency, decimals=0)} / {format_money(float(row.budget), self.currency, decimals=0)}"
            tk.Label(item, text=amount, font=F(8), fg=MUTED, bg=SURFACE, anchor="e").pack(side="right")
            _r_soft, _r_strong, r_bar = theme.status_colors(row.status)
            bar = ProgressBar(item, height=6, color=r_bar)
            bar.pack(side="left", fill="x", expand=True, padx=(6, 10))
            bar.set_value(min(1.0, float(row.pct_used) / 100.0))

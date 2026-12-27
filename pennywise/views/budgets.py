"""Budgets page: monthly overall progress, per-category limits and unbudgeted spending."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from typing import Any

from .. import analytics, theme
from ..dates import month_bounds, shift_month, today_month
from ..dialogs import BudgetDialog
from ..formatting import format_money
from ..theme import (
    AMBER,
    BG,
    BORDER,
    GREEN,
    MUTED,
    RED,
    SURFACE,
    SURFACE_SOFT,
    TEXT,
    TEXT_SECONDARY,
    TRACK,
    F,
)
from ..widgets import (
    Card,
    CategoryBadge,
    HoverButton,
    IconButton,
    ICONS,
    LinkButton,
    ProgressBar,
    ProgressRing,
    ScrollFrame,
    clear_children,
)
from .base import BaseView


class BudgetsView(BaseView):
    """Set and monitor monthly budgets by category."""

    def __init__(self, parent: tk.Widget, app: Any) -> None:
        super().__init__(parent, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1, minsize=260)

        # ---- Hero ----------------------------------------------------
        self.hero = Card(self, height=176, padding=16, radius=14)
        self.hero.grid(row=0, column=0, sticky="ew")
        hero_body = self.hero.body
        hero_body.grid_columnconfigure(0, weight=1)
        hero_body.grid_columnconfigure(1, weight=0)

        hero_left = tk.Frame(hero_body, bg=SURFACE)
        hero_left.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        self.hero_eyebrow = tk.Label(hero_left, text="", font=F(8, "bold"), fg=MUTED, bg=SURFACE, anchor="w")
        self.hero_eyebrow.pack(fill="x")
        value_row = tk.Frame(hero_left, bg=SURFACE)
        value_row.pack(fill="x", pady=(6, 0))
        self.hero_value = tk.Label(value_row, text="$0.00", font=F(24, "bold"), fg=TEXT, bg=SURFACE, anchor="w")
        self.hero_value.pack(side="left")
        self.hero_of = tk.Label(value_row, text="", font=F(10), fg=MUTED, bg=SURFACE, anchor="w")
        self.hero_of.pack(side="left", padx=(8, 0))
        self.hero_bar = ProgressBar(hero_left, height=9)
        self.hero_bar.pack(fill="x", pady=(12, 10))

        metrics = tk.Frame(hero_left, bg=SURFACE)
        metrics.pack(fill="x")
        self.hero_metrics: dict[str, tk.Label] = {}
        for key, label in (("remaining", "REMAINING"), ("days", "DAYS LEFT"), ("pace", "SAFE DAILY SPEND")):
            col = tk.Frame(metrics, bg=SURFACE)
            col.pack(side="left", padx=(0, 36))
            tk.Label(col, text=label, font=F(8, "bold"), fg=MUTED, bg=SURFACE, anchor="w").pack(anchor="w")
            value = tk.Label(col, text="—", font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w")
            value.pack(anchor="w", pady=(3, 0))
            self.hero_metrics[key] = value

        hero_right = tk.Frame(hero_body, bg=SURFACE)
        hero_right.grid(row=0, column=1, sticky="nsew")
        self.ring = ProgressRing(hero_right, size=112)
        self.ring.pack()
        self.status_pill = tk.Label(hero_right, text="No budget", font=F(8, "bold"), bg=SURFACE_SOFT, fg=MUTED, padx=10, pady=3)
        self.status_pill.pack(pady=(4, 0))

        # ---- Bottom row ---------------------------------------------
        bottom = tk.Frame(self, bg=BG)
        bottom.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
        bottom.grid_columnconfigure(0, weight=1)
        bottom.grid_columnconfigure(1, weight=0, minsize=312)
        bottom.grid_rowconfigure(0, weight=1)

        list_card = Card(bottom, radius=14, padding=16)
        list_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        header = tk.Frame(list_card.body, bg=SURFACE)
        header.pack(fill="x")
        left = tk.Frame(header, bg=SURFACE)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text="Category budgets", font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(anchor="w")
        self.list_subtitle = tk.Label(left, text="", font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w")
        self.list_subtitle.pack(anchor="w", pady=(2, 0))
        actions = tk.Frame(header, bg=SURFACE)
        actions.pack(side="right", anchor="ne")
        HoverButton(actions, text="Copy last month", kind="secondary", size=9, padx=12, pady=6, command=self._copy_last_month).pack(
            side="left", padx=(0, 8)
        )
        HoverButton(actions, text="+  Set budget", kind="primary", size=9, padx=13, pady=6, command=self._open_set).pack(side="left")
        self.scroll = ScrollFrame(list_card.body, bg=SURFACE)
        self.scroll.pack(fill="both", expand=True, pady=(10, 0))
        self.rows_container = self.scroll.inner

        unbudgeted_card = Card(bottom, radius=14, padding=16, width=316)
        unbudgeted_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        tk.Label(unbudgeted_card.body, text="Not budgeted", font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(fill="x")
        tk.Label(
            unbudgeted_card.body,
            text="Spending without a monthly limit",
            font=F(8.5),
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x", pady=(2, 0))
        self.unbudgeted_list = tk.Frame(unbudgeted_card.body, bg=SURFACE)
        self.unbudgeted_list.pack(fill="both", expand=True, pady=(10, 0))
        self.unbudgeted_footer = tk.Frame(unbudgeted_card.body, bg=SURFACE)
        self.unbudgeted_footer.pack(fill="x")

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        month = self.app.selected_month
        progress = self.manager.budget_progress(month)
        unbudgeted = self.manager.unbudgeted_spending(month)
        total_budget = float(progress["budget"].sum()) if not progress.empty else 0.0
        total_spent = float(progress["spent"].sum()) if not progress.empty else 0.0
        pct = (total_spent / total_budget * 100.0) if total_budget > 0 else 0.0
        remaining = total_budget - total_spent
        days_left = self._days_left(month)
        status = analytics.budget_status(pct) if total_budget > 0 else "No budget"
        soft, strong, bar_color = theme.status_colors(status)

        period = self.month_name(month)
        self.hero_eyebrow.configure(text=f"MONTHLY BUDGET  ·  {period.upper()}")
        self.hero_value.configure(text=self.money(total_spent))
        self.hero_of.configure(
            text=f"of {self.money(total_budget)} budgeted" if total_budget > 0 else "— no budget set for this month"
        )
        self.hero_bar.set_value(min(1.0, pct / 100.0) if total_budget > 0 else 0.0, bar_color if total_budget > 0 else TRACK)

        remaining_color = RED if remaining < 0 else TEXT
        self.hero_metrics["remaining"].configure(
            text=self.money(remaining) if total_budget > 0 else "—", fg=remaining_color
        )
        self.hero_metrics["days"].configure(text=f"{days_left} day{'s' if days_left != 1 else ''}" if days_left > 0 or month >= today_month() else "—")
        if days_left > 0 and total_budget > 0 and remaining > 0:
            safe_daily = remaining / days_left
            self.hero_metrics["pace"].configure(text=f"{self.money(safe_daily)}/day")
        else:
            self.hero_metrics["pace"].configure(text="—")

        ring_color = bar_color if total_budget > 0 else TRACK
        self.ring.set_value(min(1.0, pct / 100.0), ring_color, f"{pct:.0f}%" if total_budget > 0 else "—", "used")
        self.status_pill.configure(text=status, bg=soft, fg=strong)

        self.list_subtitle.configure(text=f"Limits for {period} · {len(progress)} categor{'y' if len(progress) == 1 else 'ies'}")
        self._render_budget_rows(progress, month)
        self._render_unbudgeted(unbudgeted)

    @staticmethod
    def _days_left(month: str) -> int:
        today = date.today()
        start, end = month_bounds(month)
        current = today_month()
        if month < current:
            return 0
        if month == current:
            return max(0, (end - today).days + 1)
        return (end - start).days + 1

    def _render_budget_rows(self, progress: Any, month: str) -> None:
        clear_children(self.rows_container)
        if progress.empty:
            empty = tk.Frame(self.rows_container, bg=SURFACE)
            empty.pack(fill="x", pady=(28, 0))
            tk.Label(empty, text="You haven't set any budgets for this month yet.", font=F(10), fg=TEXT_SECONDARY, bg=SURFACE).pack()
            tk.Label(
                empty,
                text="Set a limit per category to see your progress, or copy last month's budgets.",
                font=F(9),
                fg=MUTED,
                bg=SURFACE,
            ).pack(pady=(5, 10))
            LinkButton(empty, "Set your first budget →", self._open_set, bg=SURFACE).pack()
            return

        rows = list(progress.itertuples(index=False))
        for index, row in enumerate(rows):
            item = tk.Frame(self.rows_container, bg=SURFACE, height=50)
            item.pack(fill="x")
            item.pack_propagate(False)
            item.grid_propagate(False)
            item.grid_columnconfigure(1, weight=1)
            item.grid_rowconfigure(0, weight=1)

            cat = tk.Frame(item, bg=SURFACE, width=182)
            cat.grid(row=0, column=0, sticky="ew")
            CategoryBadge(cat, str(row.color), str(row.category), size=28).pack(side="left", padx=(0, 10))
            tk.Label(cat, text=str(row.category), font=F(9.5, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(
                side="left", fill="x", expand=True
            )

            soft, strong, bar_color = theme.status_colors(row.status)
            bar_frame = tk.Frame(item, bg=SURFACE)
            bar_frame.grid(row=0, column=1, sticky="ew", padx=(8, 14))
            bar = ProgressBar(bar_frame, height=9, color=bar_color)
            bar.pack(fill="x", pady=(0, 3))
            bar.set_value(min(1.0, float(row.pct_used) / 100.0))
            tk.Label(
                bar_frame,
                text=f"{float(row.pct_used):.0f}% used",
                font=F(8),
                fg=MUTED,
                bg=SURFACE,
                anchor="w",
            ).pack(fill="x")

            amounts = tk.Frame(item, bg=SURFACE, width=136)
            amounts.grid(row=0, column=2, sticky="ew")
            tk.Label(
                amounts,
                text=f"{format_money(float(row.spent), self.currency, decimals=0)} / {format_money(float(row.budget), self.currency, decimals=0)}",
                font=F(9),
                fg=TEXT_SECONDARY,
                bg=SURFACE,
                anchor="e",
            ).pack(fill="x")

            tk.Label(
                item,
                text=row.status,
                font=F(8, "bold"),
                fg=strong,
                bg=soft,
                padx=8,
                pady=3,
                width=11,
            ).grid(row=0, column=3, sticky="ew", padx=(0, 6))

            controls = tk.Frame(item, bg=SURFACE)
            controls.grid(row=0, column=4, sticky="ew")
            IconButton(controls, ICONS["edit"], size=9, command=lambda b=row: self._edit_budget(b)).pack(side="left")
            IconButton(controls, ICONS["trash"], size=9, kind="danger", command=lambda b=row: self._delete_budget(b)).pack(
                side="left", padx=(2, 0)
            )

            if index < len(rows) - 1:
                tk.Frame(self.rows_container, bg="#F1F5F9", height=1).pack(fill="x")

    def _render_unbudgeted(self, unbudgeted: Any) -> None:
        clear_children(self.unbudgeted_list)
        clear_children(self.unbudgeted_footer)
        total = float(unbudgeted["spent"].sum()) if not unbudgeted.empty else 0.0
        if unbudgeted.empty:
            tk.Label(
                self.unbudgeted_list,
                text="Every expense category with spending\nhas a budget this month.",
                font=F(9),
                fg=MUTED,
                bg=SURFACE,
                justify="center",
                anchor="center",
            ).pack(fill="both", expand=True)
        else:
            for row in unbudgeted.itertuples(index=False):
                line = tk.Frame(self.unbudgeted_list, bg=SURFACE, height=38)
                line.pack(fill="x")
                line.pack_propagate(False)
                CategoryBadge(line, str(row.color), str(row.category), size=24).pack(side="left", padx=(0, 9))
                tk.Label(line, text=str(row.category), font=F(9), fg=TEXT, bg=SURFACE, anchor="w").pack(
                    side="left", fill="x", expand=True
                )
                tk.Label(line, text=self.money(float(row.spent), decimals=0), font=F(9, "bold"), fg=TEXT_SECONDARY, bg=SURFACE, anchor="e").pack(
                    side="right", padx=(0, 6)
                )
                IconButton(
                    line,
                    ICONS["add"],
                    size=8,
                    command=lambda c=str(row.category): BudgetDialog(self.app, self.app.selected_month, preset_category=c).show(),
                    padx=5,
                    pady=3,
                ).pack(side="right")
                tk.Frame(self.unbudgeted_list, bg="#F1F5F9", height=1).pack(fill="x")

        tk.Frame(self.unbudgeted_footer, bg=BORDER, height=1).pack(fill="x", pady=(8, 0))
        row = tk.Frame(self.unbudgeted_footer, bg=SURFACE)
        row.pack(fill="x", pady=(10, 0))
        tk.Label(row, text="Total unbudgeted", font=F(9, "bold"), fg=TEXT_SECONDARY, bg=SURFACE, anchor="w").pack(side="left")
        tk.Label(row, text=self.money(total), font=F(10, "bold"), fg=RED if total > 0 else TEXT, bg=SURFACE, anchor="e").pack(
            side="right"
        )

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _open_set(self) -> None:
        BudgetDialog(self.app, self.app.selected_month).show()

    def _edit_budget(self, row: Any) -> None:
        budget = self.manager.get_budget(self.app.selected_month, str(row.category))
        if budget:
            BudgetDialog(self.app, self.app.selected_month, budget=budget).show()

    def _delete_budget(self, row: Any) -> None:
        month = self.app.selected_month
        category = str(row.category)
        confirmed = self.confirm(
            "Remove budget",
            f"Remove the {self.money(float(row.budget))} monthly limit for {category} in {self.month_name(month)}? "
            "Your transactions will not be affected.",
            confirm_text="Remove budget",
            kind="danger",
        )
        if confirmed:
            self.manager.delete_budget(month, category)
            self.app.notify_data_changed("Budget removed")

    def _copy_last_month(self) -> None:
        target = self.app.selected_month
        previous = shift_month(target, -1)
        copied = self.manager.copy_budgets(previous, target)
        if copied > 0:
            self.app.notify_data_changed(f"Copied {copied} budget(s) from {self.month_name(previous, short=True)}")
        elif not self.manager.budgets_for_month(previous):
            self.app.toast(f"No budgets found for {self.month_name(previous, short=True)}.", kind="error")
        else:
            self.app.toast("All of last month's budgets are already set.", kind="error")

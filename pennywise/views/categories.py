"""Categories page: manage expense and income categories and their colours."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from ..dialogs import CategoryDialog
from ..theme import (
    BG,
    GREEN,
    GREEN_SOFT,
    MUTED,
    PRIMARY,
    PRIMARY_SOFT,
    SURFACE,
    TEXT,
    TEXT_SECONDARY,
    F,
)
from ..widgets import Card, CategoryBadge, HoverButton, IconButton, ICONS, ScrollFrame, SegmentedControl, clear_children
from .base import BaseView


class CategoriesView(BaseView):
    """CRUD view for spending and income categories."""

    def __init__(self, parent: tk.Widget, app: Any) -> None:
        super().__init__(parent, app)
        self.filter = "all"
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        bar = tk.Frame(self, bg=BG)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.filter_toggle = SegmentedControl(
            bar,
            [("All", "all"), ("Expense", "expense"), ("Income", "income")],
            self.filter,
            command=self._on_filter,
            min_segment=96,
            height=36,
            bg=BG,
        )
        self.filter_toggle.pack(side="left")
        self.summary_lbl = tk.Label(bar, text="", font=F(9), fg=MUTED, bg=BG, anchor="w")
        self.summary_lbl.pack(side="left", padx=(16, 0))
        HoverButton(bar, text="+  New category", kind="primary", size=9, padx=14, pady=7, command=self._add_category).pack(
            side="right"
        )

        self.scroll = ScrollFrame(self, bg=BG)
        self.scroll.grid(row=1, column=0, sticky="nsew")
        self.grid_area = self.scroll.inner
        for column in range(3):
            self.grid_area.grid_columnconfigure(column, weight=1, uniform="cat_cards")

    def _on_filter(self, value: str) -> None:
        self.filter = value
        self.refresh()

    def refresh(self) -> None:
        expense_count = len(self.manager.categories_by_type("expense"))
        income_count = len(self.manager.categories_by_type("income"))
        self.summary_lbl.configure(text=f"{expense_count} expense · {income_count} income categories")

        clear_children(self.grid_area)
        categories = [
            category for category in self.manager.categories
            if self.filter == "all" or category.type == self.filter
        ]
        for index, category in enumerate(categories):
            row, col = divmod(index, 3)
            card = Card(self.grid_area, height=116, padding=14, radius=12)
            card.grid(row=row, column=col, sticky="ew", padx=(0, 12) if col < 2 else (0, 0), pady=(0, 12))
            self._render_category_card(card, category)

    def _render_category_card(self, card: Card, category: Any) -> None:
        body = card.body
        top = tk.Frame(body, bg=SURFACE)
        top.pack(fill="x")
        CategoryBadge(top, category.color, category.name, size=34).pack(side="left", padx=(0, 10))
        info = tk.Frame(top, bg=SURFACE)
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text=category.name, font=F(10.5, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(anchor="w")
        is_income = category.type == "income"
        pill = tk.Label(
            info,
            text="Income" if is_income else "Expense",
            font=F(8, "bold"),
            fg=GREEN if is_income else PRIMARY,
            bg=GREEN_SOFT if is_income else PRIMARY_SOFT,
            padx=7,
            pady=1,
            anchor="w",
        )
        pill.pack(anchor="w", pady=(3, 0))

        controls = tk.Frame(top, bg=SURFACE)
        controls.pack(side="right", anchor="ne")
        IconButton(controls, ICONS["edit"], size=9, command=lambda c=category: self._edit_category(c)).pack(side="left")
        IconButton(controls, ICONS["trash"], size=9, kind="danger", command=lambda c=category: self._delete_category(c)).pack(
            side="left", padx=(2, 0)
        )

        usage = self.manager.category_usage(category.name)
        if usage["transactions"] or usage["budgets"]:
            parts = [f"{usage['transactions']} transaction{'s' if usage['transactions'] != 1 else ''}"]
            if usage["budgets"]:
                parts.append(f"{usage['budgets']} budget{'s' if usage['budgets'] != 1 else ''}")
            detail = "  ·  ".join(parts) + f"  ·  {self.money(usage['total_amount'], decimals=0)} tracked"
        else:
            detail = "Unused — safe to delete"
        tk.Label(body, text=detail, font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w").pack(fill="x", pady=(10, 0))

    def _add_category(self) -> None:
        CategoryDialog(self.app).show()

    def _edit_category(self, category: Any) -> None:
        CategoryDialog(self.app, category=category).show()

    def _delete_category(self, category: Any) -> None:
        usage = self.manager.category_usage(category.name)
        if usage["transactions"] or usage["budgets"]:
            parts = []
            if usage["transactions"]:
                parts.append(f"{usage['transactions']} transaction(s)")
            if usage["budgets"]:
                parts.append(f"{usage['budgets']} budget(s)")
            self.alert(
                "Category in use",
                f'"{category.name}" is used by {" and ".join(parts)}. '
                "Edit those records to another category before deleting it.",
                kind="warning",
                button_text="Got it",
            )
            return
        confirmed = self.confirm(
            "Delete category",
            f'Delete the unused {category.type} category "{category.name}"?',
            confirm_text="Delete",
            kind="danger",
        )
        if not confirmed:
            return
        try:
            self.manager.delete_category(category.name)
        except ValueError as exc:
            self.alert("Cannot delete category", str(exc), kind="error")
            return
        self.app.notify_data_changed("Category deleted")

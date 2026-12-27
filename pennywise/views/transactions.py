"""Transactions page: searchable, filterable ledger with CRUD and CSV export."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import ttk
from typing import Any

from .. import analytics, reports
from ..dialogs import TransactionDialog
from ..formatting import format_money
from ..storage import PAYMENT_METHODS
from ..theme import (
    BG,
    BORDER,
    GREEN,
    MUTED,
    PRIMARY,
    RED,
    SURFACE,
    TEXT,
    TEXT_SECONDARY,
    WHITE,
    F,
)
from ..widgets import Card, HoverButton, LinkButton, SearchBox, clear_children, configure_tree_style
from .base import BaseView


class TransactionsView(BaseView):
    """Full transaction ledger with live filters and totals."""

    def __init__(self, parent: tk.Widget, app: Any) -> None:
        super().__init__(parent, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        self._month_to_key: dict[str, str] = {}
        self._key_to_month: dict[str, str] = {}
        self._filtered: Any = None
        self.selected_id: str | None = None

        # ---- Filter bar ----------------------------------------------
        filter_card = Card(self, height=74, padding=14, radius=12)
        filter_card.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        bar = tk.Frame(filter_card.body, bg=SURFACE)
        bar.pack(fill="both", expand=True)
        self.search_box = SearchBox(bar, placeholder="Search transactions…", width=28, on_change=lambda _q: self.refresh_table())
        self.search_box.pack(side="left", padx=(0, 10))

        self.type_var = tk.StringVar(value="All types")
        self.type_combo = ttk.Combobox(
            bar,
            textvariable=self.type_var,
            values=["All types", "Expense", "Income"],
            state="readonly",
            style="Form.TCombobox",
            width=11,
        )
        self.type_combo.pack(side="left", padx=(0, 10))
        self.type_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_table())

        self.category_var = tk.StringVar(value="All categories")
        self.category_combo = ttk.Combobox(
            bar,
            textvariable=self.category_var,
            state="readonly",
            style="Form.TCombobox",
            width=19,
        )
        self.category_combo.pack(side="left", padx=(0, 10))
        self.category_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_table())

        self.month_var = tk.StringVar(value="All months")
        self.month_combo = ttk.Combobox(
            bar,
            textvariable=self.month_var,
            state="readonly",
            style="Form.TCombobox",
            width=16,
        )
        self.month_combo.pack(side="left", padx=(0, 10))
        self.month_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_table())

        LinkButton(bar, "Reset filters", self.reset_filters, bg=SURFACE).pack(side="right")

        # ---- Table card ----------------------------------------------
        table_card = Card(self, radius=14, padding=16)
        table_card.grid(row=1, column=0, sticky="nsew")
        header = tk.Frame(table_card.body, bg=SURFACE)
        header.pack(fill="x")
        left = tk.Frame(header, bg=SURFACE)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text="All transactions", font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(anchor="w")
        self.header_count = tk.Label(left, text="", font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w")
        self.header_count.pack(anchor="w", pady=(2, 0))

        actions = tk.Frame(header, bg=SURFACE)
        actions.pack(side="right", anchor="ne")
        HoverButton(actions, text="Export CSV", kind="secondary", size=9, padx=12, pady=6, command=self._export_csv).pack(side="left", padx=(0, 8))
        HoverButton(actions, text="Edit", kind="secondary", size=9, padx=12, pady=6, command=self._edit_selected).pack(side="left", padx=(0, 8))
        HoverButton(actions, text="Delete", kind="danger", size=9, padx=12, pady=6, command=self._delete_selected).pack(side="left")

        tree_frame = tk.Frame(table_card.body, bg=SURFACE)
        tree_frame.pack(fill="both", expand=True, pady=(12, 0))
        columns = ("date", "category", "description", "method", "amount")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse", style="Treeview")
        configure_tree_style(self.tree)
        headings = {
            "date": ("Date", "center", 124, False),
            "category": ("Category", "w", 185, False),
            "description": ("Description", "w", 350, True),
            "method": ("Method", "w", 125, False),
            "amount": ("Amount", "e", 135, False),
        }
        for key, (text, anchor, width, stretch) in headings.items():
            self.tree.heading(key, text=text, anchor=anchor)
            self.tree.column(key, anchor=anchor, width=width, stretch=stretch, minwidth=80)
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview, style="Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self._edit_selected())
        self.tree.bind("<Return>", lambda _e: self._edit_selected())
        self.tree.bind("<Delete>", lambda _e: self._delete_selected())

        self.empty_overlay = tk.Frame(tree_frame, bg=SURFACE)
        tk.Label(self.empty_overlay, text="No transactions match your filters", font=F(11, "bold"), fg=TEXT_SECONDARY, bg=SURFACE).pack()
        tk.Label(self.empty_overlay, text="Try a different search or reset the filters.", font=F(9), fg=MUTED, bg=SURFACE).pack(pady=(4, 10))
        LinkButton(self.empty_overlay, "Reset filters", self.reset_filters, bg=SURFACE).pack()

        footer = tk.Frame(table_card.body, bg=SURFACE)
        footer.pack(fill="x", pady=(10, 0))
        tk.Frame(footer, bg=BORDER, height=1).pack(fill="x", pady=(0, 8))
        self.footer_count = tk.Label(footer, text="", font=F(9), fg=MUTED, bg=SURFACE, anchor="w")
        self.footer_count.pack(side="left")
        totals = tk.Frame(footer, bg=SURFACE)
        totals.pack(side="right")
        self.income_lbl = tk.Label(totals, text="Income  $0.00", font=F(9, "bold"), fg=GREEN, bg=SURFACE)
        self.income_lbl.pack(side="left", padx=(0, 16))
        self.expense_lbl = tk.Label(totals, text="Expenses  $0.00", font=F(9, "bold"), fg=RED, bg=SURFACE)
        self.expense_lbl.pack(side="left", padx=(0, 16))
        self.net_lbl = tk.Label(totals, text="Net  $0.00", font=F(9, "bold"), fg=TEXT, bg=SURFACE)
        self.net_lbl.pack(side="left")

    # ------------------------------------------------------------------
    # Filtering & rendering
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self._refresh_filter_options()
        self.refresh_table()

    def _refresh_filter_options(self) -> None:
        categories = ["All categories"] + [category.name for category in self.manager.categories]
        if self.category_var.get() not in categories:
            self.category_var.set("All categories")
        self.category_combo.configure(values=categories)

        self._key_to_month = {month: self.month_name(month) for month in self.manager.available_months()}
        self._month_to_key = {label: key for key, label in self._key_to_month.items()}
        month_values = ["All months"] + list(self._month_to_key.keys())
        if self.month_var.get() not in month_values:
            self.month_var.set("All months")
        self.month_combo.configure(values=month_values)

    def reset_filters(self) -> None:
        self.search_box.set_value("")
        self.type_var.set("All types")
        self.category_var.set("All categories")
        self.month_var.set("All months")
        self.refresh_table()

    def _current_filters(self) -> tuple[str, str, str]:
        type_map = {"Expense": "expense", "Income": "income"}
        tx_type = type_map.get(self.type_var.get(), "all")
        category = "" if self.category_var.get() == "All categories" else self.category_var.get()
        month = self._month_to_key.get(self.month_var.get(), "all")
        return tx_type, category, month

    def refresh_table(self) -> None:
        tx_type, category, month = self._current_filters()
        full_df = self.manager.transactions_df()
        filtered = analytics.filter_transactions(
            full_df,
            search=self.search_box.get_value(),
            tx_type=tx_type,
            category=category,
            month=month,
        )
        self._filtered = filtered
        summary = analytics.summarize(filtered)

        for item in self.tree.get_children():
            self.tree.delete(item)
        for index, row in enumerate(filtered.itertuples(index=False)):
            parity = "even" if index % 2 == 0 else "odd"
            tx_date = row.date.date() if hasattr(row.date, "date") else row.date
            description = str(row.description).strip() if str(row.description).strip() else "—"
            signed_amount = float(row.amount) if str(row.type) == "income" else -float(row.amount)
            amount = format_money(signed_amount, self.currency, signed=True)
            self.tree.insert(
                "",
                "end",
                iid=str(row.id),
                values=(tx_date.isoformat(), row.category, description, row.method, amount),
                tags=(str(row.type), parity),
            )

        if self.selected_id and self.tree.exists(self.selected_id):
            self.tree.selection_set(self.selected_id)
            self.tree.focus(self.selected_id)
        else:
            self.selected_id = None

        self.header_count.configure(text=f"{len(filtered)} of {self.manager.transaction_count} entries")
        self.footer_count.configure(text=f"Showing {len(filtered)} transaction(s)")
        self.income_lbl.configure(text=f"Income  {self.money(summary['income'])}")
        self.expense_lbl.configure(text=f"Expenses  {self.money(summary['expenses'])}")
        self.net_lbl.configure(text=f"Net  {self.money(summary['savings'])}")

        if filtered.empty:
            self.empty_overlay.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self.empty_overlay.place_forget()

    def _on_select(self, _event: tk.Event | None = None) -> None:
        selected = self.tree.selection()
        self.selected_id = str(selected[0]) if selected else None

    def _edit_selected(self) -> None:
        self._on_select()
        if not self.selected_id:
            self.app.toast("Select a transaction to edit.", kind="error")
            return
        transaction = self.manager.get_transaction(self.selected_id)
        if transaction is None:
            return
        TransactionDialog(self.app, transaction=transaction).show()

    def _delete_selected(self) -> None:
        self._on_select()
        if not self.selected_id:
            self.app.toast("Select a transaction to delete.", kind="error")
            return
        transaction = self.manager.get_transaction(self.selected_id)
        if transaction is None:
            return
        detail = f" ({transaction.description})" if transaction.description else ""
        confirmed = self.confirm(
            "Delete transaction",
            f"Delete {transaction.type} of {self.money(transaction.amount)} in {transaction.category}{detail} "
            f"on {transaction.date.isoformat()}? This cannot be undone.",
            confirm_text="Delete",
            kind="danger",
        )
        if confirmed:
            self.manager.delete_transaction(transaction.id)
            self.selected_id = None
            self.app.notify_data_changed("Transaction deleted")

    def _export_csv(self) -> None:
        if self._filtered is None or self._filtered.empty:
            self.app.toast("No transactions to export.", kind="error")
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path = self.ask_save_file(
            "Export transactions as CSV",
            f"PennyWise_transactions_{stamp}.csv",
            [("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            reports.export_transactions_csv(self._filtered, path)
        except Exception as exc:
            self.alert("Export failed", str(exc))
            return
        self.app.toast(f"Exported {len(self._filtered)} transaction(s) to CSV")

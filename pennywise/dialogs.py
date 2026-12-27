"""Modal dialogs for adding, editing and confirming PennyWise actions."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Any

from . import theme
from .dates import shift_month, today_month
from .formatting import format_money, initials_for
from .manager import FinanceManager
from .storage import CATEGORY_PALETTE, PAYMENT_METHODS
from .theme import (
    AMBER_SOFT,
    BORDER,
    GREEN_SOFT,
    ICONS,
    MUTED,
    PRIMARY,
    PRIMARY_SOFT,
    RED,
    RED_SOFT,
    SURFACE,
    SURFACE_SOFT,
    TEXT,
    TEXT_SECONDARY,
    WHITE,
    F,
    icon_font,
)
from .widgets import (
    CategoryBadge,
    EntryBox,
    HoverButton,
    IconBadge,
    IconButton,
    SegmentedControl,
    clear_children,
)


def parse_money_text(raw: str, symbol: str) -> float:
    """Strip the display currency symbol and thousands separators, then validate."""
    cleaned = str(raw).replace(symbol, "").replace(",", "").strip()
    return FinanceManager.parse_amount(cleaned)


class BaseDialog(tk.Toplevel):
    """Centred, modal dialog with a standard header and footer."""

    def __init__(self, app: Any, title: str, width: int, height: int, subtitle: str = "") -> None:
        super().__init__(app.root)
        self.app = app
        self.manager = app.manager
        self._width = width
        self._height = height
        self.title(title)
        self.configure(bg=SURFACE)
        self.resizable(False, False)
        self.transient(app.root)

        self.content = tk.Frame(self, bg=SURFACE)
        self.content.pack(fill="both", expand=True, padx=24, pady=20)
        self._build_header(title, subtitle)

        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda _e: self.cancel())
        self.bind("<Return>", self._on_return)

    def _build_header(self, title: str, subtitle: str) -> None:
        header = tk.Frame(self.content, bg=SURFACE)
        header.pack(fill="x")
        left = tk.Frame(header, bg=SURFACE)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, font=F(16, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(fill="x")
        if subtitle:
            tk.Label(left, text=subtitle, font=F(9), fg=MUTED, bg=SURFACE, anchor="w").pack(fill="x", pady=(3, 0))
        IconButton(
            header,
            ICONS["close"],
            size=9,
            kind="ghost",
            command=self.cancel,
            tooltip="Close",
        ).pack(side="right", anchor="ne")
        tk.Frame(self.content, bg=BORDER, height=1).pack(fill="x", pady=(14, 0))

    def _build_footer(
        self,
        save_text: str,
        *,
        save_kind: str = "primary",
        cancel_text: str = "Cancel",
        show_cancel: bool = True,
    ) -> None:
        tk.Frame(self.content, bg=BORDER, height=1).pack(fill="x", pady=(12, 0))
        footer = tk.Frame(self.content, bg=SURFACE)
        footer.pack(fill="x", pady=(12, 0))
        self.save_btn = HoverButton(footer, text=save_text, kind=save_kind, padx=17, pady=8, command=self.submit)
        self.save_btn.pack(side="right")
        if show_cancel:
            HoverButton(footer, text=cancel_text, kind="secondary", padx=15, pady=8, command=self.cancel).pack(
                side="right", padx=(0, 9)
            )

    def _on_return(self, _event: tk.Event) -> str:
        self.submit()
        return "break"

    def show(self) -> None:
        self.update_idletasks()
        width = max(self._width, self.content.winfo_reqwidth() + 48)
        height = max(self._height, self.content.winfo_reqheight() + 40)
        root = self.app.root
        x = root.winfo_rootx() + max(0, (root.winfo_width() - width) // 2)
        y = root.winfo_rooty() + max(0, (root.winfo_height() - height) // 2)
        max_x = self.winfo_screenwidth() - width - 12
        max_y = self.winfo_screenheight() - height - 48
        x = max(12, min(x, max_x))
        y = max(12, min(y, max_y))
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.deiconify()
        self.grab_set()
        self.focus_force()
        self.wait_window(self)

    def submit(self) -> None:
        self.cancel()

    def cancel(self) -> None:
        self.destroy()


class _FieldLabel(tk.Label):
    def __init__(self, parent: tk.Widget, text: str) -> None:
        super().__init__(parent, text=text.upper(), font=F(8, "bold"), fg=TEXT_SECONDARY, bg=parent.cget("bg"), anchor="w")


class TransactionDialog(BaseDialog):
    """Create or edit an income/expense transaction."""

    def __init__(self, app: Any, transaction: Any = None, default_date: date | None = None) -> None:
        is_edit = transaction is not None
        super().__init__(
            app,
            "Edit transaction" if is_edit else "Add transaction",
            552,
            662,
            "Record money coming in or going out.",
        )
        self.transaction = transaction
        self.selected_type = transaction.type if is_edit else "expense"
        self.default_date = default_date or date.today()
        self.error_var = tk.StringVar()
        self._build_form()
        if not is_edit:
            self.after(60, self.amount_box.focus_set)

    def _build_form(self) -> None:
        form = tk.Frame(self.content, bg=SURFACE)
        form.pack(fill="both", expand=True)

        _FieldLabel(form, "Type").pack(fill="x", pady=(8, 0))
        self.type_toggle = SegmentedControl(
            form,
            [("Expense", "expense"), ("Income", "income")],
            self.selected_type,
            command=self._on_type,
            min_segment=226,
        )
        self.type_toggle.pack(fill="x", pady=(6, 0))

        _FieldLabel(form, "Amount").pack(fill="x", pady=(14, 0))
        initial_amount = f"{self.transaction.amount:.2f}" if self.transaction else ""
        self.amount_var = tk.StringVar(value=initial_amount)
        self.amount_box = EntryBox(
            form,
            textvariable=self.amount_var,
            prefix=self.manager.currency_symbol,
            font=F(19, "bold"),
            width=16,
        )
        self.amount_box.pack(fill="x", pady=(6, 0))

        pair = tk.Frame(form, bg=SURFACE)
        pair.pack(fill="x", pady=(14, 0))
        pair.grid_columnconfigure(0, weight=1, uniform="fields")
        pair.grid_columnconfigure(1, weight=1, uniform="fields")

        date_col = tk.Frame(pair, bg=SURFACE)
        date_col.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        _FieldLabel(date_col, "Date").pack(fill="x")
        initial_date = self.transaction.date.isoformat() if self.transaction else self.default_date.isoformat()
        self.date_var = tk.StringVar(value=initial_date)
        EntryBox(
            date_col,
            textvariable=self.date_var,
            suffix_text="Today",
            suffix_command=lambda: self.date_var.set(date.today().isoformat()),
            width=15,
        ).pack(fill="x", pady=(6, 0))

        cat_col = tk.Frame(pair, bg=SURFACE)
        cat_col.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        _FieldLabel(cat_col, "Category").pack(fill="x")
        self.category_var = tk.StringVar()
        self.category_combo = ttk.Combobox(
            cat_col,
            textvariable=self.category_var,
            state="readonly",
            style="Form.TCombobox",
            width=18,
        )
        self.category_combo.pack(fill="x", pady=(6, 0))
        self._refresh_categories()

        _FieldLabel(form, "Description (optional)").pack(fill="x", pady=(14, 0))
        self.desc_box = EntryBox(form, placeholder="e.g. Lunch with team, monthly rent…", width=42)
        if self.transaction:
            self.desc_box.set_value(self.transaction.description)
        self.desc_box.pack(fill="x", pady=(6, 0))

        _FieldLabel(form, "Payment method").pack(fill="x", pady=(14, 0))
        initial_method = self.transaction.method if self.transaction else "Card"
        methods = list(PAYMENT_METHODS)
        if initial_method not in methods:
            methods.insert(0, initial_method)
        self.method_var = tk.StringVar(value=initial_method)
        method_combo = ttk.Combobox(
            form,
            textvariable=self.method_var,
            values=methods,
            state="readonly",
            style="Form.TCombobox",
            width=24,
        )
        method_combo.pack(fill="x", pady=(6, 0))

        self.error_lbl = tk.Label(form, textvariable=self.error_var, font=F(9, "bold"), fg=RED, bg=SURFACE, anchor="w")
        self.error_lbl.pack(fill="x", pady=(10, 0))

        self._build_footer("Save changes" if self.transaction else "Save transaction")

    def _on_type(self, new_type: str) -> None:
        self.selected_type = new_type
        self._refresh_categories()

    def _refresh_categories(self) -> None:
        names = [category.name for category in self.manager.categories_by_type(self.selected_type)]
        self.category_combo.configure(values=names)
        current = self.category_var.get()
        if self.transaction and current in names:
            return
        if current not in names:
            self.category_var.set(names[0] if names else "")

    def submit(self) -> None:
        self.error_var.set("")
        try:
            amount = parse_money_text(self.amount_var.get(), self.manager.currency_symbol)
        except ValueError as exc:
            self.error_var.set(str(exc))
            self.amount_box.focus_set()
            return
        try:
            tx_date = date.fromisoformat(self.date_var.get().strip())
        except ValueError:
            self.error_var.set("Enter a valid date in YYYY-MM-DD format.")
            return
        category = self.category_var.get().strip()
        description = self.desc_box.get_value()
        method = self.method_var.get().strip() or "Card"
        try:
            if self.transaction:
                self.manager.update_transaction(
                    self.transaction.id,
                    date=tx_date,
                    type=self.selected_type,
                    category=category,
                    amount=amount,
                    description=description,
                    method=method,
                )
                message = "Transaction updated"
            else:
                self.manager.add_transaction(
                    tx_date,
                    self.selected_type,
                    category,
                    amount,
                    description=description,
                    method=method,
                )
                message = "Transaction added"
        except ValueError as exc:
            self.error_var.set(str(exc))
            return
        self.app.notify_data_changed(message)
        self.destroy()


class CategoryDialog(BaseDialog):
    """Create or rename/colour a category."""

    def __init__(self, app: Any, category: Any = None) -> None:
        is_edit = category is not None
        super().__init__(
            app,
            "Edit category" if is_edit else "New category",
            520,
            540,
            "Choose a clear name and colour for this category.",
        )
        self.category = category
        self.selected_type = category.type if is_edit else "expense"
        self.selected_color = category.color if is_edit else CATEGORY_PALETTE[0]
        self.error_var = tk.StringVar()
        self._build_form()
        if not is_edit:
            self.after(60, self.name_box.focus_set)

    def _build_form(self) -> None:
        form = tk.Frame(self.content, bg=SURFACE)
        form.pack(fill="both", expand=True)

        _FieldLabel(form, "Category type").pack(fill="x", pady=(8, 0))
        if self.category:
            soft = GREEN_SOFT if self.category.type == "income" else PRIMARY_SOFT
            fg = theme.GREEN if self.category.type == "income" else PRIMARY
            pill = tk.Label(
                form,
                text=f"{'Income' if self.category.type == 'income' else 'Expense'} category  ·  type can't be changed",
                font=F(9, "bold"),
                fg=fg,
                bg=soft,
                padx=12,
                pady=8,
                anchor="w",
            )
            pill.pack(fill="x", pady=(6, 0))
        else:
            self.type_toggle = SegmentedControl(
                form,
                [("Expense", "expense"), ("Income", "income")],
                self.selected_type,
                command=lambda value: setattr(self, "selected_type", value),
                min_segment=236,
            )
            self.type_toggle.pack(fill="x", pady=(6, 0))

        _FieldLabel(form, "Name").pack(fill="x", pady=(14, 0))
        self.name_box = EntryBox(form, placeholder="e.g. Pet Care, Charity, Bonus", width=38)
        if self.category:
            self.name_box.set_value(self.category.name)
        self.name_box.pack(fill="x", pady=(6, 0))

        _FieldLabel(form, "Colour").pack(fill="x", pady=(14, 0))
        self.swatches = tk.Frame(form, bg=SURFACE)
        self.swatches.pack(fill="x", pady=(7, 0))
        self._draw_swatches()

        self.error_lbl = tk.Label(form, textvariable=self.error_var, font=F(9, "bold"), fg=RED, bg=SURFACE, anchor="w")
        self.error_lbl.pack(fill="x", pady=(12, 0))
        self._build_footer("Save category" if self.category else "Create category")

    def _draw_swatches(self) -> None:
        clear_children(self.swatches)
        for index, color in enumerate(CATEGORY_PALETTE):
            selected = color.upper() == self.selected_color.upper()
            swatch = tk.Canvas(
                self.swatches,
                width=34,
                height=34,
                bg=SURFACE,
                highlightthickness=0,
                bd=0,
                cursor="hand2",
                takefocus=0,
            )
            swatch.grid(row=index // 8, column=index % 8, padx=4, pady=4)
            swatch.create_oval(1, 1, 33, 33, outline=color if selected else BORDER, width=2 if selected else 1)
            swatch.create_oval(7, 7, 27, 27, fill=color, outline="")
            if selected:
                swatch.create_text(17, 17, text=ICONS["check"], font=icon_font(8), fill=WHITE, anchor="center")
            swatch.bind("<Button-1>", lambda _e, c=color: self._choose_color(c))

    def _choose_color(self, color: str) -> None:
        self.selected_color = color
        self._draw_swatches()

    def submit(self) -> None:
        self.error_var.set("")
        name = self.name_box.get_value()
        try:
            if self.category:
                self.manager.update_category(self.category.name, new_name=name, color=self.selected_color)
                message = "Category updated"
            else:
                self.manager.add_category(name, self.selected_type, self.selected_color)
                message = "Category created"
        except ValueError as exc:
            self.error_var.set(str(exc))
            self.name_box.focus_set()
            return
        self.app.notify_data_changed(message)
        self.destroy()


class BudgetDialog(BaseDialog):
    """Set or edit a monthly category budget."""

    def __init__(self, app: Any, month: str, budget: Any = None, preset_category: str | None = None) -> None:
        is_edit = budget is not None
        super().__init__(
            app,
            "Edit budget" if is_edit else "Set monthly budget",
            510,
            444 if is_edit else 524,
            "Set a spending limit for one category and month.",
        )
        self.budget = budget
        self.month = budget.month if is_edit else month
        self.preset_category = preset_category
        self.error_var = tk.StringVar()
        self._build_form()
        if not is_edit:
            self.after(60, self.amount_box.focus_set)

    def _build_form(self) -> None:
        form = tk.Frame(self.content, bg=SURFACE)
        form.pack(fill="both", expand=True)

        _FieldLabel(form, "Month").pack(fill="x", pady=(8, 0))
        if self.budget:
            tk.Label(
                form,
                text=self.app.format_month(self.month),
                font=F(10, "bold"),
                fg=TEXT,
                bg=SURFACE_SOFT,
                padx=12,
                pady=8,
                anchor="w",
            ).pack(fill="x", pady=(6, 0))
        else:
            months = self.manager.available_months(extra=[self.month, today_month()])
            future = [shift_month(today_month(), offset) for offset in range(1, 13)]
            month_options = sorted(set(months + future + [self.month]), reverse=True)
            self.month_var = tk.StringVar(value=self.month)
            self.month_combo = ttk.Combobox(
                form,
                textvariable=self.month_var,
                values=month_options,
                state="readonly",
                style="Form.TCombobox",
            )
            self.month_combo.pack(fill="x", pady=(6, 0))
            self.month_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_categories())

        _FieldLabel(form, "Expense category").pack(fill="x", pady=(14, 0))
        if self.budget:
            category = self.manager.get_category(self.budget.category)
            row = tk.Frame(form, bg=SURFACE_SOFT)
            row.pack(fill="x", pady=(6, 0))
            CategoryBadge(row, category.color if category else "#64748B", self.budget.category, size=28).pack(
                side="left", padx=(10, 9), pady=6
            )
            tk.Label(row, text=self.budget.category, font=F(10, "bold"), fg=TEXT, bg=SURFACE_SOFT, anchor="w").pack(
                side="left"
            )
        else:
            self.category_var = tk.StringVar()
            self.category_combo = ttk.Combobox(
                form,
                textvariable=self.category_var,
                state="readonly",
                style="Form.TCombobox",
            )
            self.category_combo.pack(fill="x", pady=(6, 0))
            self.category_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_hint())
            self._refresh_categories()

        _FieldLabel(form, "Monthly limit").pack(fill="x", pady=(14, 0))
        initial = f"{self.budget.amount:.2f}" if self.budget else ""
        self.amount_var = tk.StringVar(value=initial)
        self.amount_box = EntryBox(
            form,
            textvariable=self.amount_var,
            prefix=self.manager.currency_symbol,
            font=F(17, "bold"),
            width=16,
        )
        self.amount_box.pack(fill="x", pady=(6, 0))

        self.hint_lbl = tk.Label(form, text="", font=F(9), fg=MUTED, bg=SURFACE, anchor="w")
        self.hint_lbl.pack(fill="x", pady=(9, 0))
        self._refresh_hint()

        self.error_lbl = tk.Label(form, textvariable=self.error_var, font=F(9, "bold"), fg=RED, bg=SURFACE, anchor="w")
        self.error_lbl.pack(fill="x", pady=(8, 0))
        self._build_footer("Save budget" if self.budget else "Set budget")

    def _refresh_categories(self) -> None:
        self.month = self.month_var.get()
        budgeted = {b.category for b in self.manager.budgets_for_month(self.month)}
        names = [
            category.name
            for category in self.manager.categories_by_type("expense")
            if category.name not in budgeted
        ]
        self.category_combo.configure(values=names)
        if self.preset_category and self.preset_category in names:
            self.category_var.set(self.preset_category)
        elif self.category_var.get() not in names:
            self.category_var.set(names[0] if names else "")
        if hasattr(self, "hint_lbl"):
            self._refresh_hint()

    def _refresh_hint(self) -> None:
        category = self.budget.category if self.budget else self.category_var.get()
        if not category:
            self.hint_lbl.configure(text="Every expense category already has a budget for this month.")
            return
        previous_month = shift_month(self.month, -1)
        spent = self.manager.category_total(previous_month, category)
        if spent > 0:
            self.hint_lbl.configure(
                text=f"Last month you spent {format_money(spent, self.manager.currency_symbol)} on {category}."
            )
        else:
            self.hint_lbl.configure(text=f"No spending recorded for {category} last month.")

    def submit(self) -> None:
        self.error_var.set("")
        category = self.budget.category if self.budget else self.category_var.get().strip()
        if not category:
            self.error_var.set("Choose an expense category to budget for.")
            return
        try:
            amount = parse_money_text(self.amount_var.get(), self.manager.currency_symbol)
            self.manager.set_budget(self.month, category, amount)
        except ValueError as exc:
            self.error_var.set(str(exc))
            self.amount_box.focus_set()
            return
        self.app.notify_data_changed("Budget saved")
        self.destroy()


class ConfirmDialog(BaseDialog):
    """Yes/no confirmation dialog for destructive or significant actions."""

    def __init__(
        self,
        app: Any,
        title: str,
        message: str,
        *,
        confirm_text: str = "Confirm",
        kind: str = "danger",
    ) -> None:
        super().__init__(app, title, 460, 270)
        self.confirmed = False
        body = tk.Frame(self.content, bg=SURFACE)
        body.pack(fill="both", expand=True)
        danger = kind == "danger"
        soft = RED_SOFT if danger else PRIMARY_SOFT
        fg = RED if danger else PRIMARY
        glyph = ICONS["trash"] if danger else ICONS["check"]
        IconBadge(body, size=42, fill=soft, glyph=glyph, fg=fg, use_icon_font=True).pack(anchor="w", pady=(12, 0))
        tk.Label(body, text=message, font=F(10), fg=TEXT_SECONDARY, bg=SURFACE, wraplength=390, justify="left", anchor="w").pack(
            fill="x", pady=(14, 0)
        )
        self._build_footer(confirm_text, save_kind="danger_solid" if danger else "primary")

    def submit(self) -> None:
        self.confirmed = True
        self.destroy()


class AlertDialog(BaseDialog):
    """Single-button alert dialog for validation and import errors."""

    def __init__(self, app: Any, title: str, message: str, *, kind: str = "error", button_text: str = "Got it") -> None:
        super().__init__(app, title, 470, 250)
        body = tk.Frame(self.content, bg=SURFACE)
        body.pack(fill="both", expand=True)
        danger = kind == "error"
        soft = RED_SOFT if danger else AMBER_SOFT if kind == "warning" else PRIMARY_SOFT
        fg = RED if danger else theme.AMBER if kind == "warning" else PRIMARY
        glyph = ICONS["close"] if danger else ICONS["calendar"]
        IconBadge(body, size=40, fill=soft, glyph=glyph, fg=fg, use_icon_font=True).pack(anchor="w", pady=(10, 0))
        tk.Label(body, text=message, font=F(10), fg=TEXT_SECONDARY, bg=SURFACE, wraplength=400, justify="left", anchor="w").pack(
            fill="x", pady=(12, 0)
        )
        self._build_footer(button_text, show_cancel=False)

    def submit(self) -> None:
        self.destroy()

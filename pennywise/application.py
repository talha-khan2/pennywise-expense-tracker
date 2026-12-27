"""The PennyWise desktop application shell."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from pathlib import Path
from typing import Any

from . import theme
from .dates import format_month, month_key, shift_month, today_month
from .formatting import format_money
from .manager import FinanceManager
from .storage import StorageError
from .theme import (
    BG,
    ICONS,
    PRIMARY,
    SIDEBAR,
    SIDEBAR_ACCENT,
    SIDEBAR_BORDER,
    SIDEBAR_CARD,
    SIDEBAR_MUTED,
    SIDEBAR_TEXT,
    WHITE,
    F,
)
from .widgets import Card, HoverButton, IconBadge, NavItem, PeriodControl
from .views.base import BaseView
from .views.budgets import BudgetsView
from .views.categories import CategoriesView
from .views.dashboard import DashboardView
from .views.reports import ReportsView
from .views.settings import SettingsView
from .views.transactions import TransactionsView

PAGE_META: dict[str, tuple[str, str, str]] = {
    "dashboard": ("Dashboard", "Your money at a glance for {period}.", ICONS["dashboard"]),
    "transactions": ("Transactions", "Every income and expense entry in one place.", ICONS["transactions"]),
    "budgets": ("Budgets", "Plan your monthly spending and stay on track.", ICONS["budgets"]),
    "reports": ("Reports", "Understand where your money goes over time.", ICONS["reports"]),
    "categories": ("Categories", "Organise the buckets you track your money in.", ICONS["categories"]),
    "settings": ("Settings", "Preferences, backups and local data.", ICONS["settings"]),
}

VIEW_CLASSES: dict[str, type[BaseView]] = {
    "dashboard": DashboardView,
    "transactions": TransactionsView,
    "budgets": BudgetsView,
    "reports": ReportsView,
    "categories": CategoriesView,
    "settings": SettingsView,
}

PERIOD_PAGES = {"dashboard", "budgets"}


class PennyWiseApp:
    """Main Tk shell: sidebar navigation, header, page registry and toasts."""

    def __init__(self, root: tk.Tk, data_file: str | Path | None = None, seed_demo: bool = True) -> None:
        self.root = root
        self.root.title("PennyWise — Personal Expense Tracker & Budget Manager")
        self.root.configure(bg=BG)
        self.root.geometry("1460x880")
        self.root.minsize(1200, 780)
        self._center_root()

        theme.setup_styles(root)
        self.manager = FinanceManager(data_file, seed_demo=seed_demo)
        self.selected_month = today_month()
        self.pages: dict[str, BaseView] = {}
        self.current_page: str | None = None
        self._toast: tk.Widget | None = None
        self._toast_job: str | None = None

        self._build_sidebar()
        self._build_main()
        self.show_page("dashboard")
        if self.manager.recovered_from_backup:
            self.root.after(
                300,
                lambda: self.alert(
                    "Backup restored",
                    "Your main data file could not be read, so PennyWise restored the last automatic backup "
                    f"at {self.manager.store.backup_path}.",
                    kind="warning",
                ),
            )

    def _center_root(self) -> None:
        self.root.update_idletasks()
        width = 1460
        height = 880
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height - 40) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    # ------------------------------------------------------------------
    # Shell construction
    # ------------------------------------------------------------------
    def _build_sidebar(self) -> None:
        sidebar = tk.Frame(self.root, bg=SIDEBAR, width=238)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=SIDEBAR)
        brand.pack(fill="x", padx=14, pady=(22, 20))
        IconBadge(
            brand,
            size=38,
            fill=PRIMARY,
            glyph="P",
            fg=WHITE,
            use_icon_font=False,
            initial_font=17,
            radius=11,
        ).pack(side="left", padx=(0, 9))
        brand_text = tk.Frame(brand, bg=SIDEBAR)
        brand_text.pack(side="left", fill="y")
        tk.Label(brand_text, text="PennyWise", font=F(15, "bold"), fg=WHITE, bg=SIDEBAR, anchor="w").pack(anchor="w")
        tk.Label(brand_text, text="Personal finance", font=F(9), fg=SIDEBAR_MUTED, bg=SIDEBAR, anchor="w").pack(
            anchor="w", pady=(1, 0)
        )

        tk.Label(sidebar, text="WORKSPACE", font=F(8, "bold"), fg=SIDEBAR_MUTED, bg=SIDEBAR, anchor="w").pack(
            fill="x", padx=26, pady=(6, 8)
        )

        self.nav_items: dict[str, NavItem] = {}
        for key, (label, _subtitle, glyph) in PAGE_META.items():
            item = NavItem(sidebar, label, glyph, lambda name=key: self.show_page(name))
            item.pack(fill="x", padx=12, pady=2)
            self.nav_items[key] = item

        tk.Label(sidebar, text="v1.0  ·  Local & private", font=F(8), fg=SIDEBAR_MUTED, bg=SIDEBAR, anchor="w").pack(
            side="bottom", fill="x", padx=24, pady=(0, 14)
        )
        self.tip_card = Card(
            sidebar,
            bg=SIDEBAR_CARD,
            border=SIDEBAR_BORDER,
            radius=12,
            padding=14,
            height=176,
            outer_bg=SIDEBAR,
        )
        self.tip_card.pack(side="bottom", fill="x", padx=16, pady=(0, 16))
        self.tip_title = tk.Label(
            self.tip_card.body,
            text="MONTHLY INSIGHT",
            font=F(8, "bold"),
            fg=SIDEBAR_ACCENT,
            bg=SIDEBAR_CARD,
            anchor="w",
        )
        self.tip_title.pack(fill="x")
        self.tip_body = tk.Label(
            self.tip_card.body,
            text="",
            font=F(9),
            fg=SIDEBAR_TEXT,
            bg=SIDEBAR_CARD,
            wraplength=166,
            justify="left",
            anchor="nw",
        )
        self.tip_body.pack(fill="x", expand=True, pady=(8, 0))
        self.update_tip()

    def _build_main(self) -> None:
        main = tk.Frame(self.root, bg=BG)
        main.pack(side="right", fill="both", expand=True)

        header = tk.Frame(main, bg=BG, height=106)
        header.pack(fill="x")
        header.pack_propagate(False)

        left = tk.Frame(header, bg=BG)
        left.pack(side="left", fill="y", padx=(28, 0), pady=(22, 0))
        self.page_title_lbl = tk.Label(left, text="Dashboard", font=F(20, "bold"), fg=theme.TEXT, bg=BG, anchor="w")
        self.page_title_lbl.pack(anchor="w")
        self.page_subtitle_lbl = tk.Label(left, text="", font=F(10), fg=theme.MUTED, bg=BG, anchor="w")
        self.page_subtitle_lbl.pack(anchor="w", pady=(3, 0))

        right = tk.Frame(header, bg=BG)
        right.pack(side="right", fill="y", padx=(0, 28), pady=(33, 0))
        self.add_btn = HoverButton(
            right,
            text="+  Add transaction",
            kind="primary",
            padx=17,
            pady=8,
            command=self.open_add_transaction,
        )
        self.add_btn.pack(side="right")
        self.header_period = PeriodControl(
            right,
            value=self.selected_month,
            label_fn=lambda value: self.format_month(value),
            menu_fn=self.month_menu,
            step_fn=lambda value, delta: shift_month(value, delta),
            on_change=self.set_month,
            bg=BG,
        )

        self.page_container = tk.Frame(main, bg=BG)
        self.page_container.pack(fill="both", expand=True, padx=28, pady=(6, 20))

    # ------------------------------------------------------------------
    # Formatting & state helpers
    # ------------------------------------------------------------------
    def format_money(self, value: float, *, signed: bool = False, decimals: int = 2) -> str:
        return format_money(value, self.manager.currency_symbol, decimals=decimals, signed=signed)

    def format_month(self, month: str, short: bool = False) -> str:
        return format_month(month, short=short)

    def month_menu(self) -> list[tuple[str, str]]:
        months = self.manager.available_months(extra=[self.selected_month, today_month()])
        return [(self.format_month(month), month) for month in months]

    def year_menu(self) -> list[tuple[str, int]]:
        years = self.manager.available_years(extra=[int(self.selected_month[:4])])
        return [(str(year), year) for year in years]

    def set_month(self, month: str, *, refresh: bool = True) -> None:
        self.selected_month = month_key(month)
        self.header_period.set_value(self.selected_month)
        self.update_tip()
        if refresh and self.current_page:
            self._update_header()
            self.pages[self.current_page].refresh()

    def update_tip(self) -> None:
        summary = self.manager.month_summary(self.selected_month)
        period = self.format_month(self.selected_month, short=True)
        if summary["count"] == 0:
            text = "Add income or an expense to start tracking your savings and budgets."
        elif summary["income"] > 0:
            rate = float(summary["savings_rate"])
            if rate >= 25:
                text = f"You kept {rate:.0f}% of income in {period}. Great momentum — keep it up!"
            elif rate >= 0:
                text = f"You saved {rate:.0f}% of income in {period}. Review your top categories to save more."
            else:
                text = f"Spending exceeded income in {period}. Check your budget snapshot."
        else:
            spent = self.money(summary["expenses"])
            text = f"You've recorded {spent} of spending in {period}. Add income to see your savings rate."
        self.tip_body.configure(text=text)

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------
    def show_page(self, name: str) -> None:
        if name not in VIEW_CLASSES:
            return
        if self.current_frame is not None:
            self.current_frame.pack_forget()
        if name not in self.pages:
            self.pages[name] = VIEW_CLASSES[name](self.page_container, self)
        frame = self.pages[name]
        self.current_page = name
        frame.pack(fill="both", expand=True)
        for key, nav in self.nav_items.items():
            nav.set_active(key == name)
        self._update_header()
        frame.refresh()

    @property
    def current_frame(self) -> BaseView | None:
        if self.current_page is None:
            return None
        return self.pages.get(self.current_page)

    def _update_header(self) -> None:
        if self.current_page is None:
            return
        title, subtitle, _glyph = PAGE_META[self.current_page]
        period_text = self.format_month(self.selected_month)
        subtitle = subtitle.format(period=period_text)
        self.page_title_lbl.configure(text=title)
        self.page_subtitle_lbl.configure(text=subtitle)

        self.header_period.pack_forget()
        self.add_btn.pack_forget()
        if self.current_page in PERIOD_PAGES:
            self.header_period.pack(side="left", padx=(0, 10))
        self.add_btn.pack(side="left")

    # ------------------------------------------------------------------
    # Actions and notifications
    # ------------------------------------------------------------------
    def open_add_transaction(self, transaction: Any = None, default_date: date | None = None) -> None:
        from .dialogs import TransactionDialog

        if default_date is None and self.current_page in PERIOD_PAGES:
            today = date.today()
            selected = self.selected_month
            current = today_month()
            if selected < current:
                from .dates import month_bounds

                _, month_end = month_bounds(selected)
                default_date = month_end
            elif selected == current:
                default_date = today
            else:
                from .dates import parse_month

                default_date = parse_month(selected)
        TransactionDialog(self, transaction=transaction, default_date=default_date).show()

    def notify_data_changed(self, message: str | None = None) -> None:
        self.selected_month = month_key(self.selected_month)
        self.header_period.refresh()
        self.update_tip()
        if self.current_page:
            self._update_header()
            self.current_frame.refresh()
        if message:
            self.toast(message)

    def alert(self, title: str, message: str, *, kind: str = "error", button_text: str = "Got it") -> None:
        from .dialogs import AlertDialog

        AlertDialog(self, title, message, kind=kind, button_text=button_text).show()

    def toast(self, message: str, kind: str = "success") -> None:
        if self._toast is not None:
            try:
                self._toast.destroy()
            except tk.TclError:
                pass
        if self._toast_job is not None:
            try:
                self.root.after_cancel(self._toast_job)
            except tk.TclError:
                pass

        from .theme import GREEN, RED

        bg = "#0F172A"
        accent = GREEN if kind != "error" else RED
        glyph = ICONS["check"] if kind != "error" else ICONS["close"]
        toast = Card(self.root, bg=bg, border="#26344D", radius=12, padding=0, height=44, outer_bg=BG)
        toast.configure(width=min(440, max(260, len(message) * 7 + 78)))
        toast.pack_propagate(False)
        body = toast.body
        tk.Label(body, text=glyph, font=theme.icon_font(10), fg=accent, bg=bg).pack(side="left", padx=(14, 0))
        tk.Label(body, text=message, font=F(10, "bold"), fg=WHITE, bg=bg, anchor="w").pack(
            side="left", fill="both", expand=True, padx=(10, 14)
        )
        toast.place(relx=1.0, rely=1.0, x=-26, y=-24, anchor="se")
        self.root.tk.call("raise", str(toast))
        self._toast = toast

        def _dismiss() -> None:
            self._toast = None
            try:
                toast.destroy()
            except tk.TclError:
                pass

        self._toast_job = self.root.after(3200, _dismiss)

    def run(self) -> None:
        self.root.mainloop()

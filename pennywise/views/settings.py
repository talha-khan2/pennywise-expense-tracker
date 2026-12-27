"""Settings page: currency preference, local backup tools and about information."""

from __future__ import annotations

import os
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Any

from .. import __version__
from ..dates import today_month
from ..storage import CURRENCIES, StorageError
from ..theme import BG, BORDER, MUTED, PRIMARY, PRIMARY_SOFT, SURFACE, SURFACE_SOFT, TEXT, TEXT_SECONDARY, F
from ..widgets import Card, HoverButton, IconBadge, ScrollFrame, WHITE
from .base import BaseView


class SettingsView(BaseView):
    """Preferences, JSON backup/restore, sample data and app information."""

    def __init__(self, parent: tk.Widget, app: Any) -> None:
        super().__init__(parent, app)
        self.scroll = ScrollFrame(self, bg=BG)
        self.scroll.pack(fill="both", expand=True)
        inner = self.scroll.inner
        inner.grid_columnconfigure(0, weight=1)

        # ---- Preferences ---------------------------------------------
        prefs = Card(inner, height=176, padding=18, radius=14)
        prefs.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self._card_heading(prefs, "Preferences", "Personalise how PennyWise displays your money.")
        row = tk.Frame(prefs.body, bg=SURFACE)
        row.pack(fill="x", pady=(14, 0))
        left = tk.Frame(row, bg=SURFACE)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text="Display currency", font=F(10, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(anchor="w")
        tk.Label(
            left,
            text="Applied to dashboards, budgets, charts and exported reports.",
            font=F(9),
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))
        self.currency_display_to_code: dict[str, str] = {
            f"{name} ({code} {symbol})": code for code, (symbol, name) in CURRENCIES.items()
        }
        self.currency_code_to_display: dict[str, str] = {code: label for label, code in self.currency_display_to_code.items()}
        self.currency_var = tk.StringVar()
        self.currency_combo = ttk.Combobox(
            row,
            textvariable=self.currency_var,
            values=list(self.currency_display_to_code),
            state="readonly",
            style="Form.TCombobox",
            width=28,
        )
        self.currency_combo.pack(side="right", pady=4)
        self.currency_combo.bind("<<ComboboxSelected>>", lambda _e: self._change_currency())

        # ---- Data & storage ------------------------------------------
        data_card = Card(inner, height=380, padding=18, radius=14)
        data_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        self._card_heading(data_card, "Data & storage", "Your records stay in a local JSON file on this computer.")

        path_box = tk.Frame(data_card.body, bg=SURFACE_SOFT, highlightthickness=1, highlightbackground=BORDER, bd=0)
        path_box.pack(fill="x", pady=(12, 0))
        self.path_lbl = tk.Label(
            path_box,
            text="",
            font=F(8.5),
            fg=TEXT_SECONDARY,
            bg=SURFACE_SOFT,
            anchor="w",
            justify="left",
            wraplength=980,
            padx=12,
            pady=8,
        )
        self.path_lbl.pack(fill="x")
        self.stats_lbl = tk.Label(data_card.body, text="", font=F(9), fg=MUTED, bg=SURFACE, anchor="w")
        self.stats_lbl.pack(fill="x", pady=(9, 0))

        buttons1 = tk.Frame(data_card.body, bg=SURFACE)
        buttons1.pack(fill="x", pady=(12, 0))
        HoverButton(buttons1, text="Export backup", kind="secondary", size=9, padx=13, pady=7, command=self._export_backup).pack(
            side="left", padx=(0, 8)
        )
        HoverButton(buttons1, text="Import backup", kind="secondary", size=9, padx=13, pady=7, command=self._import_backup).pack(
            side="left", padx=(0, 8)
        )
        HoverButton(buttons1, text="Open data folder", kind="secondary", size=9, padx=13, pady=7, command=self._open_folder).pack(
            side="left"
        )

        tk.Frame(data_card.body, bg=BORDER, height=1).pack(fill="x", pady=(14, 0))
        buttons2 = tk.Frame(data_card.body, bg=SURFACE)
        buttons2.pack(fill="x", pady=(12, 0))
        HoverButton(buttons2, text="Load sample data", kind="secondary", size=9, padx=13, pady=7, command=self._load_demo).pack(
            side="left", padx=(0, 8)
        )
        HoverButton(buttons2, text="Clear all data", kind="danger", size=9, padx=13, pady=7, command=self._clear_data).pack(
            side="left"
        )
        tk.Label(
            data_card.body,
            text="Clearing data permanently removes all transactions and budgets. Categories and preferences are kept.",
            font=F(8.5),
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x", pady=(10, 0))

        # ---- About ---------------------------------------------------
        about = Card(inner, height=180, padding=18, radius=14)
        about.grid(row=2, column=0, sticky="ew")
        top = tk.Frame(about.body, bg=SURFACE)
        top.pack(fill="x")
        IconBadge(top, size=38, fill=PRIMARY, glyph="P", fg=WHITE, use_icon_font=False, initial_font=16, radius=10).pack(
            side="left", padx=(0, 11)
        )
        title_col = tk.Frame(top, bg=SURFACE)
        title_col.pack(side="left", fill="y")
        tk.Label(title_col, text="PennyWise", font=F(14, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(anchor="w")
        tk.Label(title_col, text=f"Version {__version__}  ·  Personal Expense Tracker & Budget Manager", font=F(9), fg=MUTED, bg=SURFACE, anchor="w").pack(
            anchor="w", pady=(2, 0)
        )
        tk.Label(
            about.body,
            text="Built with Python, Tkinter, Pandas and Matplotlib. No account, no tracking, no cloud sync — "
            "everything is stored privately on your own machine and backed up automatically before each change.",
            font=F(9),
            fg=TEXT_SECONDARY,
            bg=SURFACE,
            wraplength=1060,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(12, 0))

    def _card_heading(self, card: Card, title: str, subtitle: str) -> None:
        tk.Label(card.body, text=title, font=F(11, "bold"), fg=TEXT, bg=SURFACE, anchor="w").pack(fill="x")
        tk.Label(card.body, text=subtitle, font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w").pack(fill="x", pady=(2, 0))

    def refresh(self) -> None:
        self.currency_var.set(self.currency_code_to_display.get(self.manager.currency_code, ""))
        self.path_lbl.configure(text=str(self.manager.data_path))
        self.stats_lbl.configure(
            text=f"{self.manager.transaction_count} transactions  ·  {self.manager.budget_count} budgets  ·  "
            f"{len(self.manager.categories)} categories"
        )

    def _change_currency(self) -> None:
        code = self.currency_display_to_code.get(self.currency_var.get())
        if not code or code == self.manager.currency_code:
            return
        try:
            self.manager.set_currency(code)
        except ValueError as exc:
            self.alert("Currency error", str(exc))
            self.refresh()
            return
        self.app.notify_data_changed("Currency updated")

    def _export_backup(self) -> None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path = self.ask_save_file(
            "Export PennyWise backup",
            f"PennyWise_backup_{stamp}.json",
            [("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            self.manager.export_backup(path)
        except StorageError as exc:
            self.alert("Export failed", str(exc))
            return
        self.app.toast("Backup exported")

    def _import_backup(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.app.root,
            title="Choose a PennyWise backup",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            counts = self.manager.preview_backup(path)
        except StorageError as exc:
            self.alert("Invalid backup", str(exc))
            return
        confirmed = self.confirm(
            "Restore backup",
            f"Replace your current data with the backup at {Path(path).name} "
            f"({counts['transactions']} transactions, {counts['budgets']} budgets)? "
            "This overwrites your current records and settings.",
            confirm_text="Restore backup",
            kind="danger",
        )
        if not confirmed:
            return
        try:
            self.manager.import_backup(path)
        except StorageError as exc:
            self.alert("Restore failed", str(exc))
            return
        self.app.set_month(self.manager.available_months()[0], refresh=False)
        self.app.notify_data_changed("Backup restored")

    def _open_folder(self) -> None:
        folder = self.manager.ensure_data_folder()
        try:
            if os.name == "nt":
                os.startfile(str(folder))  # type: ignore[attr-defined]
            else:
                webbrowser.open(folder.as_uri())
        except OSError as exc:
            self.alert("Could not open folder", f"Open this folder manually: {folder}\n\n{exc}")

    def _load_demo(self) -> None:
        confirmed = self.confirm(
            "Load sample data",
            "Replace your current transactions and budgets with six months of realistic sample data? "
            "Export a backup first if you want to keep your records.",
            confirm_text="Load sample data",
            kind="warning",
        )
        if not confirmed:
            return
        self.manager.load_demo_data()
        self.app.set_month(today_month(), refresh=False)
        self.app.notify_data_changed("Sample data loaded")

    def _clear_data(self) -> None:
        confirmed = self.confirm(
            "Clear all data",
            f"Permanently delete {self.manager.transaction_count} transaction(s) and "
            f"{self.manager.budget_count} budget(s)? Categories and currency settings are kept.",
            confirm_text="Clear all data",
            kind="danger",
        )
        if not confirmed:
            return
        self.manager.clear_all_data()
        self.app.notify_data_changed("All transactions and budgets cleared")

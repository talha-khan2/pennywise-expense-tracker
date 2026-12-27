"""Shared helpers for PennyWise's page views."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog
from typing import Any

from ..dialogs import AlertDialog, ConfirmDialog
from ..theme import BG


class BaseView(tk.Frame):
    """Common conveniences available to every page view."""

    def __init__(self, parent: tk.Widget, app: Any) -> None:
        super().__init__(parent, bg=BG)
        self.app = app
        self.manager = app.manager

    @property
    def currency(self) -> str:
        return self.manager.currency_symbol

    def money(self, value: float, *, signed: bool = False, decimals: int = 2) -> str:
        return self.app.format_money(value, signed=signed, decimals=decimals)

    def month_name(self, month: str, short: bool = False) -> str:
        return self.app.format_month(month, short=short)

    def refresh(self) -> None:
        raise NotImplementedError

    def confirm(
        self,
        title: str,
        message: str,
        *,
        confirm_text: str = "Confirm",
        kind: str = "danger",
    ) -> bool:
        dialog = ConfirmDialog(self.app, title, message, confirm_text=confirm_text, kind=kind)
        dialog.show()
        return dialog.confirmed

    def alert(self, title: str, message: str, *, kind: str = "error", button_text: str = "Got it") -> None:
        AlertDialog(self.app, title, message, kind=kind, button_text=button_text).show()

    def ask_save_file(self, title: str, filename: str, filetypes: list[tuple[str, str]]) -> str | None:
        return filedialog.asksaveasfilename(
            parent=self.app.root,
            title=title,
            initialfile=filename,
            defaultextension=filetypes[0][1],
            filetypes=filetypes,
        )

"""Visual system: colours, typography, MDL2 icon glyphs and ttk styles."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

FONT_FAMILY = "Segoe UI"
ICON_FAMILY = "Segoe MDL2 Assets"

# Surfaces and text
BG = "#F4F6FB"
SURFACE = "#FFFFFF"
SURFACE_SOFT = "#F8FAFC"
BORDER = "#E6EAF2"
BORDER_STRONG = "#D6DFEC"
TEXT = "#0F172A"
TEXT_SECONDARY = "#475569"
MUTED = "#7C8AA0"

# Navigation
SIDEBAR = "#0F172A"
SIDEBAR_HOVER = "#17233A"
SIDEBAR_ACTIVE = "#1E293B"
SIDEBAR_CARD = "#172033"
SIDEBAR_BORDER = "#2B3B57"
SIDEBAR_TEXT = "#CBD5E1"
SIDEBAR_MUTED = "#7C8BA5"
SIDEBAR_ACCENT = "#A5B4FC"

# Semantic colours
PRIMARY = "#4F46E5"
PRIMARY_HOVER = "#4338CA"
PRIMARY_SOFT = "#EEF2FF"
PRIMARY_DARK = "#3730A3"

GREEN = "#059669"
GREEN_BRIGHT = "#10B981"
GREEN_HOVER = "#047857"
GREEN_SOFT = "#ECFDF5"

RED = "#E11D48"
RED_BRIGHT = "#F43F5E"
RED_HOVER = "#BE123C"
RED_SOFT = "#FFF1F2"

AMBER = "#D97706"
AMBER_SOFT = "#FFFBEB"

SKY = "#0284C7"
SKY_SOFT = "#F0F9FF"

TRACK = "#E8EDF5"
WHITE = "#FFFFFF"

# Segoe MDL2 Assets glyphs (verified on Windows 10/11)
ICONS = {
    "dashboard": "\uE80F",
    "transactions": "\uE8C7",
    "budgets": "\uE8EF",
    "reports": "\uE9F9",
    "categories": "\uE8EC",
    "settings": "\uE713",
    "add": "\uE710",
    "close": "\uE711",
    "search": "\uE721",
    "trash": "\uE74D",
    "edit": "\uE70F",
    "check": "\uE73E",
    "chevron_down": "\uE70D",
    "chevron_left": "\uE76B",
    "chevron_right": "\uE76C",
    "up": "\uE74A",
    "down": "\uE74B",
    "wallet": "\uE7B8",
    "copy": "\uE8C8",
    "save": "\uE74E",
    "calendar": "\uE8F5",
    "percent": "\uE94C",
    "bank": "\uE825",
    "cards": "\uE8A9",
    "download": "\uE896",
}

CATEGORY_PALETTE = [
    "#EF4444",
    "#F97316",
    "#F59E0B",
    "#EAB308",
    "#84CC16",
    "#10B981",
    "#14B8A6",
    "#06B6D4",
    "#0EA5E9",
    "#3B82F6",
    "#6366F1",
    "#8B5CF6",
    "#A855F7",
    "#EC4899",
    "#DB2777",
    "#64748B",
]

STATUS_STYLES = {
    "On track": (GREEN_SOFT, GREEN, GREEN_BRIGHT),
    "Near limit": (AMBER_SOFT, AMBER, "#F59E0B"),
    "At limit": (RED_SOFT, RED, RED_BRIGHT),
    "Over budget": (RED_SOFT, RED, RED_BRIGHT),
}


def F(size: float = 10, weight: str = "normal") -> tuple[str, int, str]:
    """Return a Segoe UI font tuple for Tk widgets (Tk requires integer sizes)."""
    return (FONT_FAMILY, int(round(size)), weight)


def icon_font(size: int = 11) -> tuple[str, int]:
    return (ICON_FAMILY, size)


def status_colors(status: str) -> tuple[str, str, str]:
    return STATUS_STYLES.get(status, (PRIMARY_SOFT, PRIMARY, PRIMARY))


def setup_styles(root: tk.Tk) -> None:
    """Apply a clean, modern ttk theme used for trees, comboboxes and scrollbars."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", font=F(10), background=BG, foreground=TEXT, borderwidth=0)
    style.configure(
        "Form.TCombobox",
        fieldbackground=WHITE,
        background=WHITE,
        foreground=TEXT,
        lightcolor=WHITE,
        darkcolor=BORDER,
        bordercolor=BORDER,
        arrowcolor=TEXT_SECONDARY,
        padding=(9, 7),
        font=F(10),
        relief="flat",
        selectbackground=PRIMARY_SOFT,
        selectforeground=TEXT,
    )
    style.map(
        "Form.TCombobox",
        fieldbackground=[("readonly", WHITE), ("focus", WHITE)],
        bordercolor=[("focus", PRIMARY), ("hover", BORDER_STRONG), ("!focus", BORDER)],
        arrowcolor=[("focus", PRIMARY), ("!focus", TEXT_SECONDARY)],
    )

    style.configure(
        "Treeview",
        background=WHITE,
        fieldbackground=WHITE,
        foreground=TEXT,
        rowheight=37,
        font=F(10),
        borderwidth=0,
        relief="flat",
    )
    style.configure(
        "Treeview.Heading",
        background=SURFACE_SOFT,
        foreground=TEXT_SECONDARY,
        font=F(9, "bold"),
        relief="flat",
        borderwidth=0,
        padding=(10, 9),
    )
    style.map(
        "Treeview",
        background=[("selected", PRIMARY_SOFT)],
        foreground=[("selected", TEXT)],
    )
    style.map("Treeview.Heading", background=[("active", "#EEF2F7")])
    style.configure("Compact.Treeview", rowheight=31)
    style.configure("Compact.Treeview.Heading", font=F(8, "bold"), padding=(6, 8))

    style.configure(
        "Vertical.TScrollbar",
        troughcolor=SURFACE,
        background=BORDER_STRONG,
        arrowcolor=MUTED,
        borderwidth=0,
        arrowsize=12,
        relief="flat",
    )
    style.map("Vertical.TScrollbar", background=[("active", MUTED)])

    root.option_add("*TCombobox*Listbox.font", F(10))
    root.option_add("*TCombobox*Listbox.background", WHITE)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", PRIMARY_SOFT)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXT)
    root.option_add("*TCombobox*Listbox.borderWidth", 0)
    root.option_add("*TCombobox*Listbox.highlightThickness", 0)


def available_fonts() -> set[str]:
    root = tk.Tk()
    root.withdraw()
    families = set(tkfont.families(root))
    root.destroy()
    return families

"""Reusable Tk widgets for PennyWise's desktop UI."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Iterable, Sequence

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from .formatting import initials_for
from . import theme
from .theme import (
    AMBER,
    BG,
    BORDER,
    BORDER_STRONG,
    GREEN,
    ICONS,
    MUTED,
    PRIMARY,
    PRIMARY_SOFT,
    RED,
    SIDEBAR,
    SIDEBAR_ACCENT,
    SIDEBAR_ACTIVE,
    SIDEBAR_CARD,
    SIDEBAR_HOVER,
    SIDEBAR_TEXT,
    SURFACE,
    SURFACE_SOFT,
    TEXT,
    TEXT_SECONDARY,
    TRACK,
    WHITE,
    F,
    icon_font,
)


def rounded_points(x1: float, y1: float, x2: float, y2: float, radius: float) -> list[float]:
    """Corner points for a smooth rounded rectangle polygon."""
    r = max(0.0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    return [
        x1 + r,
        y1,
        x2 - r,
        y1,
        x2,
        y1,
        x2,
        y1 + r,
        x2,
        y2 - r,
        x2,
        y2,
        x2 - r,
        y2,
        x1 + r,
        y2,
        x1,
        y2,
        x1,
        y2 - r,
        x1,
        y1 + r,
        x1,
        y1,
    ]


class Card(tk.Canvas):
    """A rounded white card whose child widgets live in ``self.body``."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        bg: str = SURFACE,
        border: str = BORDER,
        radius: int = 14,
        padding: int = 16,
        height: int | None = None,
        outer_bg: str | None = None,
        **kwargs: Any,
    ) -> None:
        if outer_bg is None:
            try:
                outer_bg = parent.cget("bg")
            except (tk.TclError, AttributeError):
                outer_bg = BG
        kwargs.setdefault("highlightthickness", 0)
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("takefocus", 0)
        if height is not None:
            kwargs["height"] = height
        super().__init__(parent, bg=outer_bg, **kwargs)
        self._fill = bg
        self._border = border
        self._radius = radius
        self._pad = padding
        self._shape = self.create_polygon([0, 0, 0, 0], smooth=True, fill=bg, outline=border, width=1)
        self.tag_lower(self._shape)
        self.body = tk.Frame(self, bg=bg)
        self._window = self.create_window(padding, padding, anchor="nw", window=self.body)
        self.bind("<Configure>", self._on_configure)
        self._on_configure(None)

    def _on_configure(self, _event: tk.Event | None) -> None:
        width = self.winfo_width()
        height = self.winfo_height()
        if width <= 2 or height <= 2:
            return
        points = rounded_points(1, 1, width - 1, height - 1, self._radius)
        self.coords(self._shape, *points)
        self.itemconfigure(self._shape, fill=self._fill, outline=self._border)
        inner_width = max(1, width - 2 * self._pad)
        inner_height = max(1, height - 2 * self._pad)
        self.itemconfigure(self._window, width=inner_width, height=inner_height)

    def recolor(self, bg: str | None = None, border: str | None = None) -> None:
        if bg is not None:
            self._fill = bg
            self.body.configure(bg=bg)
        if border is not None:
            self._border = border
        self._on_configure(None)


class HoverButton(tk.Button):
    """Flat modern button with predictable hover colours."""

    PALETTES = {
        "primary": (PRIMARY, theme.PRIMARY_HOVER, WHITE, None),
        "secondary": (WHITE, SURFACE_SOFT, TEXT, BORDER),
        "ghost": (WHITE, SURFACE_SOFT, TEXT_SECONDARY, None),
        "ghost_bg": (BG, "#E9EEF7", TEXT_SECONDARY, None),
        "danger": (WHITE, theme.RED_SOFT, RED, "#FECDD3"),
        "danger_solid": (RED, theme.RED_HOVER, WHITE, None),
        "green": (theme.GREEN, theme.GREEN_HOVER, WHITE, None),
    }

    def __init__(
        self,
        parent: tk.Widget,
        *,
        kind: str = "primary",
        command: Callable[[], Any] | None = None,
        font: tuple | None = None,
        size: int = 10,
        bold: bool = True,
        padx: int = 15,
        pady: int = 8,
        bg: str | None = None,
        border: str | None = None,
        **kwargs: Any,
    ) -> None:
        normal, hover, fg, default_border = self.PALETTES.get(kind, self.PALETTES["primary"])
        if bg is not None:
            normal = bg
        if border is not None:
            default_border = border
        super().__init__(
            parent,
            text=kwargs.pop("text", ""),
            command=command,
            font=font or F(size, "bold" if bold else "normal"),
            bg=normal,
            fg=fg,
            activebackground=hover,
            activeforeground=fg,
            relief="flat",
            bd=0,
            highlightthickness=1 if default_border else 0,
            highlightbackground=default_border or normal,
            highlightcolor=default_border or normal,
            padx=padx,
            pady=pady,
            cursor="hand2",
            takefocus=0,
            **kwargs,
        )
        self._normal_bg = normal
        self._hover_bg = hover
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event: tk.Event) -> None:
        if str(self["state"]) == "normal":
            self.configure(bg=self._hover_bg)

    def _on_leave(self, _event: tk.Event) -> None:
        if str(self["state"]) == "normal":
            self.configure(bg=self._normal_bg)


class IconButton(HoverButton):
    """Compact icon-only button using the Segoe MDL2 icon font."""

    def __init__(
        self,
        parent: tk.Widget,
        glyph: str,
        *,
        kind: str = "ghost",
        size: int = 10,
        command: Callable[[], Any] | None = None,
        tooltip: str = "",
        padx: int = 7,
        pady: int = 5,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            parent,
            text=glyph,
            font=icon_font(size),
            kind=kind,
            command=command,
            padx=padx,
            pady=pady,
            **kwargs,
        )
        if tooltip:
            self._tooltip = tooltip
            self.bind("<Enter>", lambda _e: self.configure(bg=self._hover_bg), add="+")
        else:
            self._tooltip = ""


class LinkButton(tk.Label):
    """Text-only link with a pointer cursor and hover underline."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command: Callable[[], Any],
        *,
        color: str = PRIMARY,
        size: int = 9,
        bg: str | None = None,
    ) -> None:
        if bg is None:
            try:
                bg = parent.cget("bg")
            except (tk.TclError, AttributeError):
                bg = SURFACE
        super().__init__(parent, text=text, font=F(size, "bold"), fg=color, bg=bg, cursor="hand2")
        self._normal_font = F(size, "bold")
        self._hover_font = (F(size, "bold")[0], F(size, "bold")[1], "bold underline")
        self.bind("<Enter>", lambda _e: self.configure(font=self._hover_font))
        self.bind("<Leave>", lambda _e: self.configure(font=self._normal_font))
        self.bind("<Button-1>", lambda _e: command())


class NavItem(tk.Canvas):
    """Sidebar navigation button drawn directly on a Canvas."""

    def __init__(
        self,
        parent: tk.Widget,
        label: str,
        glyph: str,
        command: Callable[[], Any],
        *,
        height: int = 44,
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=SIDEBAR,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=0,
        )
        self._label = label
        self._glyph = glyph
        self._command = command
        self._active = False
        self._hover = False
        self._shape = self.create_polygon([0, 0, 0, 0], smooth=True, fill=SIDEBAR)
        self._accent = self.create_line(0, 0, 0, 0, fill=SIDEBAR_ACCENT, width=3, capstyle="round")
        self._icon_text = self.create_text(0, 0, anchor="center")
        self._label_text = self.create_text(0, 0, anchor="w")
        self.tag_lower(self._shape)
        self.bind("<Configure>", self._draw)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", lambda _e: command())

    def set_active(self, active: bool) -> None:
        self._active = active
        self._draw()

    def _on_enter(self, _event: tk.Event) -> None:
        self._hover = True
        self._draw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hover = False
        self._draw()

    def _draw(self, _event: tk.Event | None = None) -> None:
        width = self.winfo_width()
        height = self.winfo_height()
        if width <= 2 or height <= 2:
            return
        if self._active:
            background = SIDEBAR_ACTIVE
            icon_color = SIDEBAR_ACCENT
            text_color = WHITE
        elif self._hover:
            background = SIDEBAR_HOVER
            icon_color = SIDEBAR_TEXT
            text_color = WHITE
        else:
            background = SIDEBAR
            icon_color = SIDEBAR_TEXT
            text_color = "#B6C2D6"
        self.coords(self._shape, *rounded_points(2, 2, width - 2, height - 2, 10))
        self.itemconfigure(self._shape, fill=background, outline="")
        if self._active:
            self.coords(self._accent, 10, 12, 10, height - 12)
            self.itemconfigure(self._accent, state="normal")
        else:
            self.itemconfigure(self._accent, state="hidden")
        self.coords(self._icon_text, 30, height / 2)
        self.itemconfigure(self._icon_text, text=self._glyph, font=icon_font(12), fill=icon_color)
        self.coords(self._label_text, 52, height / 2)
        self.itemconfigure(
            self._label_text,
            text=self._label,
            font=F(10, "bold" if self._active else "normal"),
            fill=text_color,
        )


class IconBadge(tk.Canvas):
    """Rounded colour tile containing an icon glyph or a category initial."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        size: int = 40,
        fill: str = PRIMARY_SOFT,
        glyph: str = "",
        fg: str = PRIMARY,
        use_icon_font: bool = False,
        radius: int | None = None,
        initial_font: int = 13,
    ) -> None:
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=parent.cget("bg") if isinstance(parent, tk.Frame) else BG,
            highlightthickness=0,
            bd=0,
            takefocus=0,
        )
        self.pack_propagate(False)
        self._size = size
        self._fill = fill
        self._glyph = glyph
        self._fg = fg
        self._use_icon = use_icon_font
        self._radius = radius if radius is not None else max(6, size // 3)
        self._initial_font = initial_font
        self._shape = self.create_polygon([0, 0, 0, 0], smooth=True, fill=fill, outline="")
        self._text = self.create_text(size / 2, size / 2, anchor="center")
        self.tag_lower(self._shape)
        self.bind("<Configure>", self._draw)
        self._draw()

    def _draw(self, _event: tk.Event | None = None) -> None:
        size = min(self.winfo_width(), self.winfo_height())
        if size <= 2:
            size = self._size
        self.coords(self._shape, *rounded_points(1, 1, size - 1, size - 1, self._radius))
        font_spec = icon_font(15 if size >= 36 else 12) if self._use_icon else F(self._initial_font, "bold")
        self.coords(self._text, size / 2, size / 2)
        self.itemconfigure(self._text, text=self._glyph, font=font_spec, fill=self._fg)

    def set(self, fill: str, glyph: str, fg: str) -> None:
        self._fill = fill
        self._glyph = glyph
        self._fg = fg
        self._draw()


class ProgressBar(tk.Canvas):
    """A slim rounded progress track."""

    def __init__(self, parent: tk.Widget, *, height: int = 9, color: str = GREEN, bg: str | None = None) -> None:
        if bg is None:
            bg = parent.cget("bg") if isinstance(parent, tk.Frame) else SURFACE
        super().__init__(parent, height=height, bg=bg, highlightthickness=0, bd=0, takefocus=0)
        self.pack_propagate(False)
        self._height = height
        self._fraction = 0.0
        self._color = color
        self._track_line = self.create_line(0, 0, 0, 0, fill=TRACK, width=max(3, height - 2), capstyle="round")
        self._fill_line = self.create_line(0, 0, 0, 0, fill=color, width=max(3, height - 2), capstyle="round")
        self.bind("<Configure>", self._draw)
        self._draw()

    def set_value(self, fraction: float, color: str | None = None) -> None:
        self._fraction = max(0.0, min(1.0, float(fraction)))
        if color is not None:
            self._color = color
        self._draw()

    def _draw(self, _event: tk.Event | None = None) -> None:
        width = self.winfo_width()
        height = self.winfo_height()
        if width <= 4 or height <= 2:
            return
        line_width = max(3, self._height - 2)
        radius = line_width / 2
        center_y = height / 2
        start = radius + 1
        end = max(start, width - radius - 1)
        self.coords(self._track_line, start, center_y, end, center_y)
        self.itemconfigure(self._track_line, width=line_width)
        if self._fraction > 0 and end > start:
            fill_end = start + (end - start) * self._fraction
            self.coords(self._fill_line, start, center_y, max(start + 0.5, fill_end), center_y)
            self.itemconfigure(self._fill_line, fill=self._color, width=line_width, state="normal")
        else:
            self.itemconfigure(self._fill_line, state="hidden")


class ProgressRing(tk.Canvas):
    """Circular progress indicator with centred label text."""

    def __init__(self, parent: tk.Widget, size: int = 112, *, bg: str = SURFACE) -> None:
        super().__init__(parent, width=size, height=size, bg=bg, highlightthickness=0, bd=0, takefocus=0)
        self.pack_propagate(False)
        self._size = size
        self._fraction = 0.0
        self._color = GREEN
        self._label = "0%"
        self._sub = "used"
        self._track = self.create_oval(0, 0, 0, 0, outline=TRACK, width=10)
        self._arc = self.create_arc(0, 0, 0, 0, start=90, extent=0, style="arc", outline=GREEN, width=10)
        self._text = self.create_text(0, 0, anchor="center", text="", font=F(17, "bold"), fill=TEXT)
        self._sub_text = self.create_text(0, 0, anchor="center", text="", font=F(8), fill=MUTED)
        self.bind("<Configure>", self._draw)
        self._draw()

    def set_value(self, fraction: float, color: str, label: str, sub: str = "used") -> None:
        self._fraction = max(0.0, float(fraction))
        self._color = color
        self._label = label
        self._sub = sub
        self._draw()

    def _draw(self, _event: tk.Event | None = None) -> None:
        size = min(self.winfo_width(), self.winfo_height())
        if size <= 4:
            size = self._size
        pad = 8
        self.coords(self._track, pad, pad, size - pad, size - pad)
        self.coords(self._arc, pad, pad, size - pad, size - pad)
        extent = -359.9 * min(1.0, self._fraction)
        self.itemconfigure(self._arc, extent=extent, outline=self._color, state="normal" if self._fraction > 0 else "hidden")
        self.coords(self._text, size / 2, size / 2 - 8)
        self.itemconfigure(self._text, text=self._label)
        self.coords(self._sub_text, size / 2, size / 2 + 13)
        self.itemconfigure(self._sub_text, text=self._sub)


class SegmentedControl(tk.Canvas):
    """Two-to-four option pill selector drawn on a Canvas."""

    def __init__(
        self,
        parent: tk.Widget,
        options: Sequence[tuple[str, Any] | str],
        value: Any,
        command: Callable[[Any], Any] | None = None,
        *,
        height: int = 38,
        min_segment: int = 100,
        bg: str | None = None,
    ) -> None:
        if bg is None:
            bg = parent.cget("bg") if isinstance(parent, tk.Frame) else BG
        super().__init__(parent, bg=bg, height=height, highlightthickness=0, bd=0, cursor="hand2", takefocus=0)
        self.pack_propagate(False)
        self._items = [
            (option, option) if isinstance(option, str) else (option[0], option[1]) for option in options
        ]
        self._value = value
        self._command = command
        self._height = height
        total_width = 8 + sum(max(min_segment, len(label) * 7 + 38) for label, _ in self._items)
        self.configure(width=total_width)
        self._shape = self.create_polygon([0, 0, 0, 0], smooth=True, fill="#EDF1F7", outline="")
        self._segments: list[int] = []
        self._texts: list[int] = []
        for _ in self._items:
            self._segments.append(self.create_polygon([0, 0, 0, 0], smooth=True, fill=WHITE, outline=""))
            self._texts.append(self.create_text(0, 0, anchor="center"))
        self.tag_lower(self._shape)
        self.bind("<Configure>", self._draw)
        self.bind("<Button-1>", self._click)
        self._draw()

    def set(self, value: Any) -> None:
        self._value = value
        self._draw()

    def _click(self, event: tk.Event) -> None:
        width = self.winfo_width()
        usable = max(1, width - 8)
        seg_width = usable / max(1, len(self._items))
        index = max(0, min(len(self._items) - 1, int((event.x - 4) / seg_width)))
        chosen = self._items[index][1]
        self.set(chosen)
        if self._command:
            self._command(chosen)

    def _draw(self, _event: tk.Event | None = None) -> None:
        width = self.winfo_width()
        height = self.winfo_height()
        if width <= 4 or height <= 4:
            return
        self.coords(self._shape, *rounded_points(1, 1, width - 1, height - 1, min(11, height / 2)))
        usable = width - 8
        seg_width = usable / max(1, len(self._items))
        for index, (label, value) in enumerate(self._items):
            x1 = 4 + index * seg_width
            x2 = x1 + seg_width
            selected = value == self._value
            shape = self._segments[index]
            text = self._texts[index]
            self.coords(shape, *rounded_points(x1 + 2, 3, x2 - 2, height - 3, min(9, height / 2 - 2)))
            self.itemconfigure(
                shape,
                fill=WHITE if selected else "#EDF1F7",
                outline=BORDER if selected else "",
            )
            self.coords(text, (x1 + x2) / 2, height / 2)
            self.itemconfigure(
                text,
                text=label,
                font=F(10, "bold" if selected else "normal"),
                fill=PRIMARY if selected else TEXT_SECONDARY,
            )


class PeriodControl(tk.Frame):
    """Previous / label menu / next period selector."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        value: Any,
        label_fn: Callable[[Any], str],
        menu_fn: Callable[[], list[tuple[str, Any]]],
        step_fn: Callable[[Any, int], Any],
        on_change: Callable[[Any], Any],
        bg: str = BG,
    ) -> None:
        super().__init__(parent, bg=bg)
        self._value = value
        self._label_fn = label_fn
        self._menu_fn = menu_fn
        self._step_fn = step_fn
        self._on_change = on_change
        self._bg = bg

        self.prev_btn = HoverButton(
            self,
            text=ICONS["chevron_left"],
            font=icon_font(9),
            kind="secondary",
            padx=8,
            pady=6,
            command=lambda: self._step(-1),
        )
        self.label_btn = HoverButton(
            self,
            text="",
            kind="secondary",
            size=10,
            padx=12,
            pady=6,
            command=self._popup,
        )
        self.next_btn = HoverButton(
            self,
            text=ICONS["chevron_right"],
            font=icon_font(9),
            kind="secondary",
            padx=8,
            pady=6,
            command=lambda: self._step(1),
        )
        self.prev_btn.pack(side="left")
        self.label_btn.pack(side="left", padx=3)
        self.next_btn.pack(side="left")
        self.refresh()

    @property
    def value(self) -> Any:
        return self._value

    def set_value(self, value: Any) -> None:
        self._value = value
        self.refresh()

    def refresh(self) -> None:
        self.label_btn.configure(text=f"{self._label_fn(self._value)}  ▾")

    def _popup(self) -> None:
        menu = tk.Menu(
            self,
            tearoff=0,
            bg=WHITE,
            fg=TEXT,
            activebackground=PRIMARY_SOFT,
            activeforeground=PRIMARY,
            font=F(10),
            borderwidth=0,
            relief="flat",
        )
        options = self._menu_fn()
        for label, value in options:
            menu.add_command(label=label, command=lambda v=value: self._choose(v))
        try:
            x = self.label_btn.winfo_rootx()
            y = self.label_btn.winfo_rooty() + self.label_btn.winfo_height() + 2
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _choose(self, value: Any) -> None:
        self._value = value
        self.refresh()
        self._on_change(value)

    def _step(self, delta: int) -> None:
        new_value = self._step_fn(self._value, delta)
        if new_value is None:
            return
        self._value = new_value
        self.refresh()
        self._on_change(new_value)


class PlaceholderEntry(tk.Entry):
    """A flat Tk Entry with a muted placeholder value."""

    def __init__(self, parent: tk.Widget, placeholder: str = "", **kwargs: Any) -> None:
        super().__init__(parent, **kwargs)
        self._placeholder = placeholder
        self._showing_placeholder = bool(placeholder)
        if placeholder:
            self.configure(fg=MUTED)
            self.insert(0, placeholder)
            self.bind("<FocusIn>", self._clear_placeholder)
            self.bind("<FocusOut>", self._restore_placeholder)

    def _clear_placeholder(self, _event: tk.Event | None = None) -> None:
        if self._showing_placeholder:
            self.delete(0, "end")
            self.configure(fg=TEXT)
            self._showing_placeholder = False

    def _restore_placeholder(self, _event: tk.Event | None = None) -> None:
        if not super().get().strip() and self._placeholder:
            self.delete(0, "end")
            self.insert(0, self._placeholder)
            self.configure(fg=MUTED)
            self._showing_placeholder = True

    def get_value(self) -> str:
        return "" if self._showing_placeholder else super().get().strip()

    def set_value(self, value: str) -> None:
        self._showing_placeholder = False
        self.delete(0, "end")
        if value:
            self.insert(0, value)
            self.configure(fg=TEXT)
        else:
            self._restore_placeholder()


class EntryBox(tk.Frame):
    """Bordered form input with optional prefix, placeholder and trailing action."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        textvariable: tk.Variable | None = None,
        placeholder: str = "",
        prefix: str | None = None,
        suffix_text: str | None = None,
        suffix_command: Callable[[], Any] | None = None,
        font: tuple | None = None,
        width: int = 22,
        justify: str = "left",
        bg: str = WHITE,
        on_change: Callable[[str], Any] | None = None,
    ) -> None:
        super().__init__(parent, bg=bg, highlightthickness=1, highlightbackground=BORDER, highlightcolor=PRIMARY, bd=0)
        entry_font = font or F(10)
        if prefix:
            tk.Label(self, text=prefix, font=entry_font, fg=TEXT_SECONDARY, bg=bg).pack(side="left", padx=(12, 0), pady=7)
        if placeholder and textvariable is None:
            self.entry: tk.Entry = PlaceholderEntry(
                self,
                placeholder=placeholder,
                font=entry_font,
                width=width,
                justify=justify,
                bg=bg,
                fg=TEXT,
                relief="flat",
                bd=0,
                highlightthickness=0,
                insertbackground=PRIMARY,
            )
        else:
            self.entry = tk.Entry(
                self,
                textvariable=textvariable,
                font=entry_font,
                width=width,
                justify=justify,
                bg=bg,
                fg=TEXT,
                relief="flat",
                bd=0,
                highlightthickness=0,
                insertbackground=PRIMARY,
            )
        self.entry.pack(side="left", fill="both", expand=True, padx=(12 if not prefix else 7, 6), pady=7)
        if suffix_text and suffix_command:
            HoverButton(
                self,
                text=suffix_text,
                kind="ghost",
                size=9,
                bold=False,
                padx=8,
                pady=2,
                command=suffix_command,
                bg=bg,
            ).pack(side="right", padx=(0, 6))
        self.entry.bind("<FocusIn>", lambda _e: self.configure(highlightbackground=PRIMARY))
        self.entry.bind("<FocusOut>", lambda _e: self.configure(highlightbackground=BORDER))
        self._on_change = on_change
        if on_change is not None:
            self.entry.bind("<KeyRelease>", lambda _e: on_change(self.get_value()))
            self.entry.bind("<<Paste>>", lambda _e: self.after(10, lambda: on_change(self.get_value())))

    def get_value(self) -> str:
        if isinstance(self.entry, PlaceholderEntry):
            return self.entry.get_value()
        return str(self.entry.get()).strip()

    def set_value(self, value: str) -> None:
        if isinstance(self.entry, PlaceholderEntry):
            self.entry.set_value(value)
        else:
            self.entry.delete(0, "end")
            if value:
                self.entry.insert(0, value)

    def focus_set(self) -> None:
        self.entry.focus_set()


class SearchBox(tk.Frame):
    """Search input with a magnifying-glass icon and focus border."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        placeholder: str = "Search transactions…",
        width: int = 28,
        on_change: Callable[[str], Any] | None = None,
    ) -> None:
        super().__init__(parent, bg=WHITE, highlightthickness=1, highlightbackground=BORDER, highlightcolor=PRIMARY, bd=0)
        tk.Label(self, text=ICONS["search"], font=icon_font(10), fg=MUTED, bg=WHITE).pack(side="left", padx=(11, 0), pady=6)
        self.entry = PlaceholderEntry(
            self,
            placeholder=placeholder,
            font=F(10),
            width=width,
            bg=WHITE,
            fg=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=0,
            insertbackground=PRIMARY,
        )
        self.entry.pack(side="left", fill="both", expand=True, padx=(7, 10), pady=6)
        self.entry.bind("<FocusIn>", lambda _e: self.configure(highlightbackground=PRIMARY))
        self.entry.bind("<FocusOut>", lambda _e: self.configure(highlightbackground=BORDER))
        if on_change is not None:
            self.entry.bind("<KeyRelease>", lambda _e: on_change(self.get_value()))
            self.entry.bind("<FocusOut>", lambda _e: on_change(self.get_value()), add="+")

    def get_value(self) -> str:
        return self.entry.get_value()

    def set_value(self, value: str) -> None:
        self.entry.set_value(value)


class ScrollFrame(tk.Frame):
    """A vertical scroll area with an auto-hiding scrollbar and mousewheel support."""

    def __init__(self, parent: tk.Widget, *, bg: str = BG) -> None:
        super().__init__(parent, bg=bg)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, takefocus=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview, style="Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self._needs_scroll = False
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.bind("<Enter>", self._bind_wheel)
        self.bind("<Leave>", self._unbind_wheel)
        self.bind("<Destroy>", lambda _e: self._unbind_wheel())

    def _on_inner(self, _event: tk.Event | None = None) -> None:
        self._update()

    def _on_canvas(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._win, width=event.width)
        self._update()

    def _update(self) -> None:
        inner_height = self.inner.winfo_reqheight()
        canvas_height = self.canvas.winfo_height()
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), max(inner_height, canvas_height)))
        needs_scroll = inner_height > canvas_height + 2
        if needs_scroll != self._needs_scroll:
            self._needs_scroll = needs_scroll
            if needs_scroll:
                self.vsb.grid(row=0, column=1, sticky="ns")
            else:
                self.vsb.grid_remove()
                self.canvas.yview_moveto(0)

    def _bind_wheel(self, _event: tk.Event | None = None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _event: tk.Event | None = None) -> None:
        try:
            self.canvas.unbind_all("<MouseWheel>")
        except tk.TclError:
            pass

    def _on_wheel(self, event: tk.Event) -> None:
        if self._needs_scroll:
            steps = int(-event.delta / 120)
            if steps:
                self.canvas.yview_scroll(steps, "units")


class ChartHost(tk.Frame):
    """Hosts a Matplotlib FigureCanvasTkAgg and replaces figures cleanly."""

    def __init__(self, parent: tk.Widget, *, bg: str = SURFACE) -> None:
        super().__init__(parent, bg=bg)
        self.canvas: FigureCanvasTkAgg | None = None
        self.figure: Figure | None = None

    def show(self, figure: Figure) -> None:
        self.clear()
        self.figure = figure
        self.canvas = FigureCanvasTkAgg(figure, master=self)
        widget = self.canvas.get_tk_widget()
        widget.configure(bg=self["bg"], highlightthickness=0, bd=0, takefocus=0)
        widget.pack(fill="both", expand=True)
        self.canvas.draw_idle()

    def clear(self) -> None:
        if self.canvas is not None:
            self.canvas.get_tk_widget().destroy()
            self.canvas = None
        self.figure = None


class KpiCard(Card):
    """Dashboard KPI card with an icon tile and a delta line."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        title: str,
        glyph: str,
        color: str,
        soft: str,
        height: int = 116,
    ) -> None:
        super().__init__(parent, height=height, padding=16, radius=13)
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(2, weight=1)
        tk.Label(self.body, text=title.upper(), font=F(8, "bold"), fg=MUTED, bg=SURFACE, anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        self.value_lbl = tk.Label(self.body, text="$0.00", font=F(20, "bold"), fg=TEXT, bg=SURFACE, anchor="w")
        self.value_lbl.grid(row=1, column=0, sticky="w", pady=(4, 0))
        delta_row = tk.Frame(self.body, bg=SURFACE)
        delta_row.grid(row=2, column=0, sticky="sw")
        self.delta_lbl = tk.Label(delta_row, text="", font=F(9, "bold"), fg=MUTED, bg=SURFACE)
        self.delta_lbl.pack(side="left")
        self.suffix_lbl = tk.Label(delta_row, text="", font=F(9), fg=MUTED, bg=SURFACE)
        self.suffix_lbl.pack(side="left")
        badge = IconBadge(self.body, size=42, fill=soft, glyph=glyph, fg=color, use_icon_font=True)
        badge.grid(row=0, column=1, rowspan=3, sticky="ne")

    def set(self, value: str, delta: str = "", suffix: str = "", tone: str = "neutral") -> None:
        self.value_lbl.configure(text=value)
        color = {"good": GREEN, "bad": RED, "warn": AMBER, "neutral": MUTED}.get(tone, MUTED)
        self.delta_lbl.configure(text=delta, fg=color)
        self.suffix_lbl.configure(text=suffix)


class StatCard(Card):
    """Compact metric card used on the reports page."""

    def __init__(self, parent: tk.Widget, *, accent: str = PRIMARY, height: int = 92) -> None:
        super().__init__(parent, height=height, padding=14, radius=12)
        header = tk.Frame(self.body, bg=SURFACE)
        header.pack(fill="x")
        tk.Frame(header, bg=accent, width=4, height=15).pack(side="left", padx=(0, 8))
        self.title_lbl = tk.Label(header, text="", font=F(8, "bold"), fg=TEXT_SECONDARY, bg=SURFACE, anchor="w")
        self.title_lbl.pack(side="left")
        self.value_lbl = tk.Label(self.body, text="$0.00", font=F(18, "bold"), fg=TEXT, bg=SURFACE, anchor="w")
        self.value_lbl.pack(fill="x", pady=(7, 0))
        self.sub_lbl = tk.Label(self.body, text="", font=F(8.5), fg=MUTED, bg=SURFACE, anchor="w")
        self.sub_lbl.pack(fill="x", pady=(2, 0))

    def set(self, title: str, value: str, sub: str = "") -> None:
        self.title_lbl.configure(text=title.upper())
        self.value_lbl.configure(text=value)
        self.sub_lbl.configure(text=sub)


class CategoryBadge(tk.Frame):
    """Small coloured monogram badge used beside category names."""

    def __init__(self, parent: tk.Widget, color: str, name: str, size: int = 28) -> None:
        super().__init__(parent, bg=parent.cget("bg"))
        self.badge = IconBadge(
            self,
            size=size,
            fill=color,
            glyph=initials_for(name),
            fg=WHITE,
            use_icon_font=False,
            radius=max(6, size // 3),
            initial_font=11 if size < 32 else 13,
        )
        self.badge.pack()

    def set(self, color: str, name: str) -> None:
        self.badge.set(color, initials_for(name), WHITE)


def clear_children(container: tk.Widget) -> None:
    for child in container.winfo_children():
        child.destroy()


def configure_tree_style(tree: ttk.Treeview, *, rowheight: int = 37) -> None:
    """Apply standard row tags (striping + income/expense foreground).

    Row height is configured on the ttk style (``Treeview`` or
    ``Compact.Treeview``) because Treeview does not accept ``rowheight``
    as a per-widget configure option.
    """
    tree.tag_configure("even", background=WHITE)
    tree.tag_configure("odd", background="#FBFCFE")
    tree.tag_configure("income", foreground="#047857")
    tree.tag_configure("expense", foreground=TEXT)
    tree.tag_configure("loss", foreground=RED)

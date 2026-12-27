"""Matplotlib chart builders for PennyWise (returned as backend-agnostic Figures)."""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import matplotlib
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator
import numpy as np
import pandas as pd

from .formatting import compact_money, format_money

# Chart palette
WHITE = "#FFFFFF"
INK = "#0F172A"
MUTED = "#64748B"
TEXT_SECONDARY = "#475569"
GRID = "#E8EDF5"
GRID_STRONG = "#CBD5E1"
BORDER = "#E6EAF2"
INCOME = "#10B981"
INCOME_DARK = "#047857"
EXPENSE = "#F43F5E"
EXPENSE_DARK = "#BE123C"
PRIMARY = "#4F46E5"
PRIMARY_LIGHT = "#C7D2FE"
AMBER = "#D97706"
OTHER_COLOR = "#94A3B8"

matplotlib.rcParams.update(
    {
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "font.size": 9,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.unicode_minus": False,
    }
)


def new_figure(width: float = 6.2, height: float = 3.3, figsize: tuple[float, float] | None = None) -> Figure:
    """Create a white, constrained-layout figure without touching pyplot state."""
    if figsize is not None:
        width, height = figsize
    fig = Figure(figsize=(width, height), dpi=100, facecolor=WHITE, layout="constrained")
    engine = fig.get_layout_engine()
    if engine is not None:
        engine.set(w_pad=0.08, h_pad=0.08, wspace=0.05, hspace=0.05)
    return fig


def empty_figure(
    message: str = "No data to show yet",
    hint: str = "Add transactions and this chart will come to life.",
    width: float = 6.0,
    height: float = 3.0,
) -> Figure:
    """A calm empty-state figure used whenever a chart has no data."""
    fig = new_figure(width, height)
    ax = fig.add_subplot(111)
    ax.set_axis_off()
    ax.text(0.5, 0.55, message, ha="center", va="center", fontsize=10.5, color=TEXT_SECONDARY, fontweight="bold", transform=ax.transAxes)
    ax.text(0.5, 0.43, hint, ha="center", va="center", fontsize=8.7, color=MUTED, transform=ax.transAxes)
    return fig


def _clean_axes(ax, grid_axis: str = "y", keep_bottom: bool = True) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_visible(keep_bottom)
    if keep_bottom:
        ax.spines["bottom"].set_color(GRID_STRONG)
        ax.spines["bottom"].set_linewidth(1.0)
    ax.tick_params(axis="both", which="both", length=0, labelsize=8.5, colors=MUTED, pad=6)
    if grid_axis:
        ax.grid(axis=grid_axis, color=GRID, linewidth=0.9, linestyle=(0, (3, 3)), zorder=0)
        ax.set_axisbelow(True)


def prepare_chart_slices(breakdown_df: pd.DataFrame, max_slices: int = 5) -> list[dict]:
    """Take the largest categories and roll the rest into a single ``Other`` slice."""
    if breakdown_df is None or breakdown_df.empty:
        return []
    rows = [
        {
            "name": str(row.category),
            "total": float(row.total),
            "share": float(row.share_pct),
            "color": str(row.color),
        }
        for row in breakdown_df.itertuples(index=False)
        if float(row.total) > 0
    ]
    if len(rows) <= max_slices:
        return rows
    top = rows[:max_slices]
    rest = rows[max_slices:]
    rest_total = sum(item["total"] for item in rest)
    grand_total = sum(item["total"] for item in rows)
    top.append(
        {
            "name": f"Other ({len(rest)})",
            "total": rest_total,
            "share": round(rest_total / grand_total * 100.0, 1) if grand_total > 0 else 0.0,
            "color": OTHER_COLOR,
        }
    )
    return top


def cashflow_figure(cashflow_df: pd.DataFrame, symbol: str = "$", show_labels: bool = True) -> Figure:
    """Grouped bars comparing income and expenses across months."""
    if cashflow_df is None or cashflow_df.empty:
        return empty_figure("No cash flow to show yet", "Income and expenses will appear here.")
    income = cashflow_df["income"].to_numpy(dtype=float)
    expenses = cashflow_df["expenses"].to_numpy(dtype=float)
    if float(income.sum() + expenses.sum()) <= 0:
        return empty_figure("No cash flow to show yet", "Income and expenses will appear here.")

    fig = new_figure()
    grid = fig.add_gridspec(2, 1, height_ratios=[0.15, 1.0], hspace=0.02)
    legend_ax = fig.add_subplot(grid[0, 0])
    ax = fig.add_subplot(grid[1, 0])
    legend_ax.set_axis_off()
    legend_ax.legend(
        handles=[
            Patch(facecolor=INCOME, label="Income"),
            Patch(facecolor=EXPENSE, label="Expenses"),
        ],
        loc="center",
        ncol=2,
        frameon=False,
        fontsize=8.6,
        handlelength=0.9,
        handleheight=0.9,
        handletextpad=0.45,
        columnspacing=1.4,
    )
    x = np.arange(len(cashflow_df))
    width = 0.34
    ax.bar(x - width / 2 - 0.015, income, width=width, color=INCOME, zorder=3)
    ax.bar(x + width / 2 + 0.015, expenses, width=width, color=EXPENSE, zorder=3)

    top = max(float(income.max()), float(expenses.max()), 1.0)
    ax.set_ylim(0, top * 1.25)
    ax.set_xticks(x)
    ax.set_xticklabels(cashflow_df["label"].tolist(), fontsize=9, color=TEXT_SECONDARY)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _pos: compact_money(value, symbol)))
    _clean_axes(ax, grid_axis="y")
    ax.margins(x=0.04)

    if show_labels:
        for idx, value in enumerate(income):
            if value > 0:
                ax.annotate(
                    compact_money(value, symbol),
                    (x[idx] - width / 2 - 0.015, value),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7.8,
                    color=INCOME_DARK,
                    fontweight="bold",
                )
        for idx, value in enumerate(expenses):
            if value > 0:
                ax.annotate(
                    compact_money(value, symbol),
                    (x[idx] + width / 2 + 0.015, value),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7.8,
                    color=EXPENSE_DARK,
                    fontweight="bold",
                )
    return fig


def _donut_autopct(threshold: float = 7.5):
    def inner(pct: float) -> str:
        return f"{pct:.0f}%" if pct >= threshold else ""

    return inner


def category_donut_figure(
    breakdown_df: pd.DataFrame,
    symbol: str = "$",
    max_slices: int = 5,
) -> Figure:
    """Donut chart with a neatly aligned legend showing amounts and shares."""
    slices = prepare_chart_slices(breakdown_df, max_slices=max_slices)
    if not slices:
        return empty_figure(
            "No spending recorded",
            "Expense categories will appear here once you add spending.",
        )

    total = sum(item["total"] for item in slices)
    fig = new_figure(figsize=(5.4, 3.25))
    grid = fig.add_gridspec(1, 2, width_ratios=[0.95, 1.15])
    ax = fig.add_subplot(grid[0, 0])
    legend_ax = fig.add_subplot(grid[0, 1])

    ax.pie(
        [item["total"] for item in slices],
        colors=[item["color"] for item in slices],
        startangle=90,
        counterclock=False,
        radius=1.0,
        wedgeprops={"width": 0.33, "edgecolor": WHITE, "linewidth": 2.0},
        autopct=_donut_autopct(7.5),
        pctdistance=0.835,
        textprops={"color": WHITE, "fontsize": 7.6, "fontweight": "bold"},
        normalize=True,
    )
    ax.text(0.0, 0.10, format_money(total, symbol, decimals=0), ha="center", va="center", fontsize=14.5, fontweight="bold", color=INK)
    ax.text(0.0, -0.19, "total spent", ha="center", va="center", fontsize=8.2, color=MUTED)
    ax.set_aspect("equal")
    ax.set_axis_off()

    legend_ax.set_axis_off()
    legend_ax.set_xlim(0, 1)
    count = len(slices)
    legend_ax.set_ylim(0, count)
    for index, item in enumerate(slices):
        center_y = count - index - 0.5
        legend_ax.plot(
            [0.04],
            [center_y],
            marker="o",
            markersize=7.2,
            color=item["color"],
            transform=legend_ax.transData,
            clip_on=False,
        )
        legend_ax.text(
            0.11,
            center_y + 0.19,
            item["name"],
            transform=legend_ax.transData,
            fontsize=8.8,
            color=INK,
            fontweight="bold",
            va="center",
        )
        legend_ax.text(
            0.11,
            center_y - 0.28,
            f"{format_money(item['total'], symbol, decimals=0)}  ·  {item['share']:.1f}%",
            transform=legend_ax.transData,
            fontsize=7.9,
            color=MUTED,
            va="center",
        )
    return fig


def category_hbar_figure(
    breakdown_df: pd.DataFrame,
    symbol: str = "$",
    max_slices: int = 6,
) -> Figure:
    """Horizontal bars ranking spending categories."""
    slices = prepare_chart_slices(breakdown_df, max_slices=max_slices)
    if not slices:
        return empty_figure("No spending recorded", "Expense categories will appear here once you add spending.")

    fig = new_figure(figsize=(5.8, 3.25))
    ax = fig.add_subplot(111)
    names = [item["name"] for item in slices]
    values = np.array([item["total"] for item in slices], dtype=float)
    colors = [item["color"] for item in slices]
    y = np.arange(len(slices))

    ax.barh(y, values, color=colors, height=0.56, zorder=3)
    ax.invert_yaxis()
    top_value = max(float(values.max()), 1.0)
    ax.set_xlim(0, top_value * 1.44)
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=8.6, color=INK)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _pos: compact_money(value, symbol)))
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.tick_params(axis="x", length=0, pad=5, labelsize=8.0, colors=MUTED)
    ax.grid(axis="x", color=GRID, linewidth=0.9, linestyle=(0, (3, 3)), zorder=0)
    ax.set_axisbelow(True)

    for index, item in enumerate(slices):
        label = f"{compact_money(item['total'], symbol)}  ·  {item['share']:.1f}%"
        ax.annotate(
            label,
            (values[index], y[index]),
            xytext=(6, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8.0,
            color=TEXT_SECONDARY,
        )
    return fig


def daily_spending_figure(daily_df: pd.DataFrame, symbol: str = "$") -> Figure:
    """Area chart of daily expenses across one month, with the peak annotated."""
    if daily_df is None or daily_df.empty:
        return empty_figure("No spending recorded", "Add an expense to see your daily spending trend.")
    amounts = daily_df["amount"].to_numpy(dtype=float)
    if float(amounts.sum()) <= 0:
        return empty_figure("No spending recorded", "Add an expense to see your daily spending trend.")

    count = len(daily_df)
    x = np.arange(count)
    fig = new_figure(figsize=(5.9, 3.25))
    ax = fig.add_subplot(111)

    ax.fill_between(x, 0, amounts, color=PRIMARY_LIGHT, alpha=0.55, linewidth=0, zorder=2)
    ax.plot(x, amounts, color=PRIMARY, linewidth=2.2, zorder=3, solid_capstyle="round", solid_joinstyle="round")

    peak_idx = int(np.argmax(amounts))
    peak_value = float(amounts[peak_idx])
    top = max(peak_value * 1.36, 1.0)
    ax.set_ylim(0, top)
    ax.scatter([peak_idx], [peak_value], s=36, facecolor=WHITE, edgecolor=PRIMARY, linewidth=2.0, zorder=4)
    near_right = peak_idx > count * 0.72
    offset = (-10, 12) if near_right else (10, 12)
    ax.annotate(
        f"Peak {format_money(peak_value, symbol, decimals=0)}",
        (peak_idx, peak_value),
        xytext=offset,
        textcoords="offset points",
        ha="right" if near_right else "left",
        va="bottom",
        fontsize=8.0,
        color=INK,
        fontweight="bold",
        bbox={"boxstyle": "round,pad=0.32", "fc": WHITE, "ec": BORDER, "lw": 0.8},
        arrowprops={"arrowstyle": "-", "color": OTHER_COLOR, "lw": 0.8, "shrinkA": 0, "shrinkB": 4},
        zorder=5,
    )

    if count <= 1:
        ticks = [0]
    elif count <= 12:
        ticks = list(range(count))
    else:
        ticks = sorted({0, count // 5, 2 * count // 5, 3 * count // 5, 4 * count // 5, count - 1})
    days = [str(pd.Timestamp(daily_df["date"].iloc[position]).day) for position in ticks]
    ax.set_xticks(ticks)
    ax.set_xticklabels(days, fontsize=8.5)
    if count <= 1:
        ax.set_xlim(-0.5, 0.5)
    else:
        ax.set_xlim(-0.4, count - 0.6)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _pos: compact_money(value, symbol)))
    _clean_axes(ax, grid_axis="y")
    return fig


def yearly_cashflow_figure(
    overview_df: pd.DataFrame,
    symbol: str = "$",
    year: int | None = None,
) -> Figure:
    """Monthly income/expense bars plus a net-savings line for a calendar year."""
    if overview_df is None or overview_df.empty:
        return empty_figure("No data for this year", "Income, expenses and savings will appear here.")
    frame = overview_df.copy()
    if year is not None:
        today = date.today()
        if year > today.year:
            return empty_figure("No data for this year yet", "This year has not started. Pick an earlier year to explore.")
        if year == today.year:
            months = frame["month"].astype(str).str[-2:].astype(int)
            frame = frame.loc[months <= today.month]

    if frame.empty or float(frame["income"].sum() + frame["expenses"].sum()) <= 0:
        return empty_figure("No data for this year", "Income, expenses and savings will appear here.")

    # Trim months with no activity at either end of the year so the chart
    # focuses on the months that actually have data.
    active = (frame["income"] + frame["expenses"]) > 0
    if active.any():
        positions = np.flatnonzero(active.to_numpy())
        frame = frame.iloc[positions[0] : positions[-1] + 1]

    income = frame["income"].to_numpy(dtype=float)
    expenses = frame["expenses"].to_numpy(dtype=float)
    savings = frame["savings"].to_numpy(dtype=float)
    x = np.arange(len(frame))
    width = 0.36

    fig = new_figure(figsize=(6.0, 3.25))
    grid = fig.add_gridspec(2, 1, height_ratios=[0.15, 1.0], hspace=0.02)
    legend_ax = fig.add_subplot(grid[0, 0])
    ax = fig.add_subplot(grid[1, 0])
    legend_ax.set_axis_off()
    legend_ax.legend(
        handles=[
            Patch(facecolor=INCOME, label="Income"),
            Patch(facecolor=EXPENSE, label="Expenses"),
            Line2D([0], [0], color=AMBER, lw=2.0, marker="o", markerfacecolor=WHITE, markeredgewidth=1.4, label="Net savings"),
        ],
        loc="center",
        ncol=3,
        frameon=False,
        fontsize=8.4,
        handlelength=0.9,
        handleheight=0.9,
        handletextpad=0.4,
        columnspacing=1.2,
    )
    ax.bar(x - width / 2 - 0.01, income, width=width, color=INCOME, zorder=3)
    ax.bar(x + width / 2 + 0.01, expenses, width=width, color=EXPENSE, zorder=3)
    ax.axhline(0, color=GRID_STRONG, linewidth=1.0, zorder=2)
    ax.plot(
        x,
        savings,
        color=AMBER,
        linewidth=2.0,
        marker="o",
        markersize=4.4,
        markerfacecolor=WHITE,
        markeredgewidth=1.6,
        zorder=5,
    )

    min_value = min(0.0, float(savings.min()))
    max_value = max(float(income.max()), float(expenses.max()), float(savings.max()), 1.0)
    span = max_value - min_value
    bottom = min_value - (span * 0.08 if min_value < 0 else 0.0)
    ax.set_ylim(bottom, max_value + span * 0.24)
    ax.set_xticks(x)
    ax.set_xticklabels(frame["label"].tolist(), fontsize=8.6, color=TEXT_SECONDARY)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=3))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _pos: compact_money(value, symbol)))
    _clean_axes(ax, grid_axis="y")
    ax.margins(x=0.035)
    return fig


def monthly_report_figures(report: dict, symbol: str = "$") -> dict[str, Figure]:
    """Charts shown on the monthly report page and embedded in HTML exports."""
    return {
        "daily": daily_spending_figure(report["daily"], symbol),
        "categories": category_hbar_figure(report["categories"], symbol, max_slices=5),
    }


def yearly_report_figures(report: dict, symbol: str = "$") -> dict[str, Figure]:
    """Charts shown on the yearly report page and embedded in HTML exports."""
    return {
        "cashflow": yearly_cashflow_figure(report["months"], symbol, year=report["year"]),
        "categories": category_hbar_figure(report["categories"], symbol, max_slices=5),
    }


def figure_to_png_bytes(fig: Figure, dpi: int = 130) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=dpi, facecolor=fig.get_facecolor(), edgecolor="none")
    buffer.seek(0)
    return buffer.read()


def save_figure_png(fig: Figure, path: str | Path, dpi: int = 160) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target, format="png", dpi=dpi, facecolor=fig.get_facecolor(), edgecolor="none")
    return target

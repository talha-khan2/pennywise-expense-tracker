"""Pandas-powered calculations behind PennyWise's dashboards and reports."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Iterable, Sequence

import pandas as pd

from .dates import format_month, last_n_months, month_bounds, parse_month, shift_month
from .models import Budget, Category, Transaction

TX_COLUMNS = ["id", "date", "type", "category", "amount", "description", "method"]
CATEGORY_BREAKDOWN_COLUMNS = ["category", "total", "count", "share_pct", "color"]
BUDGET_PROGRESS_COLUMNS = ["category", "color", "budget", "spent", "remaining", "pct_used", "status"]
UNBUDGETED_COLUMNS = ["category", "color", "spent"]
DEFAULT_CATEGORY_COLOR = "#64748B"


def empty_transactions_df() -> pd.DataFrame:
    """Return an empty transactions DataFrame with stable dtypes."""
    return pd.DataFrame(
        {
            "id": pd.Series(dtype="object"),
            "date": pd.Series(dtype="datetime64[ns]"),
            "type": pd.Series(dtype="object"),
            "category": pd.Series(dtype="object"),
            "amount": pd.Series(dtype="float64"),
            "description": pd.Series(dtype="object"),
            "method": pd.Series(dtype="object"),
        }
    )


def transactions_df(transactions: Iterable[Transaction]) -> pd.DataFrame:
    """Convert transaction objects into a sorted, typed DataFrame."""
    records = [
        {
            "id": tx.id,
            "date": tx.date,
            "type": tx.type,
            "category": tx.category,
            "amount": float(tx.amount),
            "description": tx.description,
            "method": tx.method,
        }
        for tx in transactions
    ]
    if not records:
        return empty_transactions_df()
    df = pd.DataFrame(records, columns=TX_COLUMNS)
    df["date"] = pd.to_datetime(df["date"])
    df["amount"] = pd.to_numeric(df["amount"]).astype(float)
    return df.sort_values(["date", "id"], kind="mergesort", ignore_index=True)


def _normalize_bounds(start: date | None, end: date | None) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    start_ts = pd.Timestamp(start) if start is not None else None
    end_ts = pd.Timestamp(end) if end is not None else None
    return start_ts, end_ts


def slice_period(df: pd.DataFrame, start: date | None = None, end: date | None = None) -> pd.DataFrame:
    """Return rows whose date falls inside the inclusive range."""
    if df.empty:
        return df.copy()
    start_ts, end_ts = _normalize_bounds(start, end)
    mask = pd.Series(True, index=df.index)
    if start_ts is not None:
        mask &= df["date"] >= start_ts
    if end_ts is not None:
        mask &= df["date"] <= end_ts
    return df.loc[mask].copy()


def slice_month(df: pd.DataFrame, month: str) -> pd.DataFrame:
    start, end = month_bounds(month)
    return slice_period(df, start, end)


def summarize(df: pd.DataFrame) -> dict[str, float | int]:
    """Total income, expenses, savings and savings rate for a transaction frame."""
    if df.empty:
        return {
            "income": 0.0,
            "expenses": 0.0,
            "savings": 0.0,
            "savings_rate": 0.0,
            "count": 0,
            "income_count": 0,
            "expense_count": 0,
        }
    income = float(df.loc[df["type"].eq("income"), "amount"].sum())
    expenses = float(df.loc[df["type"].eq("expense"), "amount"].sum())
    savings = income - expenses
    rate = (savings / income * 100.0) if income > 0 else 0.0
    return {
        "income": round(income, 2),
        "expenses": round(expenses, 2),
        "savings": round(savings, 2),
        "savings_rate": round(rate, 1),
        "count": int(len(df)),
        "income_count": int(df["type"].eq("income").sum()),
        "expense_count": int(df["type"].eq("expense").sum()),
    }


def summarize_month(df: pd.DataFrame, month: str) -> dict[str, float | int]:
    return summarize(slice_month(df, month))


def summarize_year(df: pd.DataFrame, year: int) -> dict[str, float | int]:
    return summarize(slice_period(df, date(year, 1, 1), date(year, 12, 31)))


def compare_summaries(current: dict, previous: dict) -> dict[str, float | None]:
    """Percentage changes and savings-rate point change between two periods."""

    def pct(cur: float, prev: float) -> float | None:
        if abs(prev) < 0.005:
            return None
        return round((cur - prev) / abs(prev) * 100.0, 1)

    return {
        "has_previous": bool(previous.get("count", 0)),
        "income_pct": pct(float(current["income"]), float(previous["income"])),
        "expenses_pct": pct(float(current["expenses"]), float(previous["expenses"])),
        "savings_pct": pct(float(current["savings"]), float(previous["savings"])),
        "rate_delta": round(float(current["savings_rate"]) - float(previous["savings_rate"]), 1),
    }


def monthly_cashflow(df: pd.DataFrame, end_month: str, count: int = 6) -> pd.DataFrame:
    """Income, expenses and savings for the ``count`` months ending at ``end_month``."""
    rows = []
    for month in last_n_months(end_month, count):
        summary = summarize_month(df, month)
        start, _ = month_bounds(month)
        rows.append(
            {
                "month": month,
                "label": calendar.month_abbr[start.month],
                "income": summary["income"],
                "expenses": summary["expenses"],
                "savings": summary["savings"],
            }
        )
    return pd.DataFrame(rows, columns=["month", "label", "income", "expenses", "savings"])


def yearly_overview(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """Twelve rows (January-December) summarising one calendar year."""
    rows = []
    for month_number in range(1, 13):
        month = f"{int(year):04d}-{month_number:02d}"
        summary = summarize_month(df, month)
        rows.append(
            {
                "month": month,
                "label": calendar.month_abbr[month_number],
                "income": summary["income"],
                "expenses": summary["expenses"],
                "savings": summary["savings"],
                "savings_rate": summary["savings_rate"],
                "count": summary["count"],
            }
        )
    return pd.DataFrame(
        rows,
        columns=["month", "label", "income", "expenses", "savings", "savings_rate", "count"],
    )


def category_color_map(categories: Sequence[Category] | None) -> dict[str, str]:
    if not categories:
        return {}
    return {category.name: category.color for category in categories}


def category_breakdown(
    df: pd.DataFrame,
    tx_type: str = "expense",
    start: date | None = None,
    end: date | None = None,
    categories: Sequence[Category] | None = None,
) -> pd.DataFrame:
    """Totals grouped by category for one transaction type, largest first."""
    subset = slice_period(df, start, end)
    subset = subset.loc[subset["type"].eq(tx_type)]
    if subset.empty:
        return pd.DataFrame(columns=CATEGORY_BREAKDOWN_COLUMNS)

    grouped = (
        subset.groupby("category", as_index=False)
        .agg(total=("amount", "sum"), count=("amount", "size"))
        .sort_values(["total", "category"], ascending=[False, True], kind="mergesort")
        .reset_index(drop=True)
    )
    grand_total = float(grouped["total"].sum())
    grouped["total"] = grouped["total"].astype(float).round(2)
    grouped["count"] = grouped["count"].astype(int)
    grouped["share_pct"] = (
        (grouped["total"] / grand_total * 100.0).round(1) if grand_total > 0 else 0.0
    )
    colors = category_color_map(categories)
    grouped["color"] = [
        colors.get(name, DEFAULT_CATEGORY_COLOR) for name in grouped["category"]
    ]
    return grouped[CATEGORY_BREAKDOWN_COLUMNS]


def budget_status(pct_used: float) -> str:
    """Classify budget usage as On track, Near limit, At limit or Over budget."""
    if pct_used > 100.0 + 1e-9:
        return "Over budget"
    if pct_used >= 99.995:
        return "At limit"
    if pct_used >= 80.0:
        return "Near limit"
    return "On track"


def budget_progress(
    df: pd.DataFrame,
    budgets: Iterable[Budget],
    month: str,
    categories: Sequence[Category] | None = None,
) -> pd.DataFrame:
    """Compare each category budget for ``month`` against actual spending."""
    month_budgets = [budget for budget in budgets if budget.month == month]
    if not month_budgets:
        return pd.DataFrame(columns=BUDGET_PROGRESS_COLUMNS)

    month_df = slice_month(df, month)
    spent_series = (
        month_df.loc[month_df["type"].eq("expense")]
        .groupby("category")["amount"]
        .sum()
        .to_dict()
    )
    colors = category_color_map(categories)
    order = {category.name: index for index, category in enumerate(categories or [])}
    rows = []
    for budget in month_budgets:
        spent = round(float(spent_series.get(budget.category, 0.0)), 2)
        limit = float(budget.amount)
        pct_used = (spent / limit * 100.0) if limit > 0 else 0.0
        rows.append(
            {
                "category": budget.category,
                "color": colors.get(budget.category, DEFAULT_CATEGORY_COLOR),
                "budget": round(limit, 2),
                "spent": spent,
                "remaining": round(limit - spent, 2),
                "pct_used": round(pct_used, 1),
                "status": budget_status(pct_used),
            }
        )
    result = pd.DataFrame(rows, columns=BUDGET_PROGRESS_COLUMNS)
    result["_order"] = [order.get(name, 10_000) for name in result["category"]]
    result = result.sort_values(
        ["pct_used", "_order", "category"], ascending=[False, True, True], kind="mergesort"
    ).drop(columns="_order")
    return result.reset_index(drop=True)


def unbudgeted_spending(
    df: pd.DataFrame,
    budgets: Iterable[Budget],
    month: str,
    categories: Sequence[Category] | None = None,
) -> pd.DataFrame:
    """Expense categories with spending in ``month`` but no budget set."""
    budgeted = {budget.category for budget in budgets if budget.month == month}
    month_df = slice_month(df, month)
    expenses = month_df.loc[month_df["type"].eq("expense")]
    if expenses.empty:
        return pd.DataFrame(columns=UNBUDGETED_COLUMNS)
    grouped = (
        expenses.loc[~expenses["category"].isin(budgeted)]
        .groupby("category", as_index=False)["amount"]
        .sum()
        .rename(columns={"amount": "spent"})
    )
    if grouped.empty:
        return pd.DataFrame(columns=UNBUDGETED_COLUMNS)
    colors = category_color_map(categories)
    grouped["color"] = [colors.get(name, DEFAULT_CATEGORY_COLOR) for name in grouped["category"]]
    grouped["spent"] = grouped["spent"].astype(float).round(2)
    grouped = grouped.sort_values(["spent", "category"], ascending=[False, True], kind="mergesort")
    return grouped[UNBUDGETED_COLUMNS].reset_index(drop=True)


def daily_spending(
    df: pd.DataFrame,
    month: str,
    through: date | None = None,
) -> pd.DataFrame:
    """Daily expense totals for every visible day of ``month``.

    When ``through`` is supplied and falls before the month ends, days after it
    are omitted. That keeps the current month's chart from dropping to zero for
    days that have not happened yet.
    """
    start, end = month_bounds(month)
    visible_end = end if through is None else min(end, through)
    if visible_end < start:
        return pd.DataFrame({"date": pd.Series(dtype="datetime64[ns]"), "amount": pd.Series(dtype="float64")})

    days = pd.date_range(start, visible_end, freq="D")
    expenses = slice_period(df, start, visible_end)
    expenses = expenses.loc[expenses["type"].eq("expense")]
    if expenses.empty:
        totals = pd.Series(0.0, index=days)
    else:
        by_day = expenses.groupby(expenses["date"].dt.normalize())["amount"].sum()
        totals = by_day.reindex(days, fill_value=0.0).astype(float)
    return pd.DataFrame({"date": days, "amount": totals.to_numpy()})


def filter_transactions(
    df: pd.DataFrame,
    search: str = "",
    tx_type: str = "all",
    category: str = "all",
    month: str = "all",
) -> pd.DataFrame:
    """Apply the transaction page's search and filters, newest first."""
    if df.empty:
        return df.copy()
    mask = pd.Series(True, index=df.index)
    clean_type = (tx_type or "all").strip().lower()
    if clean_type in ("income", "expense"):
        mask &= df["type"].eq(clean_type)
    if category and category != "all":
        mask &= df["category"].eq(category)
    if month and month != "all":
        start, end = month_bounds(month)
        mask &= (df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))
    query = (search or "").strip().lower()
    if query:
        fields = ("description", "category", "method")
        text_mask = pd.Series(False, index=df.index)
        for field in fields:
            text_mask |= df[field].astype("object").fillna("").astype(str).str.lower().str.contains(
                query, regex=False
            )
        amount_mask = df["amount"].astype(str).str.contains(query, regex=False)
        mask &= text_mask | amount_mask
    result = df.loc[mask]
    return result.sort_values("date", ascending=False, kind="mergesort").reset_index(drop=True)


def largest_expense(df: pd.DataFrame) -> dict | None:
    """Return the single largest expense in ``df`` (or ``None``)."""
    expenses = df.loc[df["type"].eq("expense")]
    if expenses.empty:
        return None
    row = expenses.loc[expenses["amount"].idxmax()]
    return {
        "id": row["id"],
        "date": row["date"].date() if hasattr(row["date"], "date") else row["date"],
        "category": row["category"],
        "amount": float(row["amount"]),
        "description": row["description"],
    }


def month_list(months: Iterable[str]) -> list[str]:
    """Return valid unique month keys sorted newest first."""
    valid = {parse_month(month).strftime("%Y-%m") for month in months}
    return sorted(valid, reverse=True)

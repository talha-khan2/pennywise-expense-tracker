"""Monthly and yearly report builders plus CSV/HTML/transaction exports."""

from __future__ import annotations

import base64
import calendar
import html
import io
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from . import analytics
from .charts import figure_to_png_bytes
from .dates import (
    MONTH_NAMES,
    days_in_month,
    format_month,
    month_bounds,
    shift_month,
    today_month,
)
from .formatting import format_money, format_percent
from .manager import FinanceManager
from .storage import StorageError

INSIGHT_COLORS = {
    "green": "#10B981",
    "red": "#F43F5E",
    "amber": "#F59E0B",
    "primary": "#4F46E5",
}


def _insight(text: str, tone: str = "primary") -> dict[str, str]:
    return {"text": text, "tone": tone}


def _month_label(month: str) -> str:
    return format_month(month)


def _monthly_insights(
    month: str,
    summary: dict[str, Any],
    previous: dict[str, Any],
    categories: pd.DataFrame,
    budgets: pd.DataFrame,
    budget_total: float,
    budget_spent: float,
    unbudgeted_total: float,
    largest: dict[str, Any] | None,
    symbol: str,
) -> list[dict[str, str]]:
    period = _month_label(month)
    prev_period = _month_label(shift_month(month, -1))
    insights: list[dict[str, str]] = []

    if summary["count"] == 0:
        return [
            _insight(
                f"No transactions have been recorded for {period} yet. Add income and expenses to bring this report to life.",
                "primary",
            )
        ]

    income = float(summary["income"])
    expenses = float(summary["expenses"])
    savings = float(summary["savings"])
    if income > 0:
        if savings >= 0:
            text = (
                f"You kept {format_money(savings, symbol)} of your {format_money(income, symbol)} income "
                f"in {period} — a savings rate of {summary['savings_rate']:.1f}%."
            )
            if previous.get("count", 0) and float(previous.get("income", 0)) > 0:
                delta = savings - float(previous["savings"])
                if abs(delta) >= 0.01:
                    direction = "more" if delta > 0 else "less"
                    text += f" That's {format_money(abs(delta), symbol)} {direction} than {prev_period}."
            insights.append(_insight(text, "green" if savings > 0 else "primary"))
        else:
            insights.append(
                _insight(
                    f"Expenses exceeded income by {format_money(abs(savings), symbol)} in {period}. "
                    f"Income was {format_money(income, symbol)} and spending was {format_money(expenses, symbol)}.",
                    "red",
                )
            )
    else:
        insights.append(
            _insight(
                f"You recorded {format_money(expenses, symbol)} of spending in {period} with no income recorded.",
                "amber",
            )
        )

    if not categories.empty:
        top = categories.iloc[0]
        insights.append(
            _insight(
                f"{top['category']} was your largest spending category at "
                f"{format_money(float(top['total']), symbol)} ({float(top['share_pct']):.1f}% of spending).",
                "primary",
            )
        )

    if budget_total > 0:
        pct = budget_spent / budget_total * 100.0
        remaining = budget_total - budget_spent
        if pct > 100.0 + 1e-9:
            text = (
                f"Spending in budgeted categories is {format_money(abs(remaining), symbol)} over your "
                f"{format_money(budget_total, symbol)} budget."
            )
            tone = "red"
        elif pct >= 80.0:
            text = (
                f"You've used {pct:.0f}% of your {format_money(budget_total, symbol)} budget, "
                f"leaving {format_money(remaining, symbol)}."
            )
            tone = "amber" if pct < 100.0 else "red"
        else:
            text = (
                f"You've used {pct:.0f}% of your {format_money(budget_total, symbol)} budget, "
                f"with {format_money(remaining, symbol)} still available."
            )
            tone = "green"
        if unbudgeted_total > 0:
            text += f" {format_money(unbudgeted_total, symbol)} went to unbudgeted categories."
        insights.append(_insight(text, tone))
    else:
        insights.append(
            _insight(
                f"No budgets are set for {period}. Set category limits to see how spending tracks against your plan.",
                "amber",
            )
        )

    if largest is not None:
        detail = f" ({largest['description']})" if largest.get("description") else ""
        insights.append(
            _insight(
                f"Largest single expense: {largest['category']} for "
                f"{format_money(float(largest['amount']), symbol)} on "
                f"{largest['date'].strftime('%b')} {largest['date'].day}{detail}.",
                "primary",
            )
        )
    return insights[:4]


def build_monthly_report(manager: FinanceManager, month: str) -> dict[str, Any]:
    """Build every figure and table needed for one month's report."""
    month = analytics.parse_month(month).strftime("%Y-%m")
    symbol = manager.currency_symbol
    df = manager.transactions_df()
    start, end = month_bounds(month)
    month_df = analytics.slice_period(df, start, end)
    summary = analytics.summarize(month_df)
    previous = analytics.summarize_month(df, shift_month(month, -1))
    comparison = analytics.compare_summaries(summary, previous)

    today = date.today()
    current_month = today_month()
    if month == current_month:
        through: date | None = today
        elapsed_days = today.day
    elif month > current_month:
        through = date(today.year, today.month, 1) - timedelta(days=1)
        elapsed_days = days_in_month(month)
    else:
        through = None
        elapsed_days = days_in_month(month)

    avg_daily = round(summary["expenses"] / elapsed_days, 2) if elapsed_days > 0 else 0.0
    categories = analytics.category_breakdown(df, "expense", start, end, manager.categories)
    daily = analytics.daily_spending(df, month, through=through)
    budgets = analytics.budget_progress(df, manager.budgets_for_month(month), month, manager.categories)
    unbudgeted = analytics.unbudgeted_spending(df, manager.budgets_for_month(month), month, manager.categories)
    budget_total = round(sum(budget.amount for budget in manager.budgets_for_month(month)), 2)
    budget_spent = round(float(budgets["spent"].sum()), 2) if not budgets.empty else 0.0
    unbudgeted_total = round(float(unbudgeted["spent"].sum()), 2) if not unbudgeted.empty else 0.0
    largest = analytics.largest_expense(month_df)

    insights = _monthly_insights(
        month,
        summary,
        previous,
        categories,
        budgets,
        budget_total,
        budget_spent,
        unbudgeted_total,
        largest,
        symbol,
    )

    return {
        "kind": "monthly",
        "period": month,
        "year": int(month[:4]),
        "title": "Monthly Report",
        "period_label": _month_label(month),
        "generated_at": datetime.now(),
        "summary": {**summary, "avg_daily": avg_daily, "days_counted": elapsed_days},
        "previous": previous,
        "comparison": comparison,
        "categories": categories,
        "daily": daily,
        "budgets": budgets,
        "unbudgeted": unbudgeted,
        "budget_total": budget_total,
        "budget_spent": budget_spent,
        "budget_pct": round(budget_spent / budget_total * 100.0, 1) if budget_total > 0 else 0.0,
        "unbudgeted_total": unbudgeted_total,
        "largest_expense": largest,
        "insights": insights,
    }


def _yearly_insights(
    year: int,
    summary: dict[str, Any],
    months: pd.DataFrame,
    categories: pd.DataFrame,
    avg_monthly: float,
    symbol: str,
) -> list[dict[str, str]]:
    if summary["count"] == 0:
        return [
            _insight(
                f"No transactions have been recorded for {year} yet. Add income and expenses to see your yearly patterns.",
                "primary",
            )
        ]
    insights: list[dict[str, str]] = []

    income = float(summary["income"])
    savings = float(summary["savings"])
    if income > 0:
        if savings >= 0:
            insights.append(
                _insight(
                    f"You saved {format_money(savings, symbol)} in {year} — {summary['savings_rate']:.1f}% of your "
                    f"{format_money(income, symbol)} income.",
                    "green",
                )
            )
        else:
            insights.append(
                _insight(
                    f"Expenses exceeded income by {format_money(abs(savings), symbol)} in {year}.",
                    "red",
                )
            )
    else:
        insights.append(_insight(f"No income was recorded in {year}.", "amber"))

    if not categories.empty:
        top = categories.iloc[0]
        insights.append(
            _insight(
                f"{top['category']} was your biggest expense category at "
                f"{format_money(float(top['total']), symbol)} ({float(top['share_pct']):.1f}% of annual spending).",
                "primary",
            )
        )

    spending_months = months.loc[months["expenses"] > 0]
    if not spending_months.empty:
        peak = spending_months.loc[spending_months["expenses"].idxmax()]
        peak_month = MONTH_NAMES[int(str(peak["month"])[-2:]) - 1]
        insights.append(
            _insight(
                f"Spending peaked in {peak_month} at {format_money(float(peak['expenses']), symbol)}. "
                f"Your average monthly spend was {format_money(avg_monthly, symbol)}.",
                "amber",
            )
        )

    saving_months = months.loc[(months["income"] > 0) & (months["savings"] > 0)]
    if len(insights) < 4 and not saving_months.empty:
        best = saving_months.loc[saving_months["savings"].idxmax()]
        best_month = MONTH_NAMES[int(str(best["month"])[-2:]) - 1]
        insights.append(
            _insight(
                f"Your strongest savings month was {best_month}, when you kept "
                f"{format_money(float(best['savings']), symbol)}.",
                "green",
            )
        )
    return insights[:4]


def build_yearly_report(manager: FinanceManager, year: int) -> dict[str, Any]:
    """Build every figure and table needed for one calendar year's report."""
    year = int(year)
    symbol = manager.currency_symbol
    df = manager.transactions_df()
    start, end = date(year, 1, 1), date(year, 12, 31)
    summary = analytics.summarize(analytics.slice_period(df, start, end))
    months = analytics.yearly_overview(df, year)
    categories = analytics.category_breakdown(df, "expense", start, end, manager.categories)

    today = date.today()
    if year > today.year:
        active_months = 0
    else:
        active_mask = (months["count"] > 0) & (
            months["month"].astype(str).str[-2:].astype(int) <= (today.month if year == today.year else 12)
        )
        active_months = int(active_mask.sum())
    avg_monthly = round(summary["expenses"] / active_months, 2) if active_months > 0 else 0.0
    insights = _yearly_insights(year, summary, months, categories, avg_monthly, symbol)

    return {
        "kind": "yearly",
        "period": year,
        "year": year,
        "title": "Yearly Report",
        "period_label": str(year),
        "generated_at": datetime.now(),
        "summary": {**summary, "avg_monthly": avg_monthly, "months_counted": active_months},
        "months": months,
        "categories": categories,
        "insights": insights,
    }


# ----------------------------------------------------------------------
# Exports
# ----------------------------------------------------------------------
def _write_csv(frame: pd.DataFrame, path: str | Path) -> Path:
    target = Path(path).expanduser().resolve()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(target, index=False, encoding="utf-8-sig")
    except OSError as exc:
        raise StorageError(f"Could not write CSV to {target}: {exc}") from exc
    return target


def export_report_csv(report: dict[str, Any], path: str | Path) -> Path:
    """Export the report's main table as a spreadsheet-friendly CSV."""
    if report["kind"] == "monthly":
        categories = report["categories"]
        if categories.empty:
            frame = pd.DataFrame(columns=["Category", "Transactions", "Total Spent", "Share (%)"])
        else:
            frame = pd.DataFrame(
                {
                    "Category": categories["category"],
                    "Transactions": categories["count"].astype(int),
                    "Total Spent": categories["total"].round(2),
                    "Share (%)": categories["share_pct"].round(1),
                }
            )
    else:
        months = report["months"]
        frame = pd.DataFrame(
            {
                "Month": [format_month(month) for month in months["month"]],
                "Income": months["income"].round(2),
                "Expenses": months["expenses"].round(2),
                "Net Savings": months["savings"].round(2),
                "Savings Rate (%)": months["savings_rate"].round(1),
                "Transactions": months["count"].astype(int),
            }
        )
    return _write_csv(frame, path)


def export_transactions_csv(transactions: pd.DataFrame, path: str | Path) -> Path:
    """Export a (possibly filtered) transactions DataFrame as CSV."""
    if transactions.empty:
        frame = pd.DataFrame(columns=["Date", "Type", "Category", "Description", "Method", "Amount"])
    else:
        frame = pd.DataFrame(
            {
                "Date": pd.to_datetime(transactions["date"]).dt.strftime("%Y-%m-%d"),
                "Type": transactions["type"].str.capitalize(),
                "Category": transactions["category"],
                "Description": transactions["description"],
                "Method": transactions["method"],
                "Amount": transactions["amount"].round(2),
            }
        )
    return _write_csv(frame, path)


def _image_data_uri(fig: Any, dpi: int = 130) -> str:
    encoded = base64.b64encode(figure_to_png_bytes(fig, dpi=dpi)).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _kpi_card_html(label: str, value: str, detail: str, accent: str, value_class: str = "") -> str:
    return (
        f'<div class="kpi" style="--accent:{accent}">'
        f'<div class="kpi-label">{html.escape(label)}</div>'
        f'<div class="kpi-value {value_class}">{html.escape(value)}</div>'
        f'<div class="kpi-detail">{html.escape(detail)}</div>'
        f"</div>"
    )


def _insights_html(insights: list[dict[str, str]]) -> str:
    items = []
    for item in insights:
        color = INSIGHT_COLORS.get(item.get("tone", "primary"), INSIGHT_COLORS["primary"])
        items.append(
            f'<li><span class="dot" style="background:{color}"></span>'
            f'<span>{html.escape(item["text"])}</span></li>'
        )
    return f'<ul class="insights">{"".join(items)}</ul>'


def _chart_card_html(title: str, subtitle: str, img_uri: str) -> str:
    return (
        '<div class="chart-card">'
        f'<div class="card-heading"><h3>{html.escape(title)}</h3>'
        f'<p>{html.escape(subtitle)}</p></div>'
        f'<img src="{img_uri}" alt="{html.escape(title)} chart" />'
        "</div>"
    )


def _table_html(headers: list[str], rows: list[list[str]], numeric_columns: set[int], empty_message: str) -> str:
    head_cells = []
    for index, header in enumerate(headers):
        css = ' class="num"' if index in numeric_columns else ""
        head_cells.append(f"<th{css}>{html.escape(header)}</th>")
    if not rows:
        return (
            f'<table><thead><tr>{"".join(head_cells)}</tr></thead>'
            f'<tbody><tr><td class="empty" colspan="{len(headers)}">{html.escape(empty_message)}</td></tr></tbody></table>'
        )
    body_rows = []
    for row in rows:
        cells = []
        for index, cell in enumerate(row):
            css = ' class="num"' if index in numeric_columns else ""
            cells.append(f"<td{css}>{cell}</td>")
        body_rows.append(f"<tr>{''.join(cells)}</tr>")
    return f'<table><thead><tr>{"".join(head_cells)}</tr></thead><tbody>{"".join(body_rows)}</tbody></table>'


_REPORT_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: #F4F6FB; color: #0F172A;
  font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
  -webkit-font-smoothing: antialiased; }
.page { max-width: 1060px; margin: 0 auto; padding: 30px 24px 44px; }
.hero { background: linear-gradient(135deg, #0F172A 0%, #1E293B 58%, #312E81 100%);
  color: #FFFFFF; border-radius: 22px; padding: 32px 34px; position: relative; overflow: hidden; }
.hero::after { content: ""; position: absolute; right: -70px; top: -90px; width: 280px; height: 280px;
  border-radius: 50%; background: rgba(99,102,241,0.28); filter: blur(4px); }
.brand { display: flex; align-items: center; gap: 10px; font-weight: 700; letter-spacing: .02em; color: #C7D2FE; font-size: 13px; }
.brand-mark { width: 26px; height: 26px; border-radius: 8px; background: #4F46E5; color: #fff;
  display: inline-flex; align-items: center; justify-content: center; font-weight: 800; font-size: 14px; }
.hero h1 { margin: 20px 0 6px; font-size: 32px; letter-spacing: -0.02em; font-weight: 700; position: relative; z-index: 1; }
.hero .period { font-size: 18px; color: #E2E8F0; margin: 0 0 18px; position: relative; z-index: 1; }
.hero .meta { font-size: 12.5px; color: #94A3B8; position: relative; z-index: 1; }
.kpis { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin-top: 18px; }
.kpi { background: #FFFFFF; border: 1px solid #E6EAF2; border-radius: 16px; padding: 18px 18px 16px; position: relative; overflow: hidden; }
.kpi::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: var(--accent); }
.kpi-label { font-size: 10.5px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #64748B; }
.kpi-value { font-size: 23px; font-weight: 700; letter-spacing: -0.02em; margin-top: 9px; color: #0F172A; white-space: nowrap; }
.kpi-value.green { color: #047857; }
.kpi-value.red { color: #BE123C; }
.kpi-detail { font-size: 11.5px; color: #64748B; margin-top: 4px; }
.section { background: #FFFFFF; border: 1px solid #E6EAF2; border-radius: 18px; padding: 24px; margin-top: 18px; }
.section-heading h2 { margin: 0; font-size: 17px; letter-spacing: -0.01em; }
.section-heading p { margin: 4px 0 0; color: #64748B; font-size: 12.5px; }
.insights { list-style: none; padding: 0; margin: 16px 0 0; display: grid; gap: 12px; }
.insights li { display: flex; gap: 11px; align-items: flex-start; font-size: 13.5px; line-height: 1.5; color: #334155; }
.dot { flex: 0 0 auto; width: 8px; height: 8px; border-radius: 50%; margin-top: 6px; }
.chart-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 18px; }
.chart-card { background: #FFFFFF; border: 1px solid #E6EAF2; border-radius: 18px; padding: 20px 20px 14px; }
.card-heading h3 { margin: 0; font-size: 15px; }
.card-heading p { margin: 4px 0 12px; color: #64748B; font-size: 12px; }
.chart-card img { width: 100%; height: auto; display: block; border-radius: 8px; }
table { width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px; }
th { text-align: left; font-size: 10.5px; text-transform: uppercase; letter-spacing: .07em; color: #64748B;
  padding: 8px 10px; border-bottom: 1px solid #E2E8F0; font-weight: 700; }
td { padding: 11px 10px; border-bottom: 1px solid #F1F5F9; color: #334155; }
tr:last-child td { border-bottom: none; }
th.num, td.num { text-align: right; font-variant-numeric: tabular-nums; }
td.empty { text-align: center; color: #94A3B8; padding: 26px 10px; }
.neg { color: #BE123C; font-weight: 600; }
.pos { color: #047857; font-weight: 600; }
.category-cell { display: inline-flex; align-items: center; gap: 9px; font-weight: 600; color: #0F172A; }
.cat-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.footer { text-align: center; color: #94A3B8; font-size: 11.5px; margin-top: 22px; line-height: 1.6; }
@media (max-width: 860px) { .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); } .chart-grid { grid-template-columns: 1fr; } }
@media print { body { background: #FFFFFF; } .page { max-width: none; padding: 0; } .section, .chart-card, .kpi { break-inside: avoid; } }
"""


def export_report_html(
    report: dict[str, Any],
    figures: dict[str, Any],
    path: str | Path,
    symbol: str = "$",
) -> Path:
    """Write a polished, fully self-contained HTML report with embedded charts."""
    target = Path(path).expanduser().resolve()
    monthly = report["kind"] == "monthly"
    summary = report["summary"]
    insights = report.get("insights", [])
    generated = report["generated_at"].strftime("%B %d, %Y at %H:%M")

    if monthly:
        kpis = [
            _kpi_card_html("Income", format_money(summary["income"], symbol), f"{summary['income_count']} income entries", "#10B981"),
            _kpi_card_html("Expenses", format_money(summary["expenses"], symbol), f"{summary['expense_count']} expense entries", "#F43F5E"),
            _kpi_card_html(
                "Net savings",
                format_money(summary["savings"], symbol),
                "Income minus expenses",
                "#4F46E5",
                "green" if summary["savings"] >= 0 else "red",
            ),
            _kpi_card_html("Savings rate", f"{summary['savings_rate']:.1f}%", "Share of income kept", "#F59E0B"),
            _kpi_card_html("Avg daily spend", format_money(summary["avg_daily"], symbol), f"Across {summary['days_counted']} days", "#0EA5E9"),
        ]
        chart_specs = [
            ("Daily spending", f"Expenses per day in {report['period_label']}", "daily"),
            ("Where the money went", "Share of spending by category", "categories"),
        ]
        table_heading = "Category breakdown"
        table_sub = f"Every expense category for {report['period_label']}, largest first."
        categories = report["categories"]
        rows = []
        for row in categories.itertuples(index=False):
            amount = format_money(float(row.total), symbol)
            rows.append(
                [
                    f'<span class="category-cell"><span class="cat-dot" style="background:{html.escape(str(row.color))}"></span>'
                    f"{html.escape(str(row.category))}</span>",
                    f"{int(row.count)}",
                    html.escape(amount),
                    f"{float(row.share_pct):.1f}%",
                ]
            )
        table = _table_html(
            ["Category", "Transactions", "Total spent", "Share"],
            rows,
            {1, 2, 3},
            "No expenses recorded in this period.",
        )
    else:
        kpis = [
            _kpi_card_html("Income", format_money(summary["income"], symbol), f"{summary['income_count']} income entries", "#10B981"),
            _kpi_card_html("Expenses", format_money(summary["expenses"], symbol), f"{summary['expense_count']} expense entries", "#F43F5E"),
            _kpi_card_html(
                "Net savings",
                format_money(summary["savings"], symbol),
                "Income minus expenses",
                "#4F46E5",
                "green" if summary["savings"] >= 0 else "red",
            ),
            _kpi_card_html("Savings rate", f"{summary['savings_rate']:.1f}%", "Share of income kept", "#F59E0B"),
            _kpi_card_html(
                "Avg monthly spend",
                format_money(summary["avg_monthly"], symbol),
                f"Across {summary['months_counted']} active months",
                "#0EA5E9",
            ),
        ]
        chart_specs = [
            ("Income vs expenses", f"Monthly cash flow for {report['period_label']}", "cashflow"),
            ("Category breakdown", "Share of annual spending", "categories"),
        ]
        table_heading = "Month-by-month overview"
        table_sub = f"Income, expenses and savings for every month of {report['period_label']}."
        rows = []
        for row in report["months"].itertuples(index=False):
            month_number = int(str(row.month)[-2:])
            month_name = MONTH_NAMES[month_number - 1]
            savings = float(row.savings)
            css = "neg" if savings < 0 else "pos"
            savings_cell = f'<span class="{css}">{html.escape(format_money(savings, symbol))}</span>'
            if float(row.income) == 0 and float(row.expenses) == 0:
                savings_cell = f'<span style="color:#94A3B8">{html.escape(format_money(0, symbol))}</span>'
            rate = f"{float(row.savings_rate):.1f}%" if float(row.income) > 0 else "—"
            rows.append(
                [
                    html.escape(f"{month_name} {report['year']}"),
                    html.escape(format_money(float(row.income), symbol)),
                    html.escape(format_money(float(row.expenses), symbol)),
                    savings_cell,
                    html.escape(rate),
                    f"{int(row.count)}",
                ]
            )
        table = _table_html(
            ["Month", "Income", "Expenses", "Net savings", "Savings rate", "Transactions"],
            rows,
            {1, 2, 3, 4, 5},
            "No transactions recorded in this year.",
        )

    chart_cards = []
    for title, subtitle, key in chart_specs:
        figure = figures.get(key)
        if figure is not None:
            chart_cards.append(_chart_card_html(title, subtitle, _image_data_uri(figure)))

    document = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>PennyWise — {html.escape(report['title'])} — {html.escape(report['period_label'])}</title>
<style>{_REPORT_CSS}</style>
</head>
<body>
<div class="page">
  <header class="hero">
    <div class="brand"><span class="brand-mark">P</span><span>PENNYWISE</span></div>
    <h1>{html.escape(report['title'])}</h1>
    <p class="period">{html.escape(report['period_label'])}</p>
    <div class="meta">Generated {html.escape(generated)}</div>
  </header>
  <section class="kpis">
    {''.join(kpis)}
  </section>
  <section class="section">
    <div class="section-heading">
      <h2>Insights</h2>
      <p>Highlights and patterns from your {report['period_label']} activity.</p>
    </div>
    {_insights_html(insights)}
  </section>
  <section class="chart-grid">
    {''.join(chart_cards)}
  </section>
  <section class="section">
    <div class="section-heading">
      <h2>{html.escape(table_heading)}</h2>
      <p>{html.escape(table_sub)}</p>
    </div>
    {table}
  </section>
  <div class="footer">
    Generated by PennyWise · Personal Expense Tracker &amp; Budget Manager<br />
    This report was created from your local data and is intended for personal record keeping.
  </div>
</div>
</body>
</html>
"""
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(document)
    except OSError as exc:
        raise StorageError(f"Could not write HTML report to {target}: {exc}") from exc
    return target

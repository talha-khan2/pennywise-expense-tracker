import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

import pandas as pd
from matplotlib.figure import Figure

from pennywise import analytics, charts
from pennywise.models import Budget, Category, Transaction


def make_df():
    transactions = [
        Transaction("a", date(2026, 12, 1), "income", "Salary", 5200.0, "Salary", "Bank Transfer"),
        Transaction("b", date(2026, 12, 2), "expense", "Housing & Rent", 1450.0, "Rent", "Bank Transfer"),
        Transaction("c", date(2026, 12, 5), "expense", "Food & Dining", 240.0, "Food", "Card"),
        Transaction("d", date(2026, 12, 9), "expense", "Groceries", 310.0, "Groceries", "Card"),
        Transaction("e", date(2026, 11, 3), "expense", "Travel", 120.0, "Train", "Card"),
    ]
    return analytics.transactions_df(transactions)


CATEGORIES = [
    Category("Housing & Rent", "expense", "#6366F1"),
    Category("Food & Dining", "expense", "#F97316"),
    Category("Groceries", "expense", "#10B981"),
    Category("Travel", "expense", "#F59E0B"),
    Category("Salary", "income", "#059669"),
]


class ChartTests(unittest.TestCase):
    def setUp(self) -> None:
        self.df = make_df()
        self.breakdown = analytics.category_breakdown(self.df, "expense", date(2026, 12, 1), date(2026, 12, 31), CATEGORIES)

    def assert_png(self, fig: Figure) -> None:
        self.assertIsInstance(fig, Figure)
        payload = charts.figure_to_png_bytes(fig, dpi=70)
        self.assertTrue(payload.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(payload), 1000)

    def test_cashflow_figure(self) -> None:
        cashflow = analytics.monthly_cashflow(self.df, "2026-12", count=4)
        fig = charts.cashflow_figure(cashflow, "$")
        self.assertEqual(len(fig.axes), 2)  # dedicated legend row + chart axes
        self.assert_png(fig)
        empty = charts.cashflow_figure(analytics.monthly_cashflow(self.df, "2022-01", count=3), "$")
        self.assert_png(empty)
        self.assert_png(charts.cashflow_figure(pd.DataFrame(), "$"))

    def test_prepare_chart_slices_rolls_up_the_tail(self) -> None:
        slices = charts.prepare_chart_slices(self.breakdown, max_slices=2)
        self.assertEqual([item["name"] for item in slices], ["Housing & Rent", "Groceries", "Other (1)"])
        self.assertEqual(slices[-1]["total"], 240.0)
        shares = round(sum(item["share"] for item in slices), 1)
        self.assertAlmostEqual(shares, 100.0, delta=0.2)
        self.assertEqual(charts.prepare_chart_slices(self.breakdown, max_slices=5)[-1]["name"], "Food & Dining")
        self.assertEqual(charts.prepare_chart_slices(pd.DataFrame()), [])

    def test_donut_figure(self) -> None:
        fig = charts.category_donut_figure(self.breakdown, "$")
        self.assertEqual(len(fig.axes), 2)
        self.assert_png(fig)
        empty = charts.category_donut_figure(pd.DataFrame(columns=analytics.CATEGORY_BREAKDOWN_COLUMNS), "$")
        self.assert_png(empty)

    def test_hbar_figure(self) -> None:
        fig = charts.category_hbar_figure(self.breakdown, "$", max_slices=2)
        self.assertEqual(len(fig.axes), 1)
        self.assert_png(fig)
        self.assert_png(charts.category_hbar_figure(pd.DataFrame(), "$"))

    def test_daily_spending_figure(self) -> None:
        daily = analytics.daily_spending(self.df, "2026-12")
        fig = charts.daily_spending_figure(daily, "$")
        self.assert_png(fig)
        single_day = analytics.daily_spending(self.df, "2026-12", through=date(2026, 12, 1))
        self.assert_png(charts.daily_spending_figure(single_day, "$"))
        self.assert_png(charts.daily_spending_figure(analytics.daily_spending(self.df, "2025-01"), "$"))
        self.assert_png(charts.daily_spending_figure(pd.DataFrame(), "$"))

    def test_yearly_cashflow_figure(self) -> None:
        overview = analytics.yearly_overview(self.df, 2026)
        fig = charts.yearly_cashflow_figure(overview, "$", year=2026)
        self.assertEqual(len(fig.axes), 2)  # dedicated legend row + chart axes
        self.assert_png(fig)
        future = charts.yearly_cashflow_figure(overview, "$", year=2999)
        self.assert_png(future)
        empty = charts.yearly_cashflow_figure(analytics.yearly_overview(self.df, 2021), "$", year=2021)
        self.assert_png(empty)

    def test_save_figure_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = charts.save_figure_png(charts.cashflow_figure(analytics.monthly_cashflow(self.df, "2026-12"), "$"), Path(tmp) / "chart.png", dpi=80)
            self.assertTrue(path.exists())
            self.assertTrue(path.read_bytes().startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()

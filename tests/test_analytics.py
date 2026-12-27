import unittest
from datetime import date

import pandas as pd

from pennywise import analytics
from pennywise.models import Budget, Category, Transaction

CATEGORIES = [
    Category("Food & Dining", "expense", "#F97316"),
    Category("Housing & Rent", "expense", "#6366F1"),
    Category("Travel", "expense", "#F59E0B"),
    Category("Utilities", "expense", "#06B6D4"),
    Category("Salary", "income", "#059669"),
    Category("Freelance", "income", "#0EA5E9"),
]


def sample_transactions() -> list[Transaction]:
    return [
        Transaction("t1", date(2026, 12, 1), "income", "Salary", 5000.0, "Monthly salary", "Bank Transfer"),
        Transaction("t2", date(2026, 12, 2), "expense", "Housing & Rent", 1000.0, "Rent", "Bank Transfer"),
        Transaction("t3", date(2026, 12, 5), "expense", "Food & Dining", 200.0, "Groceries and lunch", "Card"),
        Transaction("t4", date(2026, 12, 10), "expense", "Food & Dining", 50.0, "Team dinner", "Card"),
        Transaction("t5", date(2026, 12, 12), "expense", "Travel", 40.0, "Train ticket", "Card"),
        Transaction("t6", date(2026, 11, 1), "income", "Salary", 4000.0, "Monthly salary", "Bank Transfer"),
        Transaction("t7", date(2026, 11, 3), "expense", "Food & Dining", 100.0, "Dinner", "Cash"),
        Transaction("t8", date(2026, 11, 10), "expense", "Travel", 300.0, "Weekend trip", "Card"),
        Transaction("t9", date(2026, 11, 20), "income", "Freelance", 500.0, "Website project", "Bank Transfer"),
        Transaction("t10", date(2025, 12, 31), "expense", "Utilities", 80.0, "Electricity", "Bank Transfer"),
    ]


class AnalyticsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.df = analytics.transactions_df(sample_transactions())

    def test_transactions_df_shape_and_types(self) -> None:
        self.assertEqual(len(self.df), 10)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(self.df["date"]))
        self.assertTrue(pd.api.types.is_float_dtype(self.df["amount"]))
        self.assertEqual(list(self.df["id"]), ["t10", "t6", "t7", "t8", "t9", "t1", "t2", "t3", "t4", "t5"])
        empty = analytics.transactions_df([])
        self.assertTrue(empty.empty)
        self.assertEqual(analytics.summarize(empty)["count"], 0)

    def test_summarize_and_comparison(self) -> None:
        summary = analytics.summarize_month(self.df, "2026-12")
        self.assertEqual(summary["income"], 5000.0)
        self.assertEqual(summary["expenses"], 1290.0)
        self.assertEqual(summary["savings"], 3710.0)
        self.assertEqual(summary["savings_rate"], 74.2)
        self.assertEqual(summary["count"], 5)
        self.assertEqual(summary["income_count"], 1)
        self.assertEqual(summary["expense_count"], 4)

        previous = analytics.summarize_month(self.df, "2026-11")
        self.assertEqual(previous["income"], 4500.0)
        self.assertEqual(previous["expenses"], 400.0)
        comparison = analytics.compare_summaries(summary, previous)
        self.assertTrue(comparison["has_previous"])
        self.assertEqual(comparison["income_pct"], 11.1)
        self.assertEqual(comparison["expenses_pct"], 222.5)
        self.assertEqual(comparison["rate_delta"], -16.9)

        empty = analytics.summarize(analytics.empty_transactions_df())
        self.assertFalse(analytics.compare_summaries(empty, empty)["has_previous"])

    def test_monthly_cashflow_includes_empty_months(self) -> None:
        cashflow = analytics.monthly_cashflow(self.df, "2026-12", count=4)
        self.assertEqual(cashflow["month"].tolist(), ["2026-09", "2026-10", "2026-11", "2026-12"])
        self.assertEqual(cashflow["label"].tolist(), ["Sep", "Oct", "Nov", "Dec"])
        self.assertEqual(cashflow.loc[1, "income"], 0.0)
        self.assertEqual(cashflow.loc[2, "expenses"], 400.0)
        self.assertEqual(cashflow.loc[3, "savings"], 3710.0)

    def test_category_breakdown(self) -> None:
        breakdown = analytics.category_breakdown(self.df, "expense", date(2026, 12, 1), date(2026, 12, 31), CATEGORIES)
        self.assertEqual(breakdown["category"].tolist(), ["Housing & Rent", "Food & Dining", "Travel"])
        self.assertEqual(breakdown["total"].tolist(), [1000.0, 250.0, 40.0])
        self.assertEqual(breakdown["count"].tolist(), [1, 2, 1])
        self.assertEqual(breakdown["share_pct"].tolist(), [77.5, 19.4, 3.1])
        self.assertEqual(breakdown["color"].tolist(), ["#6366F1", "#F97316", "#F59E0B"])
        income = analytics.category_breakdown(self.df, "income", categories=CATEGORIES)
        self.assertEqual(income["category"].tolist(), ["Salary", "Freelance"])
        self.assertEqual(income["total"].tolist(), [9000.0, 500.0])
        empty = analytics.category_breakdown(self.df, "expense", date(2024, 1, 1), date(2024, 1, 31), CATEGORIES)
        self.assertTrue(empty.empty)
        self.assertEqual(list(empty.columns), analytics.CATEGORY_BREAKDOWN_COLUMNS)

    def test_budget_progress_statuses_and_sort(self) -> None:
        budgets = [
            Budget("2026-12", "Food & Dining", 300.0),  # 250/300 = 83.3% Near limit
            Budget("2026-12", "Housing & Rent", 900.0),  # 1000/900 Over budget
            Budget("2026-12", "Utilities", 100.0),  # 0% On track
            Budget("2026-12", "Travel", 40.0),  # exactly at limit
            Budget("2026-11", "Food & Dining", 999.0),
        ]
        progress = analytics.budget_progress(self.df, budgets, "2026-12", CATEGORIES)
        self.assertEqual(progress["category"].tolist(), ["Housing & Rent", "Travel", "Food & Dining", "Utilities"])
        by_name = progress.set_index("category")
        self.assertEqual(by_name.loc["Housing & Rent", "status"], "Over budget")
        self.assertEqual(by_name.loc["Housing & Rent", "remaining"], -100.0)
        self.assertEqual(by_name.loc["Food & Dining", "status"], "Near limit")
        self.assertEqual(by_name.loc["Food & Dining", "pct_used"], 83.3)
        self.assertEqual(by_name.loc["Travel", "status"], "At limit")
        self.assertEqual(by_name.loc["Utilities", "status"], "On track")
        self.assertEqual(by_name.loc["Utilities", "color"], "#06B6D4")
        self.assertTrue(analytics.budget_progress(self.df, [], "2026-12", CATEGORIES).empty)
        self.assertEqual(analytics.budget_status(79.99), "On track")
        self.assertEqual(analytics.budget_status(80.0), "Near limit")
        self.assertEqual(analytics.budget_status(100.0), "At limit")
        self.assertEqual(analytics.budget_status(100.01), "Over budget")

    def test_unbudgeted_spending(self) -> None:
        budgets = [Budget("2026-12", "Food & Dining", 300.0)]
        unbudgeted = analytics.unbudgeted_spending(self.df, budgets, "2026-12", CATEGORIES)
        self.assertEqual(unbudgeted["category"].tolist(), ["Housing & Rent", "Travel"])
        self.assertEqual(unbudgeted["spent"].tolist(), [1000.0, 40.0])
        self.assertEqual(unbudgeted["color"].tolist(), ["#6366F1", "#F59E0B"])
        all_budgeted = [
            Budget("2026-12", "Food & Dining", 300.0),
            Budget("2026-12", "Housing & Rent", 900.0),
            Budget("2026-12", "Travel", 50.0),
        ]
        self.assertTrue(analytics.unbudgeted_spending(self.df, all_budgeted, "2026-12", CATEGORIES).empty)

    def test_daily_spending(self) -> None:
        full = analytics.daily_spending(self.df, "2026-12")
        self.assertEqual(len(full), 31)
        self.assertEqual(full.loc[full["date"] == pd.Timestamp("2026-12-05"), "amount"].iloc[0], 200.0)
        self.assertEqual(full["amount"].sum(), 1290.0)

        partial = analytics.daily_spending(self.df, "2026-12", through=date(2026, 12, 10))
        self.assertEqual(len(partial), 10)
        self.assertEqual(partial["amount"].sum(), 1250.0)
        self.assertEqual(list(partial["date"].dt.day), list(range(1, 11)))

        before_month = analytics.daily_spending(self.df, "2026-12", through=date(2026, 11, 30))
        self.assertTrue(before_month.empty)
        no_data = analytics.daily_spending(self.df, "2025-01")
        self.assertEqual(len(no_data), 31)
        self.assertEqual(no_data["amount"].sum(), 0.0)

    def test_yearly_overview(self) -> None:
        overview = analytics.yearly_overview(self.df, 2026)
        self.assertEqual(len(overview), 12)
        self.assertEqual(overview["label"].iloc[0], "Jan")
        dec = overview.loc[overview["month"] == "2026-12"].iloc[0]
        self.assertEqual(dec["income"], 5000.0)
        self.assertEqual(dec["expenses"], 1290.0)
        self.assertEqual(dec["savings"], 3710.0)
        self.assertEqual(dec["savings_rate"], 74.2)
        nov = overview.loc[overview["month"] == "2026-11"].iloc[0]
        self.assertEqual(nov["savings"], 4100.0)
        self.assertEqual(overview["count"].sum(), 9)

    def test_filter_transactions(self) -> None:
        all_recent = analytics.filter_transactions(self.df)
        self.assertEqual(all_recent["id"].iloc[0], "t5")  # newest first
        self.assertEqual(len(analytics.filter_transactions(self.df, search="team")), 1)
        self.assertEqual(analytics.filter_transactions(self.df, search="TEAM")["id"].iloc[0], "t4")
        self.assertEqual(len(analytics.filter_transactions(self.df, search="card")), 4)
        self.assertEqual(len(analytics.filter_transactions(self.df, search="200")), 1)  # amount search
        expenses = analytics.filter_transactions(self.df, tx_type="expense")
        self.assertTrue((expenses["type"] == "expense").all())
        food = analytics.filter_transactions(self.df, tx_type="expense", category="Food & Dining")
        self.assertEqual(food["id"].tolist(), ["t4", "t3", "t7"])
        november = analytics.filter_transactions(self.df, month="2026-11")
        self.assertEqual(len(november), 4)
        combined = analytics.filter_transactions(self.df, tx_type="income", category="Salary", month="2026-12")
        self.assertEqual(combined["id"].tolist(), ["t1"])
        self.assertTrue(analytics.filter_transactions(self.df, search="zzz").empty)

    def test_largest_expense(self) -> None:
        largest = analytics.largest_expense(analytics.slice_month(self.df, "2026-12"))
        self.assertEqual(largest["id"], "t2")
        self.assertEqual(largest["category"], "Housing & Rent")
        self.assertEqual(largest["amount"], 1000.0)
        self.assertIsNone(analytics.largest_expense(analytics.slice_month(self.df, "2024-01")))


if __name__ == "__main__":
    unittest.main()

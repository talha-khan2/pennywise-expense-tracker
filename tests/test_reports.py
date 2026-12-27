import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

import pandas as pd

from pennywise import charts, reports
from pennywise.manager import FinanceManager


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.manager = FinanceManager(self.tmp / "data.json", seed_demo=False)
        m = self.manager
        m.add_transaction("2024-03-01", "income", "Salary", 4200.0, "March salary", "Bank Transfer")
        m.add_transaction("2024-03-02", "expense", "Housing & Rent", 1200.0, "Rent", "Bank Transfer")
        m.add_transaction("2024-03-05", "expense", "Food & Dining", 120.0, "Groceries", "Card")
        m.add_transaction("2024-03-12", "expense", "Food & Dining", 80.0, "Dinner", "Card")
        m.add_transaction("2024-04-01", "income", "Salary", 4200.0, "April salary", "Bank Transfer")
        m.add_transaction("2024-04-04", "expense", "Travel", 600.0, "Trip", "Card")
        m.add_transaction("2024-04-10", "expense", "Food & Dining", 300.0, "Dining", "Card")
        m.set_budget("2024-03", "Food & Dining", 250.0)
        m.set_budget("2024-03", "Housing & Rent", 1200.0)
        m.set_budget("2024-03", "Utilities", 100.0)

    def test_build_monthly_report(self) -> None:
        report = reports.build_monthly_report(self.manager, "2024-03")
        self.assertEqual(report["kind"], "monthly")
        self.assertEqual(report["period_label"], "March 2024")
        self.assertEqual(report["summary"]["income"], 4200.0)
        self.assertEqual(report["summary"]["expenses"], 1400.0)
        self.assertEqual(report["summary"]["savings"], 2800.0)
        self.assertEqual(report["summary"]["savings_rate"], 66.7)
        self.assertEqual(report["summary"]["count"], 4)
        self.assertEqual(report["summary"]["avg_daily"], round(1400.0 / 31, 2))
        self.assertEqual(report["categories"]["category"].tolist(), ["Housing & Rent", "Food & Dining"])
        self.assertEqual(report["budget_total"], 1550.0)
        self.assertEqual(report["budget_spent"], 1400.0)
        self.assertEqual(report["budget_pct"], 90.3)
        self.assertEqual(len(report["daily"]), 31)
        self.assertEqual(len(report["insights"]), 4)
        self.assertIn("You kept $2,800.00", report["insights"][0]["text"])
        self.assertEqual(report["insights"][0]["tone"], "green")
        self.assertIn("Housing & Rent", report["insights"][1]["text"])
        self.assertEqual(report["insights"][2]["tone"], "amber")
        self.assertIn("Largest single expense", report["insights"][3]["text"])

    def test_empty_month_report(self) -> None:
        report = reports.build_monthly_report(self.manager, "2024-01")
        self.assertEqual(report["summary"]["count"], 0)
        self.assertEqual(len(report["insights"]), 1)
        self.assertIn("No transactions", report["insights"][0]["text"])
        self.assertEqual(report["daily"]["amount"].sum(), 0.0)
        self.assertTrue(report["categories"].empty)
        figures = charts.monthly_report_figures(report, "$")
        self.assertEqual(set(figures), {"daily", "categories"})

    def test_build_yearly_report(self) -> None:
        report = reports.build_yearly_report(self.manager, 2024)
        self.assertEqual(report["kind"], "yearly")
        self.assertEqual(report["period_label"], "2024")
        self.assertEqual(report["summary"]["income"], 8400.0)
        self.assertEqual(report["summary"]["expenses"], 2300.0)
        self.assertEqual(report["summary"]["savings"], 6100.0)
        self.assertEqual(len(report["months"]), 12)
        self.assertEqual(report["summary"]["months_counted"], 2)
        self.assertEqual(report["summary"]["avg_monthly"], 1150.0)
        self.assertEqual(report["categories"].iloc[0]["category"], "Housing & Rent")
        self.assertEqual(len(report["insights"]), 4)
        self.assertIn("You saved $6,100.00", report["insights"][0]["text"])
        self.assertIn("Spending peaked in March", report["insights"][2]["text"])
        self.assertIn("strongest savings month was April", report["insights"][3]["text"])

        empty = reports.build_yearly_report(self.manager, 2020)
        self.assertEqual(len(empty["months"]), 12)
        self.assertEqual(empty["summary"]["months_counted"], 0)
        self.assertIn("No transactions", empty["insights"][0]["text"])

    def test_export_monthly_csv_and_html(self) -> None:
        report = reports.build_monthly_report(self.manager, "2024-03")
        figures = charts.monthly_report_figures(report, "$")
        csv_path = reports.export_report_csv(report, self.tmp / "out" / "march.csv")
        csv_frame = pd.read_csv(csv_path, encoding="utf-8-sig")
        self.assertEqual(csv_frame.columns.tolist(), ["Category", "Transactions", "Total Spent", "Share (%)"])
        self.assertEqual(csv_frame.iloc[0]["Category"], "Housing & Rent")
        self.assertEqual(csv_frame.iloc[0]["Total Spent"], 1200.0)

        html_path = reports.export_report_html(report, figures, self.tmp / "out" / "march.html", "$")
        text = html_path.read_text(encoding="utf-8")
        self.assertIn("<!DOCTYPE html>", text)
        self.assertIn("Monthly Report", text)
        self.assertIn("March 2024", text)
        self.assertIn("$2,800.00", text)
        self.assertIn("Food &amp; Dining", text)
        self.assertIn("data:image/png;base64,", text)
        self.assertEqual(text.count("data:image/png;base64,"), 2)
        self.assertIn("Category breakdown", text)
        self.assertIn("Insights", text)

    def test_export_yearly_csv_and_html(self) -> None:
        report = reports.build_yearly_report(self.manager, 2024)
        figures = charts.yearly_report_figures(report, "$")
        csv_path = reports.export_report_csv(report, self.tmp / "yearly.csv")
        csv_frame = pd.read_csv(csv_path, encoding="utf-8-sig")
        self.assertEqual(len(csv_frame), 12)
        self.assertEqual(csv_frame.loc[2, "Month"], "March 2024")
        self.assertEqual(csv_frame.loc[2, "Net Savings"], 2800.0)
        self.assertEqual(csv_frame.loc[2, "Transactions"], 4)

        html_path = reports.export_report_html(report, figures, self.tmp / "yearly.html", "$")
        text = html_path.read_text(encoding="utf-8")
        self.assertIn("Yearly Report", text)
        self.assertIn("Monthly cash flow", text)
        self.assertIn("Month-by-month overview", text)
        self.assertIn("March 2024", text)
        self.assertEqual(text.count("data:image/png;base64,"), 2)

    def test_html_escapes_untrusted_text(self) -> None:
        self.manager.add_transaction(
            "2024-03-20", "expense", "Shopping", 1999.0, "<script>alert('x')</script>", "Card"
        )
        report = reports.build_monthly_report(self.manager, "2024-03")
        figures = charts.monthly_report_figures(report, "$")
        html_path = reports.export_report_html(report, figures, self.tmp / "xss.html", "$")
        text = html_path.read_text(encoding="utf-8")
        self.assertNotIn("<script>alert('x')</script>", text)
        self.assertIn("&lt;script&gt;", text)

    def test_export_transactions_csv(self) -> None:
        df = self.manager.transactions_df()
        filtered = df.loc[df["type"].eq("expense")]
        path = reports.export_transactions_csv(filtered, self.tmp / "expenses.csv")
        frame = pd.read_csv(path, encoding="utf-8-sig")
        self.assertEqual(frame.columns.tolist(), ["Date", "Type", "Category", "Description", "Method", "Amount"])
        self.assertEqual(len(frame), 5)
        self.assertTrue((frame["Type"] == "Expense").all())
        self.assertEqual(frame.iloc[0]["Date"], "2024-03-02")

        empty_path = reports.export_transactions_csv(df.iloc[0:0], self.tmp / "empty.csv")
        empty_frame = pd.read_csv(empty_path, encoding="utf-8-sig")
        self.assertTrue(empty_frame.empty)
        self.assertEqual(empty_frame.columns.tolist(), ["Date", "Type", "Category", "Description", "Method", "Amount"])

    def test_report_uses_manager_currency_symbol(self) -> None:
        self.manager.set_currency("INR")
        report = reports.build_monthly_report(self.manager, "2024-03")
        self.assertIn("₹2,800.00", report["insights"][0]["text"])
        figures = charts.monthly_report_figures(report, self.manager.currency_symbol)
        html_path = reports.export_report_html(report, figures, self.tmp / "inr.html", self.manager.currency_symbol)
        self.assertIn("₹2,800.00", html_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

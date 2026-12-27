import json
import math
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from pennywise.manager import FinanceManager
from pennywise.storage import DataStore, StorageError


class ManagerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "nested" / "finance.json"
        self.manager = FinanceManager(self.path, seed_demo=False)

    def test_first_run_creates_file_with_defaults(self) -> None:
        self.assertTrue(self.path.exists())
        self.assertEqual(self.manager.transaction_count, 0)
        self.assertEqual(self.manager.budget_count, 0)
        self.assertEqual(self.manager.currency_code, "USD")
        types = {category.type for category in self.manager.categories}
        self.assertEqual(types, {"expense", "income"})

    def test_first_run_can_seed_demo_data(self) -> None:
        demo_path = Path(self._tmp.name) / "demo.json"
        manager = FinanceManager(demo_path, seed_demo=True)
        self.assertGreater(manager.transaction_count, 100)
        self.assertGreater(manager.budget_count, 20)
        self.assertGreaterEqual(len(manager.available_months()), 6)
        payload = json.loads(demo_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 1)

    def test_transaction_crud_and_persistence(self) -> None:
        tx = self.manager.add_transaction(
            date(2026, 12, 1), "expense", "Food & Dining", "25.678", "  Lunch  ", "Card"
        )
        self.assertEqual(tx.amount, 25.68)
        self.assertEqual(tx.description, "Lunch")
        self.assertEqual(tx.type, "expense")
        self.assertEqual(self.manager.transaction_count, 1)
        self.assertIsNotNone(self.manager.get_transaction(tx.id))

        updated = self.manager.update_transaction(
            tx.id, type="income", category="Salary", amount=1200, date="2026-12-02", description="Bonus"
        )
        self.assertEqual(updated.type, "income")
        self.assertEqual(updated.category, "Salary")
        self.assertEqual(updated.amount, 1200.0)
        self.assertEqual(updated.date, date(2026, 12, 2))
        self.assertEqual(updated.description, "Bonus")

        reloaded = FinanceManager(self.path, seed_demo=False)
        self.assertEqual(reloaded.transaction_count, 1)
        self.assertEqual(reloaded.get_transaction(tx.id).category, "Salary")
        self.assertEqual(reloaded.get_transaction(tx.id).amount, 1200.0)

        removed = reloaded.delete_transaction(tx.id)
        self.assertEqual(removed.id, tx.id)
        self.assertEqual(reloaded.transaction_count, 0)
        self.assertEqual(FinanceManager(self.path, seed_demo=False).transaction_count, 0)
        with self.assertRaises(KeyError):
            reloaded.delete_transaction(tx.id)

    def test_transaction_validation(self) -> None:
        bad_calls = [
            dict(date_value="not-a-date", tx_type="expense", category="Food & Dining", amount=10),
            dict(date_value="2026-02-30", tx_type="expense", category="Food & Dining", amount=10),
            dict(date_value="2026-12-01", tx_type="refund", category="Food & Dining", amount=10),
            dict(date_value="2026-12-01", tx_type="expense", category="Missing", amount=10),
            dict(date_value="2026-12-01", tx_type="expense", category="Salary", amount=10),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount=0),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount=-3),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount="abc"),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount=math.nan),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount=math.inf),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount=True),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount=0.001),
            dict(date_value="2026-12-01", tx_type="income", category="Salary", amount=10, description="x" * 121),
        ]
        for call in bad_calls:
            with self.subTest(call=call):
                with self.assertRaises(ValueError):
                    self.manager.add_transaction(**call)
        self.assertEqual(self.manager.transaction_count, 0)

        tx = self.manager.add_transaction("2026-12-01", "expense", "Groceries", 20)
        with self.assertRaises(ValueError):
            self.manager.update_transaction(tx.id, amount=-1)
        with self.assertRaises(ValueError):
            self.manager.update_transaction(tx.id, type="income")  # category mismatch
        with self.assertRaises(KeyError):
            self.manager.update_transaction("missing", amount=5)
        with self.assertRaises(ValueError):
            self.manager.update_transaction(tx.id, bogus=1)
        self.assertEqual(self.manager.get_transaction(tx.id).amount, 20.0)

    def test_failed_save_rolls_back_changes(self) -> None:
        tx = self.manager.add_transaction("2026-12-01", "expense", "Groceries", 20)
        with mock.patch.object(self.manager.store, "save", side_effect=StorageError("disk full")):
            with self.assertRaises(StorageError):
                self.manager.add_transaction("2026-12-02", "expense", "Groceries", 30)
            with self.assertRaises(StorageError):
                self.manager.update_transaction(tx.id, amount=99)
            with self.assertRaises(StorageError):
                self.manager.delete_transaction(tx.id)
        self.assertEqual(self.manager.transaction_count, 1)
        self.assertEqual(self.manager.get_transaction(tx.id).amount, 20.0)
        self.manager.add_transaction("2026-12-03", "expense", "Groceries", 30)
        self.assertEqual(self.manager.transaction_count, 2)

    def test_category_crud_and_usage(self) -> None:
        category = self.manager.add_category("Hobbies", "expense", "#123abc")
        self.assertEqual(category.color, "#123ABC")
        with self.assertRaises(ValueError):
            self.manager.add_category("hobbies", "expense", "#123ABC")
        with self.assertRaises(ValueError):
            self.manager.add_category("Bad", "expense", "red")
        with self.assertRaises(ValueError):
            self.manager.add_category("Bad", "other", "#123456")
        with self.assertRaises(ValueError):
            self.manager.add_category("", "expense", "#123456")

        self.manager.add_transaction("2026-12-01", "expense", "Hobbies", 45)
        self.manager.set_budget("2026-12", "Hobbies", 100)
        with self.assertRaises(ValueError) as ctx:
            self.manager.delete_category("Hobbies")
        self.assertIn("1 transaction", str(ctx.exception))
        self.assertIn("1 budget", str(ctx.exception))

        renamed = self.manager.update_category("Hobbies", new_name="Fun Money", color="#AABBCC")
        self.assertEqual(renamed.name, "Fun Money")
        self.assertEqual(renamed.color, "#AABBCC")
        self.assertEqual(self.manager.transactions[0].category, "Fun Money")
        self.assertEqual(self.manager.budgets[0].category, "Fun Money")
        reloaded = FinanceManager(self.path, seed_demo=False)
        self.assertEqual(reloaded.transactions[0].category, "Fun Money")
        self.assertEqual(reloaded.budgets[0].category, "Fun Money")

        with self.assertRaises(ValueError):
            self.manager.update_category("Fun Money", new_name="Salary")
        self.manager.delete_transaction(self.manager.transactions[0].id)
        self.manager.delete_budget("2026-12", "Fun Money")
        self.manager.delete_category("Fun Money")
        self.assertIsNone(self.manager.get_category("Fun Money"))

    def test_delete_category_keeps_at_least_one_per_type(self) -> None:
        for name in ("Gifts", "Investments", "Business", "Freelance", "Other Income"):
            self.manager.delete_category(name)
        self.assertEqual([c.name for c in self.manager.categories_by_type("income")], ["Salary"])
        with self.assertRaises(ValueError):
            self.manager.delete_category("Salary")
        self.manager.update_category("Salary", new_name="Wages")
        self.manager.add_category("Salary", "income", "#059669")
        self.manager.delete_category("Salary")
        self.assertEqual([c.name for c in self.manager.categories_by_type("income")], ["Wages"])

    def test_budget_crud_copy_and_validation(self) -> None:
        budget = self.manager.set_budget("2026-11", "Food & Dining", 300)
        self.assertEqual(budget.amount, 300.0)
        self.manager.set_budget("2026-11", "Groceries", 450)
        updated = self.manager.set_budget("2026-11", "Food & Dining", "325.50")
        self.assertEqual(updated.amount, 325.5)
        self.assertEqual(self.manager.budget_count, 2)

        with self.assertRaises(ValueError):
            self.manager.set_budget("2026-11", "Salary", 100)
        with self.assertRaises(ValueError):
            self.manager.set_budget("2026-11", "Food & Dining", -5)
        with self.assertRaises(ValueError):
            self.manager.set_budget("11-2026", "Food & Dining", 100)

        # Copy into an empty month.
        self.assertEqual(self.manager.copy_budgets("2026-11", "2026-12"), 2)
        self.assertEqual(len(self.manager.budgets_for_month("2026-12")), 2)
        # Copy again: nothing new to add.
        self.assertEqual(self.manager.copy_budgets("2026-11", "2026-12"), 0)
        # A month with only one budget can fill the missing one.
        self.manager.set_budget("2026-12", "Transport", 100)
        self.assertEqual(self.manager.copy_budgets("2026-11", "2026-12"), 0)
        self.manager.delete_budget("2026-12", "Groceries")
        self.assertEqual(self.manager.copy_budgets("2026-11", "2026-12"), 1)
        # Overwrite changes values in place.
        self.manager.set_budget("2026-11", "Food & Dining", 400)
        self.assertEqual(self.manager.copy_budgets("2026-11", "2026-12", overwrite=True), 1)
        self.assertEqual(self.manager.get_budget("2026-12", "Food & Dining").amount, 400.0)
        self.assertIsNone(self.manager.get_budget("2026-10", "Food & Dining"))
        with self.assertRaises(KeyError):
            self.manager.delete_budget("2026-10", "Food & Dining")

    def test_currency_preference(self) -> None:
        self.assertEqual(self.manager.currency_symbol, "$")
        self.manager.set_currency("inr")
        self.assertEqual(self.manager.currency_code, "INR")
        self.assertEqual(self.manager.currency_symbol, "₹")
        with self.assertRaises(ValueError):
            self.manager.set_currency("XYZ")
        reloaded = FinanceManager(self.path, seed_demo=False)
        self.assertEqual(reloaded.currency_code, "INR")

    def test_backup_export_and_import(self) -> None:
        self.manager.add_transaction("2026-12-01", "income", "Salary", 5000)
        self.manager.add_transaction("2026-12-02", "expense", "Groceries", 120)
        self.manager.set_budget("2026-12", "Groceries", 500)
        backup = self.manager.export_backup(Path(self._tmp.name) / "exports" / "backup.json")
        self.assertTrue(backup.exists())

        self.manager.add_transaction("2026-12-03", "expense", "Food & Dining", 30)
        self.manager.clear_all_data()
        self.assertEqual(self.manager.transaction_count, 0)

        counts = self.manager.import_backup(backup)
        self.assertEqual(counts, {"transactions": 2, "budgets": 1, "categories": 18})
        self.assertEqual(self.manager.transaction_count, 2)
        self.assertEqual(self.manager.budget_count, 1)

        bad = Path(self._tmp.name) / "bad.json"
        bad.write_text('{"version": 1, "categories": [], "transactions": []}', encoding="utf-8")
        with self.assertRaises(StorageError):
            self.manager.import_backup(bad)
        self.assertEqual(self.manager.transaction_count, 2)
        not_json = Path(self._tmp.name) / "notjson.json"
        not_json.write_text("not valid json", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.manager.import_backup(not_json)

    def test_corrupt_primary_recovers_from_backup(self) -> None:
        self.manager.add_transaction("2026-12-01", "expense", "Groceries", 20)
        self.manager.add_transaction("2026-12-02", "expense", "Groceries", 30)
        # On the second save, the previous valid file (one transaction) was rotated to .bak.
        self.assertEqual(self.manager.store.load_backup()["transactions"][0]["amount"], 20.0)
        self.path.write_text("{ definitely not json", encoding="utf-8")
        recovered = FinanceManager(self.path, seed_demo=False)
        self.assertTrue(recovered.recovered_from_backup)
        self.assertEqual(recovered.transaction_count, 1)
        self.assertEqual(recovered.transactions[0].amount, 20.0)
        # The recovered state should have been written back to the primary file.
        self.assertFalse(FinanceManager(self.path, seed_demo=False).recovered_from_backup)

    def test_primary_and_backup_both_invalid_raises(self) -> None:
        self.path.write_text("not json", encoding="utf-8")
        with self.assertRaises(StorageError):
            FinanceManager(self.path, seed_demo=False)

    def test_demo_clear_and_restore(self) -> None:
        manager = FinanceManager(Path(self._tmp.name) / "demo.json", seed_demo=True)
        old_count = manager.transaction_count
        manager.clear_all_data()
        self.assertTrue(manager.is_empty())
        self.assertEqual(manager.budget_count, 0)
        self.assertEqual(len(manager.categories_by_type("expense")), 12)
        restored = manager.load_demo_data(today=date.today())
        self.assertEqual(restored["transactions"], old_count)
        self.assertGreater(restored["budgets"], 0)

    def test_data_store_roundtrip(self) -> None:
        store = DataStore(Path(self._tmp.name) / "store.json")
        self.assertIsNone(store.load())
        store.save({"version": 1, "settings": {"currency": "USD"}, "categories": [], "transactions": [], "budgets": []})
        store.save({"version": 1, "settings": {"currency": "EUR"}, "categories": [], "transactions": [], "budgets": []})
        self.assertEqual(store.load()["settings"]["currency"], "EUR")
        self.assertEqual(store.load_backup()["settings"]["currency"], "USD")


if __name__ == "__main__":
    unittest.main()

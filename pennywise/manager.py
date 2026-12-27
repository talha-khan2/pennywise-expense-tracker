"""FinanceManager: validation, persistence and query helpers for PennyWise."""

from __future__ import annotations

import json
import math
import re
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from . import analytics
from .dates import month_key, parse_month, shift_month, today_month
from .models import Budget, Category, Transaction
from .sample_data import build_demo_payload
from .storage import (
    CURRENCIES,
    DATA_VERSION,
    DEFAULT_CATEGORIES,
    DataStore,
    StorageError,
    default_data_path,
)

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
MAX_AMOUNT = 1_000_000_000.0


class FinanceManager:
    """Owns the app's data and guarantees every change is validated and saved."""

    def __init__(
        self,
        data_file: str | Path | None = None,
        seed_demo: bool = True,
        auto_save: bool = True,
    ) -> None:
        self.store = DataStore(data_file or default_data_path())
        self.auto_save = auto_save
        self.recovered_from_backup = False

        self._settings: dict[str, Any] = {"currency": "USD"}
        self._categories: list[Category] = []
        self._transactions: list[Transaction] = []
        self._budgets: list[Budget] = []

        if self.store.exists():
            self._load_existing()
        else:
            payload = self._empty_payload()
            if seed_demo:
                payload = build_demo_payload()
            self._apply_payload(payload)
            self._commit()
        self._ensure_valid_state()

    # ------------------------------------------------------------------
    # Loading and saving
    # ------------------------------------------------------------------
    def _load_existing(self) -> None:
        primary_error: Exception | None = None
        try:
            raw = self.store.load()
            if raw is not None:
                self._apply_payload(raw)
                return
        except (StorageError, ValueError) as exc:
            primary_error = exc

        # Primary file is missing/corrupt: try the automatic .bak copy.
        try:
            backup = self.store.load_backup()
        except StorageError as backup_error:
            raise StorageError(
                f"Your data file could not be read ({primary_error}) and the backup is also unreadable "
                f"({backup_error}).\n\nFile: {self.store.path}"
            ) from primary_error
        if backup is None:
            raise StorageError(
                f"Your data file could not be read: {primary_error}\n\nNo backup file was found at "
                f"{self.store.backup_path}."
            ) from primary_error

        try:
            self._apply_payload(backup)
        except ValueError as backup_error:
            raise StorageError(
                f"Both your data file and its backup are invalid.\n\n"
                f"Data file: {primary_error}\nBackup: {backup_error}"
            ) from primary_error

        self.recovered_from_backup = True
        try:
            self._commit()
        except StorageError:
            pass

    def _empty_payload(self) -> dict[str, Any]:
        return {
            "version": DATA_VERSION,
            "settings": {"currency": "USD"},
            "categories": [dict(category) for category in DEFAULT_CATEGORIES],
            "transactions": [],
            "budgets": [],
        }

    def _apply_payload(self, payload: dict[str, Any]) -> None:
        """Validate a full payload, then swap it in atomically."""
        settings, categories, transactions, budgets = self._parse_payload(payload)
        self._settings = settings
        self._categories = categories
        self._transactions = transactions
        self._budgets = budgets

    def _parse_payload(
        self, payload: dict[str, Any]
    ) -> tuple[dict[str, Any], list[Category], list[Transaction], list[Budget]]:
        if not isinstance(payload, dict):
            raise ValueError("The data file must contain a JSON object.")

        version = payload.get("version", DATA_VERSION)
        try:
            version_number = int(version)
        except (TypeError, ValueError) as exc:
            raise ValueError("The data file has an invalid version number.") from exc
        if version_number > DATA_VERSION:
            raise ValueError(
                f"This backup was created by a newer version of PennyWise (format {version_number})."
            )

        raw_settings = payload.get("settings", {})
        if not isinstance(raw_settings, dict):
            raise ValueError("Settings must be a JSON object.")
        currency = str(raw_settings.get("currency", "USD")).strip().upper()
        if currency not in CURRENCIES:
            raise ValueError(
                f"Unsupported currency '{raw_settings.get('currency')}'. "
                f"Expected one of: {', '.join(CURRENCIES)}."
            )
        settings = {"currency": currency}

        raw_categories = payload.get("categories")
        if raw_categories is None:
            raw_categories = [dict(category) for category in DEFAULT_CATEGORIES]
        if not isinstance(raw_categories, list) or not raw_categories:
            raise ValueError("The data file must contain at least one category.")
        categories: list[Category] = []
        seen_names: set[str] = set()
        for item in raw_categories:
            category = self._validate_category(Category.from_dict(item))
            folded = category.name.casefold()
            if folded in seen_names:
                raise ValueError(f'Duplicate category name "{category.name}" in the data file.')
            seen_names.add(folded)
            categories.append(category)
        if not any(category.type == "expense" for category in categories):
            raise ValueError("At least one expense category is required.")
        if not any(category.type == "income" for category in categories):
            raise ValueError("At least one income category is required.")

        category_types = {category.name: category.type for category in categories}

        raw_transactions = payload.get("transactions", [])
        if not isinstance(raw_transactions, list):
            raise ValueError("Transactions must be a list.")
        transactions: list[Transaction] = []
        seen_ids: set[str] = set()
        for item in raw_transactions:
            tx = Transaction.from_dict(item)
            tx_id, tx_date, tx_type, category, amount, description, method = self._validate_transaction(
                tx.id,
                tx.date,
                tx.type,
                tx.category,
                tx.amount,
                tx.description,
                tx.method,
                category_types=category_types,
            )
            if tx_id in seen_ids:
                raise ValueError(f'Duplicate transaction id "{tx_id}" in the data file.')
            seen_ids.add(tx_id)
            transactions.append(
                Transaction(
                    id=tx_id,
                    date=tx_date,
                    type=tx_type,
                    category=category,
                    amount=amount,
                    description=description,
                    method=method,
                )
            )

        raw_budgets = payload.get("budgets", [])
        if not isinstance(raw_budgets, list):
            raise ValueError("Budgets must be a list.")
        budgets: list[Budget] = []
        seen_budgets: set[tuple[str, str]] = set()
        for item in raw_budgets:
            budget = Budget.from_dict(item)
            month = month_key(budget.month)
            category = budget.category.strip()
            if category not in category_types:
                raise ValueError(f'Budget refers to unknown category "{category}".')
            if category_types[category] != "expense":
                raise ValueError(f'Budget category "{category}" must be an expense category.')
            amount = self._coerce_amount(budget.amount, label="Budget amount")
            key = (month, category)
            if key in seen_budgets:
                raise ValueError(f"Duplicate budget for {category} in {month}.")
            seen_budgets.add(key)
            budgets.append(Budget(month=month, category=category, amount=amount))

        return settings, categories, transactions, budgets

    def _ensure_valid_state(self) -> None:
        # Defensive check; mutations always keep the state valid.
        if not self._categories:
            self._categories = [Category.from_dict(item) for item in DEFAULT_CATEGORIES]

    def _commit(self) -> None:
        if self.auto_save:
            self.store.save(self.to_dict())

    def to_dict(self) -> dict[str, Any]:
        """Serialisable snapshot used for persistence and backups."""
        return {
            "version": DATA_VERSION,
            "settings": dict(self._settings),
            "categories": [category.to_dict() for category in self._categories],
            "transactions": [tx.to_dict() for tx in self._transactions],
            "budgets": [budget.to_dict() for budget in self._budgets],
        }

    # ------------------------------------------------------------------
    # Simple properties
    # ------------------------------------------------------------------
    @property
    def data_path(self) -> Path:
        return self.store.path

    @property
    def transactions(self) -> list[Transaction]:
        return list(self._transactions)

    @property
    def categories(self) -> list[Category]:
        return list(self._categories)

    @property
    def budgets(self) -> list[Budget]:
        return list(self._budgets)

    @property
    def currency_code(self) -> str:
        return self._settings["currency"]

    @property
    def currency_symbol(self) -> str:
        return CURRENCIES[self._settings["currency"]][0]

    @property
    def transaction_count(self) -> int:
        return len(self._transactions)

    @property
    def budget_count(self) -> int:
        return len(self._budgets)

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _coerce_date(value: Any) -> date:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return date.fromisoformat(value.strip())
            except ValueError as exc:
                raise ValueError("Enter a valid date in YYYY-MM-DD format.") from exc
        raise ValueError("Enter a valid date in YYYY-MM-DD format.")

    @staticmethod
    def parse_amount(value: Any, label: str = "Amount") -> float:
        """Public wrapper used by dialogs to validate typed money values."""
        return FinanceManager._coerce_amount(value, label=label)

    @staticmethod
    def _coerce_amount(value: Any, label: str = "Amount") -> float:
        if isinstance(value, bool):
            raise ValueError(f"{label} must be a number.")
        try:
            amount = float(str(value).replace(",", "").strip()) if isinstance(value, str) else float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{label} must be a valid number.") from exc
        if not math.isfinite(amount):
            raise ValueError(f"{label} must be a finite number.")
        if amount <= 0:
            raise ValueError(f"{label} must be greater than zero.")
        if amount > MAX_AMOUNT:
            raise ValueError(f"{label} is too large. The maximum is {MAX_AMOUNT:,.0f}.")
        amount = round(amount, 2)
        if amount < 0.01:
            raise ValueError(f"{label} must be at least 0.01.")
        return amount

    @staticmethod
    def _validate_category(category: Category) -> Category:
        name = (category.name or "").strip()
        cat_type = (category.type or "").strip().lower()
        color = (category.color or "").strip()
        if not name:
            raise ValueError("Category name cannot be empty.")
        if len(name) > 32:
            raise ValueError("Category name must be 32 characters or fewer.")
        if cat_type not in ("expense", "income"):
            raise ValueError("Category type must be 'expense' or 'income'.")
        if not HEX_COLOR_RE.match(color):
            raise ValueError("Category colour must be a hex value such as #6366F1.")
        return Category(name=name, type=cat_type, color=color.upper())

    def _validate_transaction(
        self,
        tx_id: str,
        tx_date: Any,
        tx_type: str,
        category: str,
        amount: Any,
        description: str = "",
        method: str = "Card",
        category_types: dict[str, str] | None = None,
    ) -> tuple[str, date, str, str, float, str, str]:
        clean_id = str(tx_id).strip()
        if not clean_id:
            raise ValueError("Transaction id cannot be empty.")
        parsed_date = self._coerce_date(tx_date)
        clean_type = str(tx_type).strip().lower()
        if clean_type not in ("expense", "income"):
            raise ValueError("Transaction type must be 'expense' or 'income'.")
        clean_category = str(category).strip()
        types = category_types or {item.name: item.type for item in self._categories}
        if clean_category not in types:
            raise ValueError(f'Category "{clean_category}" does not exist.')
        if types[clean_category] != clean_type:
            needed = "an income" if clean_type == "income" else "an expense"
            raise ValueError(f'"{clean_category}" is not {needed} category.')
        clean_amount = self._coerce_amount(amount)
        clean_description = str(description or "").strip()
        if len(clean_description) > 120:
            raise ValueError("Description must be 120 characters or fewer.")
        clean_method = str(method or "Card").strip() or "Card"
        if len(clean_method) > 30:
            raise ValueError("Payment method must be 30 characters or fewer.")
        return (
            clean_id,
            parsed_date,
            clean_type,
            clean_category,
            clean_amount,
            clean_description,
            clean_method,
        )

    # ------------------------------------------------------------------
    # Transaction CRUD
    # ------------------------------------------------------------------
    def add_transaction(
        self,
        date_value: Any,
        tx_type: str,
        category: str,
        amount: Any,
        description: str = "",
        method: str = "Card",
    ) -> Transaction:
        tx_id = uuid.uuid4().hex[:12]
        clean_id, tx_date, clean_type, clean_category, clean_amount, clean_description, clean_method = (
            self._validate_transaction(
                tx_id, date_value, tx_type, category, amount, description, method
            )
        )
        transaction = Transaction(
            id=clean_id,
            date=tx_date,
            type=clean_type,
            category=clean_category,
            amount=clean_amount,
            description=clean_description,
            method=clean_method,
        )
        previous = list(self._transactions)
        self._transactions.append(transaction)
        try:
            self._commit()
        except Exception:
            self._transactions = previous
            raise
        return transaction

    def get_transaction(self, tx_id: str) -> Transaction | None:
        return next((tx for tx in self._transactions if tx.id == tx_id), None)

    def update_transaction(self, tx_id: str, **changes: Any) -> Transaction:
        allowed = {"date", "type", "category", "amount", "description", "method"}
        unknown = set(changes) - allowed
        if unknown:
            raise ValueError(f"Unknown transaction field(s): {', '.join(sorted(unknown))}.")
        index = next((i for i, tx in enumerate(self._transactions) if tx.id == tx_id), None)
        if index is None:
            raise KeyError(f"Transaction '{tx_id}' was not found.")
        current = self._transactions[index]
        validated = self._validate_transaction(
            current.id,
            changes.get("date", current.date),
            changes.get("type", current.type),
            changes.get("category", current.category),
            changes.get("amount", current.amount),
            changes.get("description", current.description),
            changes.get("method", current.method),
        )
        updated = Transaction(
            id=validated[0],
            date=validated[1],
            type=validated[2],
            category=validated[3],
            amount=validated[4],
            description=validated[5],
            method=validated[6],
        )
        previous = list(self._transactions)
        self._transactions[index] = updated
        try:
            self._commit()
        except Exception:
            self._transactions = previous
            raise
        return updated

    def delete_transaction(self, tx_id: str) -> Transaction:
        index = next((i for i, tx in enumerate(self._transactions) if tx.id == tx_id), None)
        if index is None:
            raise KeyError(f"Transaction '{tx_id}' was not found.")
        previous = list(self._transactions)
        removed = self._transactions.pop(index)
        try:
            self._commit()
        except Exception:
            self._transactions = previous
            raise
        return removed

    # ------------------------------------------------------------------
    # Category CRUD
    # ------------------------------------------------------------------
    def get_category(self, name: str) -> Category | None:
        return next((category for category in self._categories if category.name == name), None)

    def categories_by_type(self, cat_type: str) -> list[Category]:
        return [category for category in self._categories if category.type == cat_type]

    def add_category(self, name: str, cat_type: str, color: str) -> Category:
        category = self._validate_category(Category(name=name, type=cat_type, color=color))
        if any(existing.name.casefold() == category.name.casefold() for existing in self._categories):
            raise ValueError(f'A category named "{category.name}" already exists.')
        previous = list(self._categories)
        self._categories.append(category)
        try:
            self._commit()
        except Exception:
            self._categories = previous
            raise
        return category

    def update_category(self, old_name: str, new_name: str | None = None, color: str | None = None) -> Category:
        index = next((i for i, category in enumerate(self._categories) if category.name == old_name), None)
        if index is None:
            raise KeyError(f"Category '{old_name}' was not found.")
        current = self._categories[index]
        candidate = self._validate_category(
            Category(
                name=current.name if new_name is None else new_name,
                type=current.type,
                color=current.color if color is None else color,
            )
        )
        if any(
            i != index and existing.name.casefold() == candidate.name.casefold()
            for i, existing in enumerate(self._categories)
        ):
            raise ValueError(f'A category named "{candidate.name}" already exists.')

        prev_categories = list(self._categories)
        prev_transactions = list(self._transactions)
        prev_budgets = list(self._budgets)

        self._categories[index] = candidate
        renamed = candidate.name != old_name
        if renamed:
            self._transactions = [
                Transaction(
                    id=tx.id,
                    date=tx.date,
                    type=tx.type,
                    category=candidate.name if tx.category == old_name else tx.category,
                    amount=tx.amount,
                    description=tx.description,
                    method=tx.method,
                )
                for tx in self._transactions
            ]
            self._budgets = [
                Budget(
                    month=budget.month,
                    category=candidate.name if budget.category == old_name else budget.category,
                    amount=budget.amount,
                )
                for budget in self._budgets
            ]
        try:
            self._commit()
        except Exception:
            self._categories = prev_categories
            self._transactions = prev_transactions
            self._budgets = prev_budgets
            raise
        return candidate

    def category_usage(self, name: str) -> dict[str, Any]:
        tx_count = sum(1 for tx in self._transactions if tx.category == name)
        budget_count = sum(1 for budget in self._budgets if budget.category == name)
        total = sum(tx.amount for tx in self._transactions if tx.category == name)
        return {
            "transactions": tx_count,
            "budgets": budget_count,
            "total_amount": round(total, 2),
        }

    def delete_category(self, name: str) -> Category:
        index = next((i for i, category in enumerate(self._categories) if category.name == name), None)
        if index is None:
            raise KeyError(f"Category '{name}' was not found.")
        category = self._categories[index]
        usage = self.category_usage(name)
        if usage["transactions"] or usage["budgets"]:
            parts = []
            if usage["transactions"]:
                parts.append(f"{usage['transactions']} transaction(s)")
            if usage["budgets"]:
                parts.append(f"{usage['budgets']} budget(s)")
            raise ValueError(
                f'"{name}" is still used by {" and ".join(parts)}. '
                "Rename or reassign those records before deleting it."
            )
        remaining_same_type = [c for c in self._categories if c.type == category.type and c.name != name]
        if not remaining_same_type:
            raise ValueError(f'You need at least one {category.type} category.')
        previous = list(self._categories)
        removed = self._categories.pop(index)
        try:
            self._commit()
        except Exception:
            self._categories = previous
            raise
        return removed

    # ------------------------------------------------------------------
    # Budget CRUD
    # ------------------------------------------------------------------
    def budgets_for_month(self, month: str) -> list[Budget]:
        clean_month = month_key(month)
        order = {category.name: index for index, category in enumerate(self._categories)}
        items = [budget for budget in self._budgets if budget.month == clean_month]
        return sorted(items, key=lambda budget: order.get(budget.category, 10_000))

    def get_budget(self, month: str, category: str) -> Budget | None:
        clean_month = month_key(month)
        return next(
            (budget for budget in self._budgets if budget.month == clean_month and budget.category == category),
            None,
        )

    def set_budget(self, month: str, category: str, amount: Any) -> Budget:
        clean_month = month_key(month)
        clean_category = str(category).strip()
        existing_category = self.get_category(clean_category)
        if existing_category is None:
            raise ValueError(f'Category "{clean_category}" does not exist.')
        if existing_category.type != "expense":
            raise ValueError(f'"{clean_category}" is an income category. Budgets can only be set for expenses.')
        clean_amount = self._coerce_amount(amount, label="Budget amount")
        index = next(
            (i for i, budget in enumerate(self._budgets) if budget.month == clean_month and budget.category == clean_category),
            None,
        )
        previous = list(self._budgets)
        if index is None:
            budget = Budget(month=clean_month, category=clean_category, amount=clean_amount)
            self._budgets.append(budget)
        else:
            budget = Budget(month=clean_month, category=clean_category, amount=clean_amount)
            self._budgets[index] = budget
        try:
            self._commit()
        except Exception:
            self._budgets = previous
            raise
        return budget

    def delete_budget(self, month: str, category: str) -> Budget:
        clean_month = month_key(month)
        index = next(
            (i for i, budget in enumerate(self._budgets) if budget.month == clean_month and budget.category == category),
            None,
        )
        if index is None:
            raise KeyError(f"No budget found for {category} in {clean_month}.")
        previous = list(self._budgets)
        removed = self._budgets.pop(index)
        try:
            self._commit()
        except Exception:
            self._budgets = previous
            raise
        return removed

    def copy_budgets(self, from_month: str, to_month: str, overwrite: bool = False) -> int:
        """Copy category budgets from one month to another; returns budgets changed."""
        source_month = month_key(from_month)
        target_month = month_key(to_month)
        if source_month == target_month:
            return 0
        source = [budget for budget in self._budgets if budget.month == source_month]
        if not source:
            return 0
        expense_categories = {category.name for category in self._categories if category.type == "expense"}
        previous = list(self._budgets)
        changed = 0
        for budget in source:
            if budget.category not in expense_categories:
                continue
            index = next(
                (i for i, item in enumerate(self._budgets) if item.month == target_month and item.category == budget.category),
                None,
            )
            if index is not None and not overwrite:
                continue
            if index is not None:
                if self._budgets[index].amount == budget.amount:
                    continue
                self._budgets[index] = Budget(month=target_month, category=budget.category, amount=budget.amount)
            else:
                self._budgets.append(Budget(month=target_month, category=budget.category, amount=budget.amount))
            changed += 1
        if changed:
            try:
                self._commit()
            except Exception:
                self._budgets = previous
                raise
        return changed

    # ------------------------------------------------------------------
    # Preferences, bulk data operations
    # ------------------------------------------------------------------
    def set_currency(self, code: str) -> None:
        clean_code = str(code).strip().upper()
        if clean_code not in CURRENCIES:
            raise ValueError(f"Unsupported currency '{code}'.")
        if clean_code == self.currency_code:
            return
        previous = dict(self._settings)
        self._settings["currency"] = clean_code
        try:
            self._commit()
        except Exception:
            self._settings = previous
            raise

    def available_months(self, extra: Iterable[str] = ()) -> list[str]:
        months = {month_key(tx.date) for tx in self._transactions}
        months.update(budget.month for budget in self._budgets)
        months.add(today_month())
        for month in extra:
            try:
                months.add(month_key(month))
            except ValueError:
                continue
        return sorted(months, reverse=True)

    def available_years(self, extra: Iterable[int | str] = ()) -> list[int]:
        years = {int(month[:4]) for month in self.available_months()}
        for year in extra:
            try:
                years.add(int(year))
            except (TypeError, ValueError):
                continue
        return sorted(years, reverse=True)

    def clear_all_data(self, reset_categories: bool = False) -> None:
        prev_tx = list(self._transactions)
        prev_budgets = list(self._budgets)
        prev_categories = list(self._categories)
        self._transactions = []
        self._budgets = []
        if reset_categories:
            self._categories = [Category.from_dict(item) for item in DEFAULT_CATEGORIES]
        try:
            self._commit()
        except Exception:
            self._transactions = prev_tx
            self._budgets = prev_budgets
            self._categories = prev_categories
            raise

    def load_demo_data(self, today: date | None = None) -> dict[str, int]:
        payload = build_demo_payload(today=today)
        prev = self.to_dict()
        self._apply_payload(payload)
        try:
            self._commit()
        except Exception:
            self._apply_payload(prev)
            raise
        return {"transactions": len(self._transactions), "budgets": len(self._budgets)}

    def export_backup(self, path: str | Path) -> Path:
        target = Path(path).expanduser().resolve()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(self.to_dict(), handle, indent=2, ensure_ascii=False)
                handle.write("\n")
        except OSError as exc:
            raise StorageError(f"Could not write backup to {target}: {exc}") from exc
        return target

    def preview_backup(self, path: str | Path) -> dict[str, int]:
        """Validate a backup file without changing the current data."""
        source = Path(path).expanduser().resolve()
        try:
            with open(source, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read backup file {source}: {exc}") from exc
        if not isinstance(raw, dict):
            raise StorageError("The selected file is not a valid PennyWise backup.")
        try:
            _settings, categories, transactions, budgets = self._parse_payload(raw)
        except (ValueError, KeyError, TypeError) as exc:
            raise StorageError(f"The selected file is not a valid PennyWise backup: {exc}") from exc
        return {"transactions": len(transactions), "budgets": len(budgets), "categories": len(categories)}

    def import_backup(self, path: str | Path) -> dict[str, int]:
        source = Path(path).expanduser().resolve()
        try:
            with open(source, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read backup file {source}: {exc}") from exc
        if not isinstance(raw, dict):
            raise StorageError("The selected file is not a valid PennyWise backup.")
        try:
            settings, categories, transactions, budgets = self._parse_payload(raw)
        except (ValueError, KeyError, TypeError) as exc:
            raise StorageError(f"The selected file is not a valid PennyWise backup: {exc}") from exc
        previous = self.to_dict()
        self._settings = settings
        self._categories = categories
        self._transactions = transactions
        self._budgets = budgets
        try:
            self._commit()
        except Exception:
            self._apply_payload(previous)
            raise
        return {"transactions": len(transactions), "budgets": len(budgets), "categories": len(categories)}

    def ensure_data_folder(self) -> Path:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        return self.data_path.parent

    # ------------------------------------------------------------------
    # Analytics convenience wrappers (all powered by pandas)
    # ------------------------------------------------------------------
    def transactions_df(self) -> pd.DataFrame:
        return analytics.transactions_df(self._transactions)

    def month_summary(self, month: str) -> dict[str, float | int]:
        return analytics.summarize_month(self.transactions_df(), month)

    def previous_month_summary(self, month: str) -> dict[str, float | int]:
        return analytics.summarize_month(self.transactions_df(), shift_month(month_key(month), -1))

    def year_summary(self, year: int) -> dict[str, float | int]:
        return analytics.summarize_year(self.transactions_df(), int(year))

    def cashflow(self, end_month: str, count: int = 6) -> pd.DataFrame:
        return analytics.monthly_cashflow(self.transactions_df(), month_key(end_month), count)

    def breakdown(
        self,
        tx_type: str = "expense",
        start: date | None = None,
        end: date | None = None,
    ) -> pd.DataFrame:
        return analytics.category_breakdown(
            self.transactions_df(), tx_type=tx_type, start=start, end=end, categories=self._categories
        )

    def budget_progress(self, month: str) -> pd.DataFrame:
        return analytics.budget_progress(
            self.transactions_df(), self.budgets_for_month(month), month_key(month), self._categories
        )

    def unbudgeted_spending(self, month: str) -> pd.DataFrame:
        return analytics.unbudgeted_spending(
            self.transactions_df(), self.budgets_for_month(month), month_key(month), self._categories
        )

    def daily_spending(self, month: str, through: date | None = None) -> pd.DataFrame:
        return analytics.daily_spending(self.transactions_df(), month_key(month), through=through)

    def category_total(self, month: str, category: str, tx_type: str = "expense") -> float:
        df = analytics.slice_month(self.transactions_df(), month_key(month))
        subset = df.loc[df["type"].eq(tx_type) & df["category"].eq(category)]
        return round(float(subset["amount"].sum()), 2)

    def is_empty(self) -> bool:
        return not self._transactions and not self._budgets

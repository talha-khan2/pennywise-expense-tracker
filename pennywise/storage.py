"""JSON file persistence with an automatic backup copy."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

DEFAULT_CATEGORIES: list[dict[str, str]] = [
    {"name": "Food & Dining", "type": "expense", "color": "#F97316"},
    {"name": "Groceries", "type": "expense", "color": "#10B981"},
    {"name": "Transport", "type": "expense", "color": "#3B82F6"},
    {"name": "Housing & Rent", "type": "expense", "color": "#6366F1"},
    {"name": "Utilities", "type": "expense", "color": "#06B6D4"},
    {"name": "Shopping", "type": "expense", "color": "#EC4899"},
    {"name": "Health", "type": "expense", "color": "#EF4444"},
    {"name": "Entertainment", "type": "expense", "color": "#8B5CF6"},
    {"name": "Education", "type": "expense", "color": "#14B8A6"},
    {"name": "Travel", "type": "expense", "color": "#F59E0B"},
    {"name": "Subscriptions", "type": "expense", "color": "#A855F7"},
    {"name": "Other", "type": "expense", "color": "#64748B"},
    {"name": "Salary", "type": "income", "color": "#059669"},
    {"name": "Freelance", "type": "income", "color": "#0EA5E9"},
    {"name": "Business", "type": "income", "color": "#7C3AED"},
    {"name": "Investments", "type": "income", "color": "#D97706"},
    {"name": "Gifts", "type": "income", "color": "#DB2777"},
    {"name": "Other Income", "type": "income", "color": "#475569"},
]

# Colours offered when creating or editing a category.
CATEGORY_PALETTE: list[str] = [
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

CURRENCIES: dict[str, tuple[str, str]] = {
    "USD": ("$", "US Dollar"),
    "EUR": ("€", "Euro"),
    "GBP": ("£", "British Pound"),
    "INR": ("₹", "Indian Rupee"),
    "JPY": ("¥", "Japanese Yen"),
    "AUD": ("A$", "Australian Dollar"),
    "CAD": ("C$", "Canadian Dollar"),
}

PAYMENT_METHODS = ["Card", "Cash", "Bank Transfer", "UPI", "Wallet", "Other"]

DATA_VERSION = 1


class StorageError(Exception):
    """Raised when the data file cannot be read or written safely."""


def default_data_path() -> Path:
    """Default data location (overridable with ``PENNYWISE_DATA``)."""
    env_path = os.environ.get("PENNYWISE_DATA")
    if env_path:
        return Path(env_path).expanduser().resolve()
    return Path(__file__).resolve().parent.parent / "data" / "finance_data.json"


class DataStore:
    """Reads and writes the JSON data file atomically, keeping a ``.bak`` copy."""

    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser().resolve()
        self.backup_path = self.path.with_name(self.path.name + ".bak")
        self.temp_path = self.path.with_name(self.path.name + ".tmp")

    def exists(self) -> bool:
        return self.path.exists()

    def load(self) -> dict[str, Any] | None:
        if not self.path.exists():
            return None
        return self._read_json(self.path, "data file")

    def load_backup(self) -> dict[str, Any] | None:
        if not self.backup_path.exists():
            return None
        return self._read_json(self.backup_path, "backup file")

    def save(self, payload: dict[str, Any]) -> None:
        """Write ``payload`` atomically, rotating the previous file to ``.bak``."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.temp_path, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())

            if self.path.exists():
                try:
                    # Only back up a file that still parses as JSON.
                    self._read_json(self.path, "data file")
                    shutil.copy2(self.path, self.backup_path)
                except StorageError:
                    pass
            os.replace(self.temp_path, self.path)
        except OSError as exc:
            try:
                if self.temp_path.exists():
                    self.temp_path.unlink()
            except OSError:
                pass
            raise StorageError(f"Could not save data to {self.path}: {exc}") from exc

    @staticmethod
    def _read_json(path: Path, label: str) -> dict[str, Any]:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read {label} at {path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise StorageError(f"The {label} at {path} is not a valid PennyWise data file.")
        return raw

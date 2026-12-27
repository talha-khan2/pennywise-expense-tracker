"""Typed data models for PennyWise."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

TRANSACTION_TYPES = ("expense", "income")
BUDGET_MONTH_FORMAT = "%Y-%m"


@dataclass
class Transaction:
    """A single income or expense entry."""

    id: str
    date: date
    type: str
    category: str
    amount: float
    description: str = ""
    method: str = "Card"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "type": self.type,
            "category": self.category,
            "amount": self.amount,
            "description": self.description,
            "method": self.method,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Transaction":
        if not isinstance(data, dict):
            raise ValueError("Transaction record must be an object.")
        try:
            tx_id = str(data["id"]).strip()
            tx_date = date.fromisoformat(str(data["date"]))
            tx_type = str(data["type"]).strip().lower()
            category = str(data["category"]).strip()
            amount = float(data["amount"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid transaction record: {exc}") from exc
        if not tx_id:
            raise ValueError("Transaction id cannot be empty.")
        remark = str(data.get("description", "") or "").strip()
        method = str(data.get("method", "Card") or "Card").strip() or "Card"
        return cls(
            id=tx_id,
            date=tx_date,
            type=tx_type,
            category=category,
            amount=amount,
            description=remark,
            method=method,
        )


@dataclass
class Category:
    """A spending or income category with a display colour."""

    name: str
    type: str
    color: str

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "type": self.type, "color": self.color}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Category":
        if not isinstance(data, dict):
            raise ValueError("Category record must be an object.")
        try:
            name = str(data["name"]).strip()
            cat_type = str(data["type"]).strip().lower()
            color = str(data["color"]).strip()
        except (KeyError, TypeError) as exc:
            raise ValueError(f"Invalid category record: {exc}") from exc
        return cls(name=name, type=cat_type, color=color)


@dataclass
class Budget:
    """A monthly spending limit for one expense category."""

    month: str
    category: str
    amount: float

    def to_dict(self) -> dict[str, Any]:
        return {"month": self.month, "category": self.category, "amount": self.amount}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Budget":
        if not isinstance(data, dict):
            raise ValueError("Budget record must be an object.")
        try:
            month = str(data["month"]).strip()
            category = str(data["category"]).strip()
            amount = float(data["amount"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid budget record: {exc}") from exc
        return cls(month=month, category=category, amount=amount)

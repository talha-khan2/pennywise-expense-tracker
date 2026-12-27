"""Curated demo data so first-time users can explore a populated dashboard."""

from __future__ import annotations

import random
from datetime import date
from typing import Any

from .dates import clamp_day, last_n_months
from .storage import DATA_VERSION, DEFAULT_CATEGORIES

# Monthly limits for the categories that are budgeted in the demo.
DEMO_BUDGETS: dict[str, float] = {
    "Housing & Rent": 1450.00,
    "Groceries": 580.00,
    "Food & Dining": 330.00,
    "Transport": 230.00,
    "Utilities": 210.00,
    "Shopping": 300.00,
    "Health": 140.00,
    "Entertainment": 180.00,
    "Subscriptions": 60.00,
}


def build_demo_payload(today: date | None = None) -> dict[str, Any]:
    """Return a complete PennyWise payload with six months of realistic activity."""
    today = today or date.today()
    end_month = today.strftime("%Y-%m")
    months = last_n_months(end_month, 6)
    rng = random.Random(20261227)

    transactions: list[dict[str, Any]] = []
    sequence = 0

    def add(
        month: str,
        day: int,
        tx_type: str,
        category: str,
        amount: float,
        description: str,
        method: str = "Card",
    ) -> None:
        nonlocal sequence
        tx_date = clamp_day(month, day)
        if tx_date > today:
            return
        sequence += 1
        transactions.append(
            {
                "id": f"demo-{sequence:04d}",
                "date": tx_date.isoformat(),
                "type": tx_type,
                "category": category,
                "amount": round(float(amount), 2),
                "description": description,
                "method": method,
            }
        )

    def jitter(base: float, spread: float = 0.15) -> float:
        return round(base * (1.0 + rng.uniform(-spread, spread)), 2)

    grocery_notes = ["Weekly groceries", "Supermarket run", "Farmers market", "Fresh produce haul"]
    dining_notes = [
        "Lunch with team",
        "Morning coffee",
        "Sushi dinner",
        "Pizza night",
        "Brunch with friends",
        "Thai takeout",
        "Coffee & pastry",
        "Taco Tuesday",
    ]
    transport_notes = ["Fuel top-up", "Metro card recharge", "Ride share", "Parking"]

    for index, month in enumerate(months):
        # ---- Income ----------------------------------------------------
        add(month, 1, "income", "Salary", 4800.00, "Monthly salary", "Bank Transfer")
        if index in (1, 3, 4, 5):
            freelance = [0, 420.00, 0, 380.00, 540.00, 460.00][index]
            add(month, 15, "income", "Freelance", freelance, "Design retainer", "Bank Transfer")
        dividends = [48.20, 63.40, 51.10, 72.85, 58.60, 66.30][index]
        add(month, 20, "income", "Investments", dividends, "Dividend payout", "Bank Transfer")

        # ---- Fixed expenses -------------------------------------------
        add(month, 2, "expense", "Housing & Rent", 1450.00, "Apartment rent", "Bank Transfer")
        add(month, 5, "expense", "Utilities", jitter([96, 82, 108, 88, 91, 84][index], 0.05), "Electricity bill", "Bank Transfer")
        add(month, 6, "expense", "Utilities", 49.99, "Internet plan", "Card")
        add(month, 3, "expense", "Subscriptions", 15.49, "Netflix subscription", "Card")
        add(month, 8, "expense", "Subscriptions", 10.99, "Spotify subscription", "Card")
        add(month, 12, "expense", "Subscriptions", 2.99, "Cloud storage", "Card")

        # ---- Groceries: four weekly trips -----------------------------
        grocery_bases = [104, 116, 98, 108, 112, 102]
        for trip, day in enumerate((3, 10, 17, 24)):
            add(
                month,
                day,
                "expense",
                "Groceries",
                jitter(grocery_bases[index] + (trip - 1.5) * 4, 0.14),
                grocery_notes[trip],
                "Card",
            )

        # ---- Food & Dining --------------------------------------------
        dining_bases = [26, 31, 24, 29, 34, 25, 21, 28]
        for meal, day in enumerate((4, 6, 9, 12, 15, 18, 21, 25)):
            description = dining_notes[(meal + index) % len(dining_notes)]
            add(month, day, "expense", "Food & Dining", jitter(dining_bases[meal] + index * 0.8, 0.22), description, "Card" if meal % 3 else "Cash")
        if index == 2:
            add(month, 26, "expense", "Food & Dining", 118.50, "Family celebration dinner", "Card")

        # ---- Transport -------------------------------------------------
        for trip, day in enumerate((6, 13, 20, 27)):
            add(month, day, "expense", "Transport", jitter([32, 28, 41, 36][trip] + index * 1.2, 0.18), transport_notes[trip], "Card")
        if index == 4:
            add(month, 24, "expense", "Transport", 86.00, "Car service", "Card")

        # ---- Shopping --------------------------------------------------
        add(month, 11, "expense", "Shopping", jitter([78, 64, 72, 84, 70, 68][index], 0.12), "Clothing", "Card")
        add(month, 19, "expense", "Shopping", jitter([44, 38, 52, 46, 42, 40][index], 0.12), "Home essentials", "Card")
        if index == 1:
            add(month, 22, "expense", "Shopping", 124.50, "Running shoes", "Card")
        if index == 2:
            add(month, 24, "expense", "Shopping", 189.00, "Noise-cancelling headphones", "Card")
        if index == 3:
            add(month, 10, "expense", "Shopping", 74.25, "Birthday gift", "Card")
        if index == 5:
            add(month, 16, "expense", "Shopping", 118.75, "Winter jacket", "Card")

        # ---- Health ----------------------------------------------------
        add(month, 16, "expense", "Health", jitter([34, 29, 42, 27, 31, 28][index], 0.15), "Pharmacy", "Card")
        if index in (1, 4, 5):
            add(month, 23, "expense", "Health", 72.00, "Dental check-up", "Card")

        # ---- Entertainment --------------------------------------------
        add(month, 7, "expense", "Entertainment", jitter([31, 24, 29, 35, 27, 26][index], 0.15), "Cinema tickets", "Card")
        add(month, 22, "expense", "Entertainment", jitter([52, 46, 38, 49, 44, 36][index], 0.15), "Concert tickets", "Card")
        if index == 2:
            add(month, 14, "expense", "Entertainment", 74.00, "Escape room with friends", "Card")

        # ---- Unbudgeted categories ------------------------------------
        if index == 0:
            add(month, 27, "expense", "Other", 12.00, "Bank fee", "Bank Transfer")
        if index == 1:
            add(month, 14, "expense", "Travel", 128.00, "Weekend train tickets", "Card")
            add(month, 15, "expense", "Travel", 212.00, "Coastal cottage stay", "Card")
        if index == 2:
            add(month, 9, "expense", "Education", 49.00, "Online data course", "Card")
        if index == 3:
            add(month, 18, "expense", "Other", 35.00, "Charity donation", "Card")
        if index == 4:
            add(month, 21, "expense", "Travel", 86.00, "Train tickets", "Card")
        if index == 5:
            add(month, 20, "expense", "Travel", 86.00, "Train tickets home", "Card")
            add(month, 24, "expense", "Other", 25.00, "Charity donation", "Card")

    budgets = [
        {"month": month, "category": category, "amount": amount}
        for month in months
        for category, amount in DEMO_BUDGETS.items()
    ]
    transactions.sort(key=lambda row: (row["date"], row["id"]))
    return {
        "version": DATA_VERSION,
        "settings": {"currency": "USD"},
        "categories": [dict(category) for category in DEFAULT_CATEGORIES],
        "transactions": transactions,
        "budgets": budgets,
    }

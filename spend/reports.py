"""Math on expenses: no printing, no SQL.

Takes a list of Expense objects and returns numbers, so it can be tested
with a hand-made list and no database.
"""
from collections import defaultdict
from decimal import Decimal

from .models import Expense


def totals_by_category(expenses: list[Expense]) -> dict[str, Decimal]:
    """{"food": Decimal("180.00"), "transport": Decimal("90.00"), ...}"""
    totals: dict[str, Decimal] = defaultdict(Decimal)   # missing key starts at Decimal("0")
    for e in expenses:
        totals[e.category] += e.amount
    return dict(totals)


def category_report(expenses: list[Expense]) -> list[tuple[str, Decimal, Decimal]]:
    """Rows of (category, total, percent), biggest total first.

    Ties are broken by category name so the order is always the same.
    """
    totals = totals_by_category(expenses)
    grand_total = sum(totals.values(), Decimal("0"))
    if grand_total == 0:          # no expenses: avoid dividing by zero
        return []
    rows = [(cat, total, total / grand_total * 100) for cat, total in totals.items()]
    return sorted(rows, key=lambda row: (-row[1], row[0]))

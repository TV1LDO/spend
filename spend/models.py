"""What an expense is, and the rules it must follow.

The amount must be greater than 0 and the category must not be empty.
Anything else raises ValueError.
"""
import datetime
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation


@dataclass
class Expense:
    amount: Decimal
    category: str
    description: str = ""
    date: datetime.date = field(default_factory=datetime.date.today)
    id: int | None = None

    def __post_init__(self):
        # str() first, so a float like 0.1 becomes exactly Decimal("0.1")
        try:
            self.amount = Decimal(str(self.amount).strip())
        except InvalidOperation:
            # turn decimal's own error into the ValueError the rest of the program expects
            raise ValueError(f"Amount must be a number, got {self.amount!r}") from None
        if not self.amount.is_finite():
            # Decimal also accepts "NaN" and "Infinity" - not real amounts of money
            raise ValueError("Amount must be a finite number")
        if self.amount <= 0:
            raise ValueError("Amount must be greater than 0")

        self.category = self.category.strip().lower()
        if not self.category:
            raise ValueError("Category must not be empty")

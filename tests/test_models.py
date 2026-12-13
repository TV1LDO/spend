import datetime
from decimal import Decimal

import pytest

from spend.models import Expense


def test_valid_expense_is_normalized():
    e = Expense(amount=" 12.50 ", category="  Food ")
    assert e.amount == Decimal("12.50")
    assert e.category == "food"
    assert e.description == ""
    assert e.date == datetime.date.today()
    assert e.id is None


def test_float_amount_becomes_exact_decimal():
    assert Expense(amount=0.1, category="food").amount == Decimal("0.1")


def test_each_expense_gets_todays_date_not_a_shared_one():
    a, b = Expense(1, "x"), Expense(2, "y")
    assert a.date == b.date == datetime.date.today()


@pytest.mark.parametrize("amount", [0, -5, "-0.01"])
def test_amount_must_be_positive(amount):
    with pytest.raises(ValueError, match="greater than 0"):
        Expense(amount=amount, category="food")


@pytest.mark.parametrize("amount", ["abc", "", "12,50"])
def test_amount_must_be_a_number(amount):
    with pytest.raises(ValueError, match="must be a number"):
        Expense(amount=amount, category="food")


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "-Infinity"])
def test_amount_must_be_finite(amount):
    with pytest.raises(ValueError):
        Expense(amount=amount, category="food")


@pytest.mark.parametrize("category", ["", "   "])
def test_category_must_not_be_empty(category):
    with pytest.raises(ValueError, match="Category"):
        Expense(amount=5, category=category)

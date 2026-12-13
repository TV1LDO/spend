from decimal import Decimal

from spend.models import Expense
from spend.reports import category_report, totals_by_category


def test_totals_by_category():
    es = [Expense("30", "food"), Expense("10", "transport"), Expense("60.50", "Food")]
    assert totals_by_category(es) == {"food": Decimal("90.50"), "transport": Decimal("10")}


def test_report_sorted_biggest_first_with_percentages():
    es = [Expense("10", "transport"), Expense("30", "food"), Expense("60", "food")]
    assert category_report(es) == [
        ("food", Decimal("90"), Decimal("90")),
        ("transport", Decimal("10"), Decimal("10")),
    ]


def test_ties_are_sorted_by_name():
    es = [Expense(5, "b"), Expense(5, "a")]
    assert [row[0] for row in category_report(es)] == ["a", "b"]


def test_empty_report():
    assert category_report([]) == []
    assert totals_by_category([]) == {}

import datetime
from decimal import Decimal

from spend.models import Expense
from spend.storage import add_expense, connect, delete_expense, list_expenses


def test_add_assigns_ids(conn):
    first = add_expense(conn, Expense("12.50", "food"))
    second = add_expense(conn, Expense("3", "coffee"))
    assert (first.id, second.id) == (1, 2)


def test_round_trip_keeps_every_field_exact(conn):
    original = Expense("0.10", "Food", "Lunch", datetime.date(2026, 12, 1))
    add_expense(conn, original)
    [loaded] = list_expenses(conn)
    assert loaded == original                 # dataclasses compare field by field
    assert loaded.amount == Decimal("0.10")   # no float rounding


def test_list_is_oldest_first(conn):
    add_expense(conn, Expense(1, "a", date=datetime.date(2026, 12, 5)))
    add_expense(conn, Expense(2, "b", date=datetime.date(2026, 11, 1)))
    add_expense(conn, Expense(3, "c", date=datetime.date(2026, 12, 5)))
    assert [e.category for e in list_expenses(conn)] == ["b", "a", "c"]


def test_list_filters_by_month(conn):
    add_expense(conn, Expense(1, "nov", date=datetime.date(2026, 11, 30)))
    add_expense(conn, Expense(2, "dec", date=datetime.date(2026, 12, 1)))
    add_expense(conn, Expense(3, "old", date=datetime.date(2025, 12, 1)))
    assert [e.category for e in list_expenses(conn, "2026-12")] == ["dec"]
    assert list_expenses(conn, "2024-01") == []


def test_delete(conn):
    e = add_expense(conn, Expense(5, "food"))
    assert delete_expense(conn, e.id) is True
    assert delete_expense(conn, e.id) is False      # already gone
    assert list_expenses(conn) == []


def test_data_survives_reopening_the_file(tmp_path):
    path = tmp_path / "test.db"                      # tmp_path: a temporary folder from pytest
    c = connect(str(path))
    add_expense(c, Expense(7, "coffee"))
    c.close()
    assert [e.amount for e in list_expenses(connect(str(path)))] == [Decimal("7")]

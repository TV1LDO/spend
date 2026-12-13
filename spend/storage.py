"""Saving and loading expenses in SQLite.

This is the only file that knows SQL exists: the rest of the program
passes Expense objects in and gets Expense objects back.
"""
import datetime
import sqlite3
from decimal import Decimal

from .models import Expense

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    amount      TEXT    NOT NULL,          -- Decimal stored as text, e.g. '12.50'
    category    TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    date        TEXT    NOT NULL           -- ISO format, e.g. '2026-12-13'
)
"""


def connect(path: str = "expenses.db") -> sqlite3.Connection:
    """Open the database and create the table if it doesn't exist yet."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row   # rows can be read by column name: row["amount"]
    with conn:
        conn.execute(SCHEMA)
    return conn


def _row_to_expense(row: sqlite3.Row) -> Expense:
    """Turn one database row back into an Expense object."""
    return Expense(
        id=row["id"],
        amount=Decimal(row["amount"]),
        category=row["category"],
        description=row["description"],
        date=datetime.date.fromisoformat(row["date"]),
    )


def add_expense(conn: sqlite3.Connection, expense: Expense) -> Expense:
    """Insert the expense and return it with its new id filled in."""
    with conn:   # commits at the end, or rolls back if something fails
        cursor = conn.execute(
            "INSERT INTO expenses (amount, category, description, date) VALUES (?, ?, ?, ?)",
            (str(expense.amount), expense.category, expense.description, expense.date.isoformat()),
        )
    expense.id = cursor.lastrowid
    return expense


def list_expenses(conn: sqlite3.Connection, month: str | None = None) -> list[Expense]:
    """All expenses, oldest first. If month="2026-12", only December 2026."""
    if month:
        rows = conn.execute(
            "SELECT * FROM expenses WHERE strftime('%Y-%m', date) = ? ORDER BY date, id",
            (month,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM expenses ORDER BY date, id").fetchall()
    return [_row_to_expense(row) for row in rows]


def delete_expense(conn: sqlite3.Connection, expense_id: int) -> bool:
    """Delete by id. True if something was deleted, False if the id didn't exist."""
    with conn:
        cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    return cursor.rowcount > 0

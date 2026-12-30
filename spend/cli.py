"""Command-line interface:  python -m spend <command> ..."""
import argparse
import csv
import datetime
import sys

from .importer import load_own_words, only_new, read_expenses
from .models import Expense
from .storage import connect, add_expense, list_expenses, delete_expense
from .reports import category_report


def parse_date(text: str) -> datetime.date:
    """'2026-12-13' -> date, with an error message the user can act on."""
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"Invalid date {text!r}, use YYYY-MM-DD (e.g. 2026-12-13)") from None


def check_month(text: str) -> str:
    """Accept only 'YYYY-MM', so a typo like '2026-1' doesn't silently match nothing."""
    try:
        datetime.datetime.strptime(text, "%Y-%m")
    except ValueError:
        raise ValueError(f"Invalid month {text!r}, use YYYY-MM (e.g. 2026-12)") from None
    if len(text) != 7:
        raise ValueError(f"Invalid month {text!r}, use YYYY-MM (e.g. 2026-12)")
    return text


def format_expense(e: Expense) -> str:
    """One expense as one aligned line of text."""
    return f"{e.id:>4}  {e.date}  {e.amount:>10.2f}  {e.category:<12} {e.description}".rstrip()


def cmd_add(conn, args) -> int:
    date = parse_date(args.date) if args.date else datetime.date.today()
    expense = Expense(
        amount=args.amount,
        category=args.category,
        description=args.description,
        date=date,
    )
    expense = add_expense(conn, expense)
    print(f"Added #{expense.id}: {expense.amount:.2f} {expense.category} ({expense.date}) {expense.description}".rstrip())
    return 0


def cmd_list(conn, args) -> int:
    month = check_month(args.month) if args.month else None
    expenses = list_expenses(conn, month)
    if not expenses:
        print("No expenses.")
        return 0
    print(f"{'ID':>4}  {'DATE':<10}  {'AMOUNT':>10}  {'CATEGORY':<12} DESCRIPTION")
    for e in expenses:
        print(format_expense(e))
    total = sum(e.amount for e in expenses)
    print(f"{'':>4}  {'TOTAL':<10}  {total:>10.2f}")
    return 0


def cmd_report(conn, args) -> int:
    month = check_month(args.month) if args.month else None
    rows = category_report(list_expenses(conn, month))
    if not rows:
        print("No expenses.")
        return 0
    print(f"{'CATEGORY':<12} {'TOTAL':>10} {'SHARE':>10}")
    for category, total, percent in rows:
        print(f"{category:<12} {total:>10.2f} {percent:>9.1f}%")
    grand_total = sum(total for _, total, _ in rows)
    print(f"{'TOTAL':<12} {grand_total:>10.2f} {100:>9.1f}%")
    return 0


def cmd_export(conn, args) -> int:
    month = check_month(args.month) if args.month else None
    expenses = list_expenses(conn, month)
    # newline="" is required by the csv module; utf-8-sig lets Excel show Georgian letters
    with open(args.file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "date", "amount", "category", "description"])
        for e in expenses:
            writer.writerow([e.id, e.date.isoformat(), f"{e.amount:.2f}", e.category, e.description])
    print(f"Exported {len(expenses)} expenses to {args.file}")
    return 0


def cmd_import(conn, args) -> int:
    found = read_expenses(args.file, args.date_col, args.amount_col, args.desc_col, load_own_words())
    new = only_new(found, list_expenses(conn))
    if args.dry_run:
        for e in new:
            print(f"{e.date}  {e.amount:>10.2f}  {e.category:<14} {e.description}".rstrip())
        print(f"Would import {len(new)}, skip {len(found) - len(new)} already saved")
        return 0
    for e in new:
        add_expense(conn, e)
    print(f"Imported {len(new)}, skipped {len(found) - len(new)} already saved")
    return 0


def cmd_delete(conn, args) -> int:
    if delete_expense(conn, args.id):
        print(f"Deleted #{args.id}")
        return 0
    print(f"No expense with id {args.id}", file=sys.stderr)
    return 1


def build_parser():
    parser = argparse.ArgumentParser(
        prog="spend",
        description="A command-line expense tracker",
    )
    parser.add_argument(
        "--db",
        default="expenses.db",
        help="path to the database file (default: expenses.db)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="record a new expense")
    add.add_argument("amount", help="how much you spent, e.g. 12.50")
    add.add_argument("category", help="e.g. food, transport")
    add.add_argument("description", nargs="?", default="", help="optional note")
    add.add_argument("--date", help="YYYY-MM-DD (default: today)")
    add.set_defaults(func=cmd_add)

    lst = sub.add_parser("list", help="show expenses")
    lst.add_argument("--month", help="only this month, YYYY-MM")
    lst.set_defaults(func=cmd_list)

    report = sub.add_parser("report", help="totals by category")
    report.add_argument("--month", help="only this month, YYYY-MM")
    report.set_defaults(func=cmd_report)

    export = sub.add_parser("export", help="save expenses to a CSV file")
    export.add_argument("file", help="e.g. expenses.csv")
    export.add_argument("--month", help="only this month, YYYY-MM")
    export.set_defaults(func=cmd_export)

    imp = sub.add_parser("import", help="add expenses from a bank's CSV file")
    imp.add_argument("file", help="e.g. bank.csv")
    imp.add_argument("--date-col", default="date", help="name of the date column")
    imp.add_argument("--amount-col", default="amount", help="name of the amount column")
    imp.add_argument("--desc-col", default="description", help="name of the description column")
    imp.add_argument("--dry-run", action="store_true", help="show the result without saving")
    imp.set_defaults(func=cmd_import)

    delete = sub.add_parser("delete", help="delete an expense by id")
    delete.add_argument("id", type=int, help="the expense id shown by 'list'")
    delete.set_defaults(func=cmd_delete)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    # When output goes through a pipe on Windows, Georgian letters may not fit: print ? instead of crashing
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    conn = connect(args.db)
    try:
        return args.func(conn, args)
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    finally:
        conn.close()

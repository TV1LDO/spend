"""Read a bank's CSV file and turn its rows into Expense objects.

No printing and no SQL here: the file goes in, a list of expenses comes out.
"""
import csv
import datetime
import json
import os
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

from .models import Expense

OWN_WORDS_FILE = "my_categories.json"   # private: it is in .gitignore

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y")

# Words are checked first, from top to bottom. They must appear as whole words.
CATEGORY_WORDS = {
    "fees": ("საკომისიო", "transaction fee"),
    "snacks": ("georgian vending group",),   # drink and snack machines
    "eating out": ("pikniki", "wolt", "glovo", "glovoapp", "restaurant", "cafe"),
    "groceries": ("market", "supermarket", "bakery", "carrefour", "spar", "magniti", "nikora"),
    "transport": ("jetshr", "bolt", "taxi", "bus", "metro", "railway"),
    "car": ("borbalo",),   # an app for drivers: fines and parking
    "fuel": ("wisey", "gulf", "socar", "wissol", "lukoil", "rompetrol"),
    "subscriptions": ("netflix", "spotify", "youtube", "google", "apple.com"),
    "phone": ("magti", "silknet", "cellfie"),
    "utilities": ("ep georgia supply",),
    "education": ("საგანმანათლებლო",),
    "loan": ("ძირითადი თანხის დაფარვა", "პროცენტის დაფარვა"),
    "insurance": ("სიცოცხლის დაზღვევა",),
    "cash": ("atm cash",),
}

# Card payments often carry an MCC: a standard 4-digit code for the type of shop.
MCC_CATEGORIES = {
    "groceries": ("5411", "5441", "5451", "5462", "5499"),
    "eating out": ("5811", "5812", "5813", "5814"),
    "transport": ("4111", "4121", "4131"),
    "fuel": ("5541", "5542"),
    "car": ("5533", "7523", "7531", "7542"),
    "health": ("5912",),
    "shopping": ("5045", "5169", "5200", "5039", "5261", "5311", "5399", "5651", "5691",
                 "5699", "5732", "5941", "5943", "5993"),
    "subscriptions": ("5734", "5816", "5817", "5818", "7372"),
    "fun": ("7932",),
}

# Checked last, because a card payment can also mention a currency conversion.
TRANSFER_WORDS = {
    "own money": ("საკუთარ ანგარიშზე გადარიცხვა", "კონვერტაცია"),
    "transfers": ("პირადი გადარიცხვა", "თანხის გაგზავნა", "private transfer"),
}


def parse_date(text: str) -> datetime.date:
    """Accept 2026-12-30, 30/12/2026 and 30.12.2026 (day first)."""
    for fmt in DATE_FORMATS:
        try:
            return datetime.datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date {text!r}")


def parse_amount(text: str) -> Decimal:
    """Accept 12.50, 12,50, 1,234.56, 1.234,56, 1,234 and -12.50."""
    clean = text.strip().replace(" ", "").replace("\u00a0", "")
    if "," in clean and "." in clean:
        # Both are present: the last one is the decimal separator.
        thousands = "," if clean.rfind(".") > clean.rfind(",") else "."
        clean = clean.replace(thousands, "")
    elif re.fullmatch(r"-?[1-9]\d{0,2}([.,]\d{3})+", clean):
        # Money has two decimals at most, so 1,234 means 1234.
        clean = clean.replace(",", "").replace(".", "")
    clean = clean.replace(",", ".")
    try:
        amount = Decimal(clean)
    except InvalidOperation:
        raise ValueError(f"Invalid amount {text!r}") from None
    if not amount.is_finite():
        raise ValueError(f"Invalid amount {text!r}")
    return amount


def match_words(text: str, categories: dict) -> str | None:
    """Return the first category that has one of its words in the text."""
    for category, words in categories.items():
        # No letter may touch the word, so "bus" does not match "business"
        if any(re.search(rf"(?<!\w){re.escape(word.lower())}(?!\w)", text) for word in words):
            return category
    return None


def match_mcc(text: str) -> str | None:
    """Find 'MCC: 5411' in the text and return the category of that code."""
    found = re.search(r"\bmcc:\s*(\d{4})\b", text)
    if found:
        for category, codes in MCC_CATEGORIES.items():
            if found[1] in codes:
                return category
    return None


def load_own_words(path: str = OWN_WORDS_FILE) -> dict:
    """Read your private rules, e.g. {"rent": ["room 12"]}. No file means no rules."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8-sig") as f:
        try:
            rules = json.load(f)
        except ValueError as e:
            raise ValueError(f"{path} is not valid JSON: {e}") from None
    if not isinstance(rules, dict) or not all(
            isinstance(words, list) and all(isinstance(w, str) for w in words) for words in rules.values()):
        raise ValueError(f'{path} must look like {{"rent": ["room 12"]}}')
    return rules


def guess_category(description: str, own_words: dict | None = None) -> str:
    """Your own words first, then known words, the shop's MCC code, transfers, or 'other'."""
    text = description.lower()
    return (match_words(text, own_words or {})
            or match_words(text, CATEGORY_WORDS)
            or match_mcc(text)
            or match_words(text, TRANSFER_WORDS)
            or "other")


def read_expenses(path: str, date_col="date", amount_col="amount",
                  desc_col="description", own_words=None) -> list[Expense]:
    """Read every expense in the file. One bad row stops the whole import.

    If the file has negative amounts, those are the expenses and positive
    amounts are income, which is skipped. Otherwise every row is an expense.
    Rows with an empty amount are skipped.
    """
    try:
        return _read(path, date_col, amount_col, desc_col, own_words)
    except UnicodeDecodeError:
        raise ValueError("The file is not UTF-8 text. In Excel, save it as 'CSV UTF-8'") from None


def _read(path, date_col, amount_col, desc_col, own_words) -> list[Expense]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        header = f.readline()
        f.seek(0)
        delimiter = ";" if header.count(";") > header.count(",") else ","
        reader = csv.DictReader(f, delimiter=delimiter)
        columns = reader.fieldnames or []
        for name in (date_col, amount_col, desc_col):
            if name not in columns:
                raise ValueError(f"No column {name!r} in the file. Columns: {', '.join(columns)}")

        rows = []
        for number, row in enumerate(reader):
            if number == 0 and not re.search(r"\d", (row[date_col] or "") + (row[amount_col] or "")):
                continue   # some banks repeat the column names in a second language
            if not (row[amount_col] or "").strip():
                continue   # a "money out" column is empty when money came in
            try:
                rows.append((
                    parse_date(row[date_col] or ""),
                    parse_amount(row[amount_col]),
                    (row[desc_col] or "").strip(),
                    (row.get("category") or "").strip(),
                ))
            except ValueError as e:
                raise ValueError(f"Line {reader.line_num}: {e}") from None

    has_negative = any(amount < 0 for _, amount, _, _ in rows)
    expenses = []
    for date, amount, description, category in rows:
        if amount == 0 or (has_negative and amount > 0):
            continue
        expenses.append(Expense(
            amount=abs(amount),
            category=category or guess_category(description, own_words),
            description=description,
            date=date,
        ))
    return expenses


def only_new(expenses: list[Expense], saved: list[Expense]) -> list[Expense]:
    """Leave out expenses that are already saved, so importing twice is safe.

    Counting matters: two equal coffees on one day are two real expenses.
    """
    already = Counter((e.date, e.amount, e.description) for e in saved)
    new = []
    for e in expenses:
        key = (e.date, e.amount, e.description)
        if already[key] > 0:
            already[key] -= 1
        else:
            new.append(e)
    return new

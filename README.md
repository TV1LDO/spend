# spend

A command-line expense tracker written in Python. Record what you spend, see it by month, and get a breakdown by category.

```
> spend add 12.50 food "Lunch at university"
Added #1: 12.50 food (2026-12-13) Lunch at university

> spend report --month 2026-12
CATEGORY          TOTAL      SHARE
food              90.00      80.1%
coffee            12.35      11.0%
transport         10.00       8.9%
TOTAL            112.35     100.0%
```

## Features

- Add, list and delete expenses from the terminal
- Import from a bank's CSV file, with automatic categories and no duplicates
- Monthly reports with totals and percentages per category
- CSV export (opens in Excel, Georgian text included)
- Exact money math with `Decimal` (no float rounding errors like `0.1 + 0.2 = 0.30000000000000004`)
- Clear error messages for bad input, never a traceback
- Data stored locally in a single SQLite file
- 74 automated tests with pytest

## Installation

Requires Python 3.10 or newer.

```bash
git clone https://github.com/TV1LDO/spend.git
cd spend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

This installs the `spend` command.

## Usage

| Command | What it does |
|---|---|
| `spend add AMOUNT CATEGORY [DESCRIPTION] [--date YYYY-MM-DD]` | Record an expense (date defaults to today) |
| `spend list [--month YYYY-MM]` | Show expenses, oldest first, with a total |
| `spend report [--month YYYY-MM]` | Totals and share per category, biggest first |
| `spend export FILE.csv [--month YYYY-MM]` | Save expenses to a CSV file |
| `spend import FILE.csv [--dry-run]` | Add expenses from a bank's CSV file |
| `spend delete ID` | Delete an expense by its id |

To use a different database file, put `--db PATH` before the command (default: `expenses.db` in the current folder):

```bash
spend --db my.db add 5 food
```

`example.csv` shows what an export looks like (made-up data).

## Importing from a bank

```bash
spend import bank.csv --date-col Date --amount-col Amount --desc-col Details --dry-run
```

`--dry-run` shows what would be added. Remove it to save.

- The three `--...-col` options are the column names in your file. The defaults are `date`, `amount` and `description`.
- Dates can be `2026-12-30`, `30/12/2026` or `30.12.2026`.
- If the file has negative amounts, those are the expenses, and income is skipped.
- If money out and money in are separate columns, use the money out column as `--amount-col`.
- Categories come from words in the description (`CATEGORY_WORDS` in `importer.py`), then from the shop's MCC code if the bank includes it (`MCC_CATEGORIES`), or `other` if nothing matches.
- For your own rules, make a file `my_categories.json` in the folder where you run `spend`, e.g. `{"rent": ["room 12"]}`. These rules are checked first, and git ignores the file.
- Importing the same file twice adds nothing the second time.

## Project structure

```
spend/
  models.py    Expense dataclass and validation
  storage.py   SQLite: connect, add, list, delete (the only file with SQL)
  importer.py  bank CSV: read rows, guess categories, skip duplicates
  reports.py   totals by category (pure functions, no I/O)
  cli.py       argparse commands and output formatting
tests/         pytest tests for every layer, plus end-to-end CLI tests
```

Each layer only depends on the ones below it, so the storage or the interface can be replaced without touching the rest.

## Running the tests

```bash
python -m pytest -v
```

## License

MIT

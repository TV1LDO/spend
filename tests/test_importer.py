"""Importing a bank's CSV file."""
import datetime
import os
import subprocess
import sys
from decimal import Decimal

import pytest

from spend.cli import main
from spend.importer import guess_category, parse_amount, parse_date, read_expenses

BANK = """Date;Details;Amount
01/12/2026;Carrefour Kutaisi;-48,90
02/12/2026;Salary;1.500,00
03/12/2026;Coffee;-3,20
03/12/2026;Coffee;-3,20
"""


@pytest.fixture
def bank_file(tmp_path):
    path = tmp_path / "bank.csv"
    path.write_text(BANK, encoding="utf-8")
    return str(path)


@pytest.mark.parametrize("text, expected", [
    ("12.50", "12.50"), ("12,50", "12.50"), ("-12.50", "-12.50"),
    ("1,234.56", "1234.56"), ("1.234,56", "1234.56"), ("1 234,56", "1234.56"),
    ("1,234", "1234"), ("0.50", "0.50"),
])
def test_parse_amount(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["2026-12-30", "30/12/2026", "30.12.2026"])
def test_parse_date(text):
    assert parse_date(text) == datetime.date(2026, 12, 30)


def test_guess_category():
    assert guess_category("CARREFOUR Kutaisi") == "groceries"
    assert guess_category("Bolt ride") == "transport"
    assert guess_category("Something else") == "other"
    assert guess_category("Business lunch") == "other"   # "bus" is only part of a word


def test_reads_expenses_and_skips_income(bank_file):
    expenses = read_expenses(bank_file, "Date", "Amount", "Details")
    assert [(e.amount, e.category) for e in expenses] == [
        (Decimal("48.90"), "groceries"), (Decimal("3.20"), "other"), (Decimal("3.20"), "other")]


def run_import(tmp_path, capsys, file, *extra):
    code = main(["--db", str(tmp_path / "t.db"), "import", file,
                 "--date-col", "Date", "--amount-col", "Amount", "--desc-col", "Details", *extra])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_importing_twice_adds_nothing(tmp_path, capsys, bank_file):
    assert "Imported 3, skipped 0" in run_import(tmp_path, capsys, bank_file)[1]
    assert "Imported 0, skipped 3" in run_import(tmp_path, capsys, bank_file)[1]


def test_dry_run_saves_nothing(tmp_path, capsys, bank_file):
    assert "Would import 3" in run_import(tmp_path, capsys, bank_file, "--dry-run")[1]
    assert "Imported 3" in run_import(tmp_path, capsys, bank_file)[1]


def test_bad_row_saves_nothing(tmp_path, capsys):
    file = tmp_path / "bad.csv"
    file.write_text("Date,Details,Amount\n2026-12-01,Tea,-2.00\n2026-12-02,Cake,abc\n", encoding="utf-8")
    code, _, err = run_import(tmp_path, capsys, str(file))
    assert code == 1 and "Line 3: Invalid amount 'abc'" in err
    main(["--db", str(tmp_path / "t.db"), "list"])
    assert "No expenses." in capsys.readouterr().out


def test_missing_column_is_clean_error(tmp_path, capsys, bank_file):
    code = main(["--db", str(tmp_path / "t.db"), "import", bank_file])
    assert code == 1 and "No column 'date'" in capsys.readouterr().err


def test_own_export_can_be_imported(tmp_path, capsys):
    out = str(tmp_path / "out.csv")
    main(["--db", str(tmp_path / "a.db"), "add", "5", "gifts", "ყვავილები", "--date", "2026-12-01"])
    main(["--db", str(tmp_path / "a.db"), "export", out])
    main(["--db", str(tmp_path / "b.db"), "import", out])
    main(["--db", str(tmp_path / "b.db"), "list"])
    text = capsys.readouterr().out
    assert "Imported 1" in text and "gifts" in text.split("Imported 1")[1]


def test_excel_file_gives_clean_error(tmp_path, capsys):
    file = tmp_path / "bank.xlsx"
    file.write_bytes(b"PK\x03\x04\xff\xfe")
    code = main(["--db", str(tmp_path / "t.db"), "import", str(file)])
    assert code == 1 and "not UTF-8" in capsys.readouterr().err


def test_separate_money_out_column(tmp_path):
    """Some banks have one column for money out and another for money in."""
    file = tmp_path / "bank.csv"
    file.write_text("თარიღი,დანიშნულება,გასული თანხა,შემოსული თანხა\n"
                    "01/12/2026,Carrefour,48.90,\n"
                    "02/12/2026,ხელფასი,,1500.00\n", encoding="utf-8")
    expenses = read_expenses(str(file), "თარიღი", "გასული თანხა", "დანიშნულება")
    assert [(e.amount, e.description) for e in expenses] == [(Decimal("48.90"), "Carrefour")]


def test_second_header_line_is_skipped(tmp_path):
    """Some Georgian banks write the column names in Georgian, then again in English."""
    file = tmp_path / "bank.csv"
    file.write_text("თარიღი,დანიშნულება,გასული თანხა\n"
                    "Date,Description,Paid Out\n"
                    "01/12/2026,Carrefour,48.90\n", encoding="utf-8")
    expenses = read_expenses(str(file), "თარიღი", "გასული თანხა", "დანიშნულება")
    assert [e.description for e in expenses] == ["Carrefour"]


@pytest.mark.parametrize("description, expected", [
    ("POS - PSP 1, 4.00 GEL, MCC: 5912, MC", "health"),            # the shop code decides
    ("POS - FLT*GLOVOAPP, 9.00 GEL, MCC: 4215", "eating out"),     # the shop name decides
    ("POS - GEORGIAN VENDING GROUP, 1.00 GEL, MCC: 5814", "snacks"),
    ("POS - Shps pikniki jgupi, 5.00 GEL, MCC: 5499", "eating out"),
    ("POS - APP, 0.50 GEL, კონვერტაცია, MCC: 7372", "subscriptions"),
    ("კონვერტაცია", "own money"),
    ("Unlimited internet (magti);თანხა:2.00", "phone"),
    ("საკომისიო: Unlimited internet (magti);თანხა:2.00", "fees"),
    ("პირადი გადარიცხვა", "transfers"),
    ("POS - SHOP, 1.00 GEL, MCC: 9999", "other"),
])
def test_bank_descriptions(description, expected):
    assert guess_category(description) == expected


def test_georgian_text_through_an_old_windows_pipe(tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    db = str(tmp_path / "t.db")
    result = subprocess.run([sys.executable, "-m", "spend", "--db", db, "add", "5", "gifts", "ყვავილი"],
                            capture_output=True, env=env)
    assert result.returncode == 0 and b"Added #1" in result.stdout


def test_own_words_come_first(tmp_path, capsys, monkeypatch, bank_file):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "my_categories.json").write_text('{"rent": ["Carrefour"]}', encoding="utf-8")
    assert "rent" in run_import(tmp_path, capsys, bank_file, "--dry-run")[1]


@pytest.mark.parametrize("text", ["{broken", '["rent"]', '{"rent": "room 12"}'])
def test_bad_own_words_file_is_clean_error(tmp_path, capsys, monkeypatch, bank_file, text):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "my_categories.json").write_text(text, encoding="utf-8")
    code, _, err = run_import(tmp_path, capsys, bank_file)
    assert code == 1 and "my_categories.json" in err

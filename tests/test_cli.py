"""End-to-end: call main() the way the terminal would, with a temporary database."""
import datetime

import pytest

from spend.cli import main


@pytest.fixture
def run(tmp_path, capsys):
    """run("add", "5", "food") -> (exit_code, stdout, stderr)"""
    db = str(tmp_path / "test.db")

    def _run(*args):
        code = main(["--db", db, *args])
        out = capsys.readouterr()
        return code, out.out, out.err
    return _run


def test_add_then_list(run):
    code, out, _ = run("add", "12.50", "Food", "Lunch", "--date", "2026-12-01")
    assert code == 0 and out.strip() == "Added #1: 12.50 food (2026-12-01) Lunch"
    code, out, _ = run("list")
    assert "Lunch" in out and "TOTAL" in out and "12.50" in out


def test_add_defaults_to_today(run):
    run("add", "3", "coffee")
    _, out, _ = run("list", "--month", datetime.date.today().strftime("%Y-%m"))
    assert "coffee" in out


def test_list_empty(run):
    assert run("list")[1].strip() == "No expenses."


def test_report(run):
    run("add", "30", "food"); run("add", "10", "transport"); run("add", "60", "food")
    code, out, _ = run("report")
    lines = out.splitlines()
    assert code == 0
    assert lines[1].split() == ["food", "90.00", "90.0%"]
    assert lines[2].split() == ["transport", "10.00", "10.0%"]
    assert lines[-1].split() == ["TOTAL", "100.00", "100.0%"]


def test_delete(run):
    run("add", "5", "food")
    assert run("delete", "1")[:2] == (0, "Deleted #1\n")
    code, _, err = run("delete", "1")
    assert code == 1 and "No expense with id 1" in err


@pytest.mark.parametrize("args, message", [
    (["add", "-5", "food"], "greater than 0"),
    (["add", "abc", "food"], "must be a number"),
    (["add", "5", "   "], "Category must not be empty"),
    (["add", "5", "food", "--date", "2026-13-45"], "Invalid date"),
    (["list", "--month", "2026-1"], "Invalid month"),
    (["report", "--month", "2026-13"], "Invalid month"),
])
def test_bad_input_gives_clean_error(run, args, message):
    code, out, err = run(*args)
    assert code == 1
    assert err.startswith("Error:") and message in err
    assert "Traceback" not in err


def test_argparse_rejects_non_integer_id(run):
    with pytest.raises(SystemExit) as exc:   # argparse exits with code 2 on usage errors
        run("delete", "abc")
    assert exc.value.code == 2


def test_export_csv(run, tmp_path):
    import csv
    run("add", "12.5", "food", "ხაჭაპური", "--date", "2026-12-01")
    run("add", "3", "coffee", "--date", "2026-11-02")
    out_file = tmp_path / "out.csv"
    code, out, _ = run("export", str(out_file), "--month", "2026-12")
    assert code == 0 and "Exported 1 expenses" in out
    with open(out_file, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows == [["id", "date", "amount", "category", "description"],
                    ["1", "2026-12-01", "12.50", "food", "ხაჭაპური"]]


def test_export_to_missing_folder_is_clean_error(run, tmp_path):
    code, _, err = run("export", str(tmp_path / "no" / "such" / "dir.csv"))
    assert code == 1 and err.startswith("Error:")

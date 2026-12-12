import sys, subprocess
sys.path.insert(0, "/app")
from inventory.items import Item
from inventory.pricing import apply_discount, format_money
from inventory.report import low_stock, summary


def test_visible_pass():
    r = subprocess.run(["python", "-m", "pytest", "tests_visible", "-q", "-p", "no:cacheprovider"], cwd="/app", capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_total_hidden():
    assert Item("x", "X", 199, 3).total_cents() == 597
    assert Item("x", "X", 199, 0).total_cents() == 0


def test_discount_hidden():
    assert apply_discount(1999, 15) == 1699   # 1699.15 -> 1699
    assert apply_discount(101, 50) == 51      # 50.5 -> 51 (half up)
    assert apply_discount(0, 10) == 0
    assert apply_discount(500, 0) == 500


def test_format_hidden():
    assert format_money(5) == "$0.05"
    assert format_money(100) == "$1.00"
    assert format_money(-5) == "-$0.05"
    assert format_money(0) == "$0.00"


def test_low_stock_hidden():
    items = [Item("z", "Z", 1, 3), Item("y", "Y", 1, 3), Item("x", "X", 1, 4), Item("w", "W", 1, 0)]
    assert low_stock(items, 4) == ["w", "y", "z"]
    assert low_stock(items, 0) == []


def test_summary_hidden():
    assert summary([]) == "0 items, total $0.00"
    assert summary([Item("a", "A", 101, 3)]) == "1 items, total $3.03"

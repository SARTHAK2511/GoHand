import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from inventory.items import Item
from inventory.pricing import apply_discount, format_money
from inventory.report import low_stock, summary


def test_total():
    assert Item("a", "A", 250, 4).total_cents() == 1000


def test_discount():
    assert apply_discount(1000, 10) == 900
    assert apply_discount(999, 50) == 500


def test_format():
    assert format_money(12345) == "$123.45"
    assert format_money(-250) == "-$2.50"


def test_low_stock():
    items = [Item("b", "B", 1, 2), Item("a", "A", 1, 5), Item("c", "C", 1, 9)]
    assert low_stock(items, 5) == ["b"]


def test_summary():
    assert summary([Item("a", "A", 250, 4), Item("b", "B", 5, 1)]) == "2 items, total $10.05"

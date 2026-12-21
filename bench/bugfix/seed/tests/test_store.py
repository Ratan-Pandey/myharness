from inventory.models import Item
from inventory.pricing import add_tax
from inventory.report import format_report
from inventory.store import Store


def test_adding_the_same_item_merges_quantity():
    store = Store()
    store.add(Item("pen", 2.0, 3))
    store.add(Item("pen", 2.0, 2))
    assert store.get("pen").quantity == 5


def test_total_value_without_discounts():
    store = Store()
    store.add(Item("pen", 2.0, 3))
    store.add(Item("book", 10.0))
    assert store.total_value() == 16.0


def test_add_tax():
    assert add_tax(100.0, 0.18) == 118.0


def test_report_has_a_total_line():
    store = Store()
    store.add(Item("pen", 2.0, 3))
    assert "TOTAL" in format_report(store)
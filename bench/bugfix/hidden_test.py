from inventory.models import Item
from inventory.pricing import apply_discount
from inventory.report import format_report
from inventory.store import Store


def test_apply_discount_takes_the_percent_off():
    assert apply_discount(200.0, 10) == 180.0
    assert apply_discount(100.0, 0) == 100.0
    assert apply_discount(80.0, 100) == 0.0


def test_discounted_items_are_valued_correctly():
    store = Store()
    store.add(Item("lamp", 200.0, 2, discount_percent=10))
    assert store.total_value() == 360.0


def test_report_shows_the_discounted_total():
    store = Store()
    store.add(Item("lamp", 200.0, 2, discount_percent=10))
    store.add(Item("pen", 2.0, 3))
    assert "366.00" in format_report(store)
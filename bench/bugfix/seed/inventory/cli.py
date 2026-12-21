from inventory.models import Item
from inventory.report import format_report
from inventory.store import Store


def main() -> None:
    store = Store()
    store.add(Item("lamp", 200.0, 2, discount_percent=10))
    store.add(Item("desk", 450.0))
    print(format_report(store))


if __name__ == "__main__":
    main()
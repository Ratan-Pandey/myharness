from inventory.models import Item
from inventory.pricing import apply_discount


class Store:
    def __init__(self) -> None:
        self._items: dict[str, Item] = {}

    def add(self, item: Item) -> None:
        if item.name in self._items:
            self._items[item.name].quantity += item.quantity
        else:
            self._items[item.name] = item

    def get(self, name: str) -> Item:
        return self._items[name]

    def items(self) -> list[Item]:
        return sorted(self._items.values(), key=lambda i: i.name)

    def line_total(self, item: Item) -> float:
        if item.discount_percent:
            unit = apply_discount(item.price, item.discount_percent)
        else:
            unit = item.price
        return round(unit * item.quantity, 2)

    def total_value(self) -> float:
        return round(sum(self.line_total(i) for i in self.items()), 2)
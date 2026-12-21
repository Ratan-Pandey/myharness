from dataclasses import dataclass


@dataclass
class Item:
    name: str
    price: float
    quantity: int = 1
    discount_percent: float = 0.0
"""Create the 30-file project used to test context handling.

Usage: python bench/context/prepare.py LABEL [--runs-dir C:/dev/runs]

The files are generated, so the repository stays small and every run starts the same.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# name, what it does, the unrounded expression
RULES = [
    ("airport_fee", "Airport delivery adds 4.5 percent.", "amount * 1.045"),
    ("bulk_discount", "Bulk orders get 7.5 percent off.", "amount * 0.925"),
    ("card_fee", "Card payments add 2.25 percent.", "amount * 1.0225"),
    ("clearance", "Clearance items get 33 percent off.", "amount * 0.67"),
    ("corporate", "Company accounts get 12.5 percent off.", "amount * 0.875"),
    ("eco_levy", "The eco levy adds 1.75 percent.", "amount * 1.0175"),
    ("employee", "Staff get 18 percent off.", "amount * 0.82"),
    ("festival", "The festival sale takes 15.5 percent off.", "amount * 0.845"),
    ("gift_wrap", "Gift wrapping adds 3.5 percent.", "amount * 1.035"),
    ("gold_member", "Gold members get 11 percent off.", "amount * 0.89"),
    ("handling", "Handling adds 2.75 percent.", "amount * 1.0275"),
    ("insurance", "Insurance adds 1.25 percent.", "amount * 1.0125"),
    ("late_night", "Late night orders add 6.5 percent.", "amount * 1.065"),
    ("loyalty", "Returning buyers get 4.25 percent off.", "amount * 0.9575"),
    ("new_user", "New users get 9.5 percent off.", "amount * 0.905"),
    ("remote_area", "Remote areas add 8.75 percent.", "amount * 1.0875"),
    ("student", "Students get 13.5 percent off.", "amount * 0.865"),
    ("weekend", "Weekend orders add 3.25 percent.", "amount * 1.0325"),
    ("express", "Express delivery adds 14.5 percent.", "amount * 1.145"),
    ("fragile", "Fragile parcels add 5.75 percent.", "amount * 1.0575"),
    ("referral", "Referred buyers get 6.25 percent off.", "amount * 0.9375"),
    ("senior", "Senior citizens get 8.25 percent off.", "amount * 0.9175"),
    ("subscriber", "Subscribers get 5.5 percent off.", "amount * 0.945"),
    ("preorder", "Preorders get 3.75 percent off.", "amount * 0.9625"),
]

FIXED = {
    "README.md": "# Shop\n\nPrice rules live in shop/rules. Run tests with python -m pytest.\n",
    "shop/__init__.py": "",
    "shop/money.py": '''def round_money(value: float) -> float:
    """Money is kept to 2 decimals."""
    return round(value, 2)
''',
    "shop/models.py": '''from dataclasses import dataclass


@dataclass
class Line:
    name: str
    price: float
    quantity: int
''',
    "shop/cart.py": '''from shop.models import Line
from shop.money import round_money


class Cart:
    def __init__(self) -> None:
        self.lines: list[Line] = []

    def add(self, name: str, price: float, quantity: int = 1) -> None:
        self.lines.append(Line(name, price, quantity))

    def subtotal(self) -> float:
        return round_money(sum(line.price * line.quantity for line in self.lines))
''',
    "shop/shipping.py": '''FREE_FROM = 500.0
SHIPPING = 40.0


def shipping_for(subtotal: float) -> float:
    """Orders of 500.00 or more ship free."""
    if subtotal > FREE_FROM:
        return 0.0
    return SHIPPING
''',
    "shop/checkout.py": '''from shop.cart import Cart
from shop.money import round_money
from shop.registry import apply_rules
from shop.shipping import shipping_for


def total(cart: Cart, rules: list[str]) -> float:
    amount = apply_rules(cart.subtotal(), rules)
    return round_money(amount + shipping_for(cart.subtotal()))
''',
    "shop/receipt.py": '''from shop.cart import Cart
from shop.checkout import total


def receipt(cart: Cart, rules: list[str]) -> str:
    rows = [f"{line.quantity} x {line.name}" for line in cart.lines]
    return "\\n".join([*rows, f"TOTAL {total(cart, rules):.2f}"])
''',
    "tests/test_cart.py": '''from shop.cart import Cart
from shop.checkout import total


def test_subtotal():
    cart = Cart()
    cart.add("pen", 10.0, 3)
    assert cart.subtotal() == 30.0


def test_small_order_pays_shipping():
    cart = Cart()
    cart.add("pen", 100.0)
    assert total(cart, []) == 140.0
''',
    "tests/test_rules.py": '''from shop.registry import RULES, apply_rules


def test_every_rule_returns_a_positive_amount():
    for name in RULES:
        assert apply_rules(100.0, [name]) > 0
''',
}


# Ordinary documentation. It also makes each file a realistic size to read.
NOTES = (
    "    The amount is the running total after earlier rules, in rupees, and is never\n"
    "    negative. Rules are applied one after another in the order given by the caller,\n"
    "    so a percentage here works on the already adjusted total, not on the subtotal.\n"
    "    Shipping is decided separately from the cart subtotal and is added at the end.\n"
    "    Do not look up the customer here: the caller has already chosen the rules.\n"
)


def rule_module(description: str, expression: str) -> str:
    return (
        "from shop.money import round_money  # noqa: F401\n\n\n"
        f"def apply(amount: float) -> float:\n    \"\"\"{description}\n\n{NOTES}    \"\"\"\n"
        f"    return {expression}\n"
    )


def registry_module() -> str:
    names = [name for name, _, _ in RULES]
    imports = "".join(f"from shop.rules import {name}\n" for name in names)
    table = "".join(f'    "{name}": {name}.apply,\n' for name in names)
    return (
        f"{imports}\nRULES = {{\n{table}}}\n\n\n"
        "def apply_rules(amount: float, names: list[str]) -> float:\n"
        "    for name in names:\n        amount = RULES[name](amount)\n    return amount\n"
    )


def project_files() -> dict[str, str]:
    files = dict(FIXED)
    files["shop/registry.py"] = registry_module()
    files["shop/rules/__init__.py"] = ""
    for name, description, expression in RULES:
        files[f"shop/rules/{name}.py"] = rule_module(description, expression)
    return files


def create(target: Path) -> None:
    for name, text in project_files().items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--runs-dir", default="C:/dev/runs")
    args = parser.parse_args()
    target = Path(args.runs_dir) / args.label
    if target.exists():
        print(f"{target} already exists. Pick a new label so runs stay separate.")
        return 1
    create(target)
    print(f"workspace ready: {target} ({len(project_files())} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

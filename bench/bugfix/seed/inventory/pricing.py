def apply_discount(price: float, percent: float) -> float:
    """Return the price after taking `percent` percent off."""
    return round(price * (percent / 100), 2)


def add_tax(price: float, rate: float) -> float:
    """Return the price with tax added. `rate` is a fraction, e.g. 0.18 for 18%."""
    return round(price * (1 + rate), 2)
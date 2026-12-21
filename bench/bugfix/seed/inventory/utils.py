def slugify(name: str) -> str:
    """Make a short lowercase id from an item name."""
    return "-".join(name.lower().split())


def money(value: float) -> str:
    """Format a number as money text."""
    return f"{value:,.2f}"
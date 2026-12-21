from inventory.store import Store


def format_report(store: Store) -> str:
    lines = []
    for item in store.items():
        lines.append(f"{item.name:<12} x{item.quantity:<3} {store.line_total(item):>8.2f}")
    lines.append(f"{'TOTAL':<17} {store.total_value():>8.2f}")
    return "\n".join(lines)
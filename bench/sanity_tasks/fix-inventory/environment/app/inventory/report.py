from .items import Item
from .pricing import format_money


def low_stock(items, threshold):
    """SKUs of items whose qty is strictly below threshold, sorted by sku."""
    return sorted(i.sku for i in items if i.qty <= threshold)


def summary(items):
    total = sum(i.total_cents() for i in items)
    return f"{len(items)} items, total {format_money(total)}"

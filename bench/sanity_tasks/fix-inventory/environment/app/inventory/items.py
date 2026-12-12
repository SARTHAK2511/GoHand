class Item:
    def __init__(self, sku, name, price_cents, qty):
        self.sku = sku
        self.name = name
        self.price_cents = price_cents
        self.qty = qty

    def total_cents(self):
        # value of the stock held for this item
        return self.price_cents + self.qty

#!/bin/bash
cd /app/inventory
sed -i 's/return self.price_cents + self.qty/return self.price_cents * self.qty/' items.py
sed -i 's|return int(cents \* (100 - percent) / 100)|return (cents * (100 - percent) + 50) // 100|' pricing.py
sed -i 's|{cents // 100}.{cents % 100}|{cents // 100}.{cents % 100:02d}|' pricing.py
sed -i 's/i.qty <= threshold/i.qty < threshold/' report.py

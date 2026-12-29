"""A built-in, invented table of shop orders for trying the app. It is seeded, so every copy is identical."""
import csv
from datetime import date, timedelta
import math
from pathlib import Path
import random

NAME = 'sample_orders'
PRODUCTS = {'Laptop': (1100, .18), 'Phone': (650, .27), 'Tablet': (420, .16), 'Monitor': (260, .16), 'Headphones': (90, .23)}
REGIONS = {'North': .31, 'South': .24, 'East': .26, 'West': .19}
CHANNELS = {'Online': .5, 'Store': .35, 'Partner': .15}


def pick(rng, weights):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def write_sample(path, rows=5000, seed=7):
    """Two years of orders: growth, a November–December peak, and more returns on discounted orders."""
    rng = random.Random(seed); start = date(2024, 1, 1); days = 731; records = []
    demand = [(1 + .35 * d / days) * (1 + .3 * math.sin(2 * math.pi * (d - 230) / 365.25) + (.45 if (start + timedelta(d)).month in (11, 12) else 0)) for d in range(days)]
    for offset in sorted(rng.choices(range(days), weights=demand, k=rows)):
        product = pick(rng, {name: share for name, (_, share) in PRODUCTS.items()}); price = PRODUCTS[product][0]
        quantity = rng.choices([1, 2, 3, 4, 5], weights=[46, 26, 14, 8, 6])[0]; discount = rng.choices([0, .05, .1, .2], weights=[58, 18, 16, 8])[0]
        channel = pick(rng, CHANNELS); returned = rng.random() < .05 + .45 * discount + (.03 if channel == 'Online' else 0)
        records.append([(start + timedelta(offset)).isoformat(), pick(rng, REGIONS), product, channel, rng.choice(['New', 'Returning', 'Returning']),
                        quantity, price, discount, round(quantity * price * (1 - discount), 2), 'Yes' if returned else 'No'])
    with Path(path).open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['order_id', 'order_date', 'region', 'product', 'channel', 'customer_type', 'quantity', 'unit_price', 'discount', 'revenue', 'returned'])
        writer.writerows([f'SO-{index:05}', *record] for index, record in enumerate(records, 1))
    return Path(path)

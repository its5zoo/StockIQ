from __future__ import annotations

import csv
import math
from datetime import date, timedelta
from pathlib import Path
import numpy as np

from app.config import settings


# 50 realistic Indian MSME SKUs across 5 categories
PRODUCT_CATALOG: list[dict] = [
    # Groceries (12)
    {"id": "SKU-101", "name": "Aashirvaad Whole Wheat Atta 5kg", "cat": "Groceries", "unit": "bag", "price": 245.0, "cost": 195.0, "pattern": "stable", "stock_mode": "healthy", "lead": 4},
    {"id": "SKU-102", "name": "India Gate Basmati Rice 5kg", "cat": "Groceries", "unit": "bag", "price": 520.0, "cost": 415.0, "pattern": "seasonal", "stock_mode": "critical", "lead": 5},
    {"id": "SKU-103", "name": "Fortune Sunlite Refined Oil 1L", "cat": "Groceries", "unit": "pouch", "price": 148.0, "cost": 122.0, "pattern": "stable", "stock_mode": "critical", "lead": 4},
    {"id": "SKU-104", "name": "Tata Sampann Toor Dal 1kg", "cat": "Groceries", "unit": "pack", "price": 165.0, "cost": 134.0, "pattern": "increasing", "stock_mode": "low", "lead": 5},
    {"id": "SKU-105", "name": "Tata Salt Iodized 1kg", "cat": "Groceries", "unit": "pack", "price": 28.0, "cost": 21.0, "pattern": "stable", "stock_mode": "healthy", "lead": 3},
    {"id": "SKU-106", "name": "MDH Garam Masala 100g", "cat": "Groceries", "unit": "box", "price": 86.0, "cost": 62.0, "pattern": "spike", "stock_mode": "healthy", "lead": 6},
    {"id": "SKU-107", "name": "Amul Pure Ghee 1L", "cat": "Groceries", "unit": "tin", "price": 620.0, "cost": 525.0, "pattern": "seasonal", "stock_mode": "low", "lead": 5},
    {"id": "SKU-108", "name": "MTR Rava Idli Mix 500g", "cat": "Groceries", "unit": "pack", "price": 115.0, "cost": 84.0, "pattern": "decreasing", "stock_mode": "overstock", "lead": 4},
    {"id": "SKU-109", "name": "Saffola Gold Cooking Oil 2L", "cat": "Groceries", "unit": "jar", "price": 360.0, "cost": 298.0, "pattern": "stable", "stock_mode": "healthy", "lead": 5},
    {"id": "SKU-110", "name": "Organic Jaggery Powder 500g", "cat": "Groceries", "unit": "pack", "price": 95.0, "cost": 65.0, "pattern": "new_launch", "stock_mode": "healthy", "lead": 4},
    {"id": "SKU-111", "name": "Ragi Millet Flour 1kg", "cat": "Groceries", "unit": "pack", "price": 110.0, "cost": 78.0, "pattern": "no_recent", "stock_mode": "slow_moving", "lead": 6},
    {"id": "SKU-112", "name": "Classic Besan Gram Flour 1kg", "cat": "Groceries", "unit": "pack", "price": 98.0, "cost": 74.0, "pattern": "drop", "stock_mode": "overstock", "lead": 4},

    # Beverages (10)
    {"id": "SKU-201", "name": "Tata Tea Gold 500g", "cat": "Beverages", "unit": "pack", "price": 265.0, "cost": 212.0, "pattern": "stable", "stock_mode": "critical", "lead": 4},
    {"id": "SKU-202", "name": "Nescafe Classic Coffee 90g", "cat": "Beverages", "unit": "jar", "price": 340.0, "cost": 268.0, "pattern": "increasing", "stock_mode": "low", "lead": 5},
    {"id": "SKU-203", "name": "Real Mixed Fruit Juice 1L", "cat": "Beverages", "unit": "carton", "price": 125.0, "cost": 94.0, "pattern": "seasonal", "stock_mode": "healthy", "lead": 3},
    {"id": "SKU-204", "name": "Paper Boat Aamras 250ml", "cat": "Beverages", "unit": "pack", "price": 35.0, "cost": 24.0, "pattern": "decreasing", "stock_mode": "overstock", "lead": 4},
    {"id": "SKU-205", "name": "Bournvita Health Drink 500g", "cat": "Beverages", "unit": "jar", "price": 245.0, "cost": 192.0, "pattern": "stable", "stock_mode": "healthy", "lead": 5},
    {"id": "SKU-206", "name": "Bisleri Mineral Water 1L (Pack 12)", "cat": "Beverages", "unit": "case", "price": 210.0, "cost": 155.0, "pattern": "spike", "stock_mode": "critical", "lead": 3},
    {"id": "SKU-207", "name": "Red Bull Energy Drink 250ml", "cat": "Beverages", "unit": "can", "price": 125.0, "cost": 92.0, "pattern": "seasonal", "stock_mode": "healthy", "lead": 4},
    {"id": "SKU-208", "name": "Organic Green Tea Bags (25s)", "cat": "Beverages", "unit": "box", "price": 160.0, "cost": 112.0, "pattern": "intermittent", "stock_mode": "healthy", "lead": 6},
    {"id": "SKU-209", "name": "Cold Brew Concentrate 250ml", "cat": "Beverages", "unit": "bottle", "price": 280.0, "cost": 195.0, "pattern": "new_launch", "stock_mode": "healthy", "lead": 5},
    {"id": "SKU-210", "name": "Old Ginger Lemon Fizz 300ml", "cat": "Beverages", "unit": "bottle", "price": 45.0, "cost": 32.0, "pattern": "discontinued", "stock_mode": "slow_moving", "lead": 5},

    # Personal Care (10)
    {"id": "SKU-301", "name": "Dove Cream Beauty Bar (Pack 4)", "cat": "Personal Care", "unit": "pack", "price": 230.0, "cost": 180.0, "pattern": "stable", "stock_mode": "healthy", "lead": 4},
    {"id": "SKU-302", "name": "Head & Shoulders Shampoo 340ml", "cat": "Personal Care", "unit": "bottle", "price": 325.0, "cost": 250.0, "pattern": "increasing", "stock_mode": "critical", "lead": 5},
    {"id": "SKU-303", "name": "Colgate Strong Teeth 200g", "cat": "Personal Care", "unit": "tube", "price": 112.0, "cost": 85.0, "pattern": "stable", "stock_mode": "low", "lead": 3},
    {"id": "SKU-304", "name": "Parachute Coconut Hair Oil 300ml", "cat": "Personal Care", "unit": "bottle", "price": 135.0, "cost": 102.0, "pattern": "stable", "stock_mode": "healthy", "lead": 4},
    {"id": "SKU-305", "name": "Nivea Soft Light Moisturizer 200ml", "cat": "Personal Care", "unit": "tub", "price": 299.0, "cost": 220.0, "pattern": "increasing", "stock_mode": "healthy", "lead": 6},
    {"id": "SKU-306", "name": "Dettol Antiseptic Liquid 550ml", "cat": "Personal Care", "unit": "bottle", "price": 195.0, "cost": 152.0, "pattern": "stable", "stock_mode": "critical", "lead": 4},
    {"id": "SKU-307", "name": "Himalaya Neem Face Wash 150ml", "cat": "Personal Care", "unit": "tube", "price": 175.0, "cost": 128.0, "pattern": "seasonal", "stock_mode": "healthy", "lead": 5},
    {"id": "SKU-308", "name": "Gillette Mach3 Razor Blades (4s)", "cat": "Personal Care", "unit": "pack", "price": 460.0, "cost": 355.0, "pattern": "intermittent", "stock_mode": "overstock", "lead": 7},
    {"id": "SKU-309", "name": "Herbal Charcoal Peel Mask 100g", "cat": "Personal Care", "unit": "tube", "price": 220.0, "cost": 148.0, "pattern": "no_recent", "stock_mode": "slow_moving", "lead": 6},
    {"id": "SKU-310", "name": "Sandalwood Talc Legacy 300g", "cat": "Personal Care", "unit": "tin", "price": 140.0, "cost": 98.0, "pattern": "discontinued", "stock_mode": "slow_moving", "lead": 5},

    # Household Products (10)
    {"id": "SKU-401", "name": "Surf Excel Easy Wash 1.5kg", "cat": "Household Products", "unit": "pack", "price": 235.0, "cost": 186.0, "pattern": "stable", "stock_mode": "low", "lead": 4},
    {"id": "SKU-402", "name": "Vim Dishwash Gel Lemon 750ml", "cat": "Household Products", "unit": "bottle", "price": 165.0, "cost": 128.0, "pattern": "stable", "stock_mode": "healthy", "lead": 4},
    {"id": "SKU-403", "name": "Harpic Power Plus Cleaner 1L", "cat": "Household Products", "unit": "bottle", "price": 198.0, "cost": 150.0, "pattern": "increasing", "stock_mode": "critical", "lead": 5},
    {"id": "SKU-404", "name": "Lizol Floor Cleaner Citrus 975ml", "cat": "Household Products", "unit": "bottle", "price": 215.0, "cost": 164.0, "pattern": "seasonal", "stock_mode": "healthy", "lead": 4},
    {"id": "SKU-405", "name": "Good Knight Gold Flash Refill (2s)", "cat": "Household Products", "unit": "pack", "price": 148.0, "cost": 112.0, "pattern": "drop", "stock_mode": "overstock", "lead": 5},
    {"id": "SKU-406", "name": "Scotch-Brite Scrub Pad (Pack 3)", "cat": "Household Products", "unit": "pack", "price": 75.0, "cost": 52.0, "pattern": "stable", "stock_mode": "healthy", "lead": 3},
    {"id": "SKU-407", "name": "Duracell Alkaline AA Batteries (4s)", "cat": "Household Products", "unit": "pack", "price": 160.0, "cost": 115.0, "pattern": "intermittent", "stock_mode": "healthy", "lead": 6},
    {"id": "SKU-408", "name": "Odonil Room Freshener Block (4s)", "cat": "Household Products", "unit": "pack", "price": 180.0, "cost": 130.0, "pattern": "decreasing", "stock_mode": "overstock", "lead": 5},
    {"id": "SKU-409", "name": "Bamboo Kitchen Towels (2 Rolls)", "cat": "Household Products", "unit": "pack", "price": 190.0, "cost": 132.0, "pattern": "new_launch", "stock_mode": "healthy", "lead": 5},
    {"id": "SKU-410", "name": "Camphor Air Diffuser Refill", "cat": "Household Products", "unit": "bottle", "price": 210.0, "cost": 145.0, "pattern": "no_recent", "stock_mode": "slow_moving", "lead": 7},

    # Electronics Accessories (8)
    {"id": "SKU-501", "name": "boAt Braided USB-C Cable 1.5m", "cat": "Electronics Accessories", "unit": "piece", "price": 299.0, "cost": 185.0, "pattern": "increasing", "stock_mode": "critical", "lead": 7},
    {"id": "SKU-502", "name": "Portronics 20W Fast Wall Adapter", "cat": "Electronics Accessories", "unit": "piece", "price": 599.0, "cost": 395.0, "pattern": "stable", "stock_mode": "low", "lead": 8},
    {"id": "SKU-503", "name": "SanDisk 64GB USB 3.0 Pendrive", "cat": "Electronics Accessories", "unit": "piece", "price": 499.0, "cost": 350.0, "pattern": "intermittent", "stock_mode": "overstock", "lead": 7},
    {"id": "SKU-504", "name": "Logitech B170 Wireless Mouse", "cat": "Electronics Accessories", "unit": "piece", "price": 649.0, "cost": 465.0, "pattern": "seasonal", "stock_mode": "healthy", "lead": 8},
    {"id": "SKU-505", "name": "Surge Guard 4-Socket Extension Strip", "cat": "Electronics Accessories", "unit": "piece", "price": 450.0, "cost": 310.0, "pattern": "spike", "stock_mode": "healthy", "lead": 6},
    {"id": "SKU-506", "name": "Mi 10000mAh Power Bank", "cat": "Electronics Accessories", "unit": "piece", "price": 1299.0, "cost": 960.0, "pattern": "drop", "stock_mode": "overstock", "lead": 10},
    {"id": "SKU-507", "name": "Wired Earphones Type-C", "cat": "Electronics Accessories", "unit": "piece", "price": 399.0, "cost": 245.0, "pattern": "decreasing", "stock_mode": "healthy", "lead": 7},
    {"id": "SKU-508", "name": "Magnetic Desk Phone Stand", "cat": "Electronics Accessories", "unit": "piece", "price": 349.0, "cost": 210.0, "pattern": "no_recent", "stock_mode": "slow_moving", "lead": 8},
]


def _generate_daily_qty(
    rng: np.random.Generator,
    pattern: str,
    day_idx: int,
    total_days: int,
    weekday: int,
    base_rate: float,
) -> int:
    if pattern == "discontinued":
        # Sold earlier, stopped 55+ days ago
        if day_idx < total_days - 60:
            return int(rng.poisson(max(0.5, base_rate * 0.6)))
        return 0

    if pattern == "no_recent":
        # Sold first 95 days, then zero in last 55 days
        if day_idx < total_days - 55:
            return int(rng.poisson(max(0.8, base_rate * 0.5)))
        return 0

    if pattern == "new_launch":
        # Launched 10 days ago
        if day_idx >= total_days - 10:
            return int(rng.poisson(max(1.5, base_rate * 0.7)))
        return 0

    if pattern == "stable":
        lam = base_rate + rng.normal(0, base_rate * 0.08)
        return max(0, int(rng.poisson(max(0.5, lam))))

    if pattern == "increasing":
        factor = 0.55 + 1.15 * (day_idx / max(1, total_days - 1))
        return max(0, int(rng.poisson(max(0.5, base_rate * factor))))

    if pattern == "decreasing":
        factor = 1.45 - 0.95 * (day_idx / max(1, total_days - 1))
        return max(0, int(rng.poisson(max(0.3, base_rate * factor))))

    if pattern == "seasonal":
        # Fri(4), Sat(5), Sun(6) surge
        weekend_mult = 1.85 if weekday in (4, 5, 6) else 0.72
        return max(0, int(rng.poisson(max(0.4, base_rate * weekend_mult))))

    if pattern == "intermittent":
        # Zero on ~72% of days, bursty orders when active
        if rng.random() < 0.28:
            return int(rng.integers(2, max(4, int(base_rate * 1.4) + 2)))
        return 0

    if pattern == "spike":
        lam = base_rate
        # Inject 3 sharp festival/bulk spike days
        if day_idx in (total_days - 85, total_days - 40, total_days - 6):
            return int(round(base_rate * 4.8 + rng.integers(5, 14)))
        return max(0, int(rng.poisson(max(0.5, lam))))

    if pattern == "drop":
        # Healthy demand until last 14 days when it dropped sharply
        if day_idx >= total_days - 14:
            return max(0, int(rng.poisson(max(0.2, base_rate * 0.18))))
        return max(0, int(rng.poisson(max(0.5, base_rate))))

    return max(0, int(rng.poisson(max(0.5, base_rate))))


def generate_demo_datasets(
    output_dir: Path | None = None,
    seed: int = 42,
    num_days: int = 150,
    end_date: date | None = None,
) -> dict[str, Path]:
    """Generate reproducible synthetic MSME sales, inventory, and product CSVs."""
    out_dir = output_dir or settings.DEMO_DATA_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(seed)
    ref_end = end_date or date(2026, 12, 14)
    start_date = ref_end - timedelta(days=num_days - 1)

    products_rows: list[list] = []
    sales_rows: list[list] = []
    inventory_rows: list[list] = []

    tx_counter = 10001

    for idx, prod in enumerate(PRODUCT_CATALOG):
        pid = prod["id"]
        pattern = prod["pattern"]
        status = "discontinued" if pattern == "discontinued" else "active"
        if pattern == "new_launch":
            launch_dt = ref_end - timedelta(days=10)
        else:
            launch_dt = start_date - timedelta(days=int(rng.integers(30, 365)))

        products_rows.append([
            pid,
            prod["name"],
            prod["cat"],
            prod["unit"],
            launch_dt.isoformat(),
            status,
        ])

        # Base daily demand rate by category/price
        if prod["price"] < 150:
            base_rate = float(rng.uniform(7.5, 15.0))
        elif prod["price"] < 350:
            base_rate = float(rng.uniform(4.5, 10.0))
        else:
            base_rate = float(rng.uniform(2.0, 5.5))

        recent_30_units = 0
        for d_idx in range(num_days):
            cur_date = start_date + timedelta(days=d_idx)
            qty = _generate_daily_qty(
                rng=rng,
                pattern=pattern,
                day_idx=d_idx,
                total_days=num_days,
                weekday=cur_date.weekday(),
                base_rate=base_rate,
            )
            if d_idx >= num_days - 30:
                recent_30_units += qty

            if qty > 0:
                # Slight natural price variation (promotions/rounding) occasionally
                price_mult = 1.0 if rng.random() > 0.08 else float(rng.choice([0.95, 0.97]))
                unit_price = round(prod["price"] * price_mult, 2)
                # Split into 1 or 2 transactions on busier days for realism
                if qty >= 8 and rng.random() < 0.45:
                    q1 = qty // 2
                    q2 = qty - q1
                    for q_part in (q1, q2):
                        sales_rows.append([
                            f"TXN-{tx_counter}",
                            cur_date.isoformat(),
                            pid,
                            q_part,
                            f"{unit_price:.2f}",
                            f"{round(q_part * unit_price, 2):.2f}",
                        ])
                        tx_counter += 1
                else:
                    sales_rows.append([
                        f"TXN-{tx_counter}",
                        cur_date.isoformat(),
                        pid,
                        qty,
                        f"{unit_price:.2f}",
                        f"{round(qty * unit_price, 2):.2f}",
                    ])
                    tx_counter += 1

        avg_recent_daily = max(1.0, recent_30_units / 30.0)
        lead = prod["lead"]
        stock_mode = prod["stock_mode"]
        reorder_lvl = max(5, int(math.ceil(avg_recent_daily * (lead + 3))))

        if stock_mode == "critical":
            # Less than lead-time demand -> will stock out before supplier delivery
            current_stock = max(2, int(round(avg_recent_daily * max(1.0, lead * 0.45))))
        elif stock_mode == "low":
            # Below dynamic ROP but survives lead time
            current_stock = max(5, int(round(avg_recent_daily * (lead + 1.2))))
        elif stock_mode == "overstock":
            # 35-65 days of stock
            current_stock = max(40, int(round(max(avg_recent_daily, 3.0) * float(rng.uniform(35, 65)))))
        elif stock_mode == "slow_moving":
            current_stock = int(rng.integers(25, 85))
            reorder_lvl = 10
        else:  # healthy
            current_stock = max(10, int(round(avg_recent_daily * float(rng.uniform(lead + 8, lead + 15)))))

        snapshot_dt = ref_end
        # Make one SKU slightly stale (10 days old) for realistic data-hygiene visibility
        if pid == "SKU-407":
            snapshot_dt = ref_end - timedelta(days=10)

        inventory_rows.append([
            pid,
            current_stock,
            reorder_lvl,
            f"{prod['cost']:.2f}",
            lead,
            snapshot_dt.isoformat(),
        ])

    products_path = out_dir / "products.csv"
    sales_path = out_dir / "sales.csv"
    inventory_path = out_dir / "inventory.csv"

    with products_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["product_id", "product_name", "category", "unit", "launch_date", "status"])
        writer.writerows(products_rows)

    with sales_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["transaction_id", "date", "product_id", "quantity", "selling_price", "sales_value"])
        writer.writerows(sales_rows)

    with inventory_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["product_id", "current_stock", "reorder_level", "unit_cost", "supplier_lead_time", "snapshot_date"])
        writer.writerows(inventory_rows)

    return {
        "products": products_path,
        "sales": sales_path,
        "inventory": inventory_path,
    }


def generate_corrupted_datasets(output_dir: Path | None = None) -> dict[str, Path]:
    """Generate deliberately corrupted CSV files covering validation failure modes."""
    out_dir = output_dir or settings.CORRUPTED_DATA_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    products_path = out_dir / "products_corrupted.csv"
    sales_path = out_dir / "sales_corrupted.csv"
    inventory_path = out_dir / "inventory_corrupted.csv"

    with products_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["product_id", "product_name", "category", "unit", "launch_date", "status"])
        w.writerow(["SKU-101", "Valid Item A", "Groceries", "pack", "2026-01-10", "active"])
        w.writerow(["", "Missing ID Item", "Groceries", "pack", "2026-01-10", "active"])
        w.writerow(["SKU-101", "Duplicate ID Item", "Groceries", "pack", "2026-01-10", "active"])
        w.writerow(["SKU-102", "Bad Date Item", "Beverages", "bottle", "not-a-date", "active"])

    with sales_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["transaction_id", "date", "product_id", "quantity", "selling_price", "sales_value"])
        w.writerow(["TXN-1", "2026-12-01", "SKU-101", "5", "100.00", "500.00"])
        w.writerow(["TXN-1", "2026-12-02", "SKU-101", "2", "100.00", "200.00"])  # duplicate txn id
        w.writerow(["TXN-2", "2026-13-45", "SKU-101", "3", "100.00", "300.00"])  # invalid date
        w.writerow(["TXN-3", "2026-12-03", "SKU-999", "4", "100.00", "400.00"])  # unknown product
        w.writerow(["TXN-4", "2026-12-04", "SKU-101", "-5", "100.00", "-500.00"])  # negative qty
        w.writerow(["TXN-5", "2026-12-05", "SKU-101", "abc", "100.00", "100.00"])  # non-numeric qty
        w.writerow(["TXN-6", "2026-12-06", "SKU-101", "2", "100.00", "999.00"])  # inconsistent sales_value
        w.writerow(["TXN-7", "2026-12-07", "SKU-101", "2", "Infinity", "200.00"])  # Infinity price
        w.writerow(["", "2026-12-08", "SKU-101", "1", "100.00", "100.00"])  # missing txn id

    with inventory_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["product_id", "current_stock", "reorder_level", "unit_cost", "supplier_lead_time", "snapshot_date"])
        w.writerow(["SKU-101", "50", "20", "75.00", "4", "2026-12-14"])
        w.writerow(["SKU-101", "30", "20", "75.00", "4", "2026-12-14"])  # duplicate inventory
        w.writerow(["SKU-999", "10", "5", "50.00", "3", "2026-12-14"])  # unknown product
        w.writerow(["SKU-102", "-12", "10", "50.00", "3", "2026-12-14"])  # negative stock
        w.writerow(["SKU-102", "10", "5", "", "3", "2026-12-14"])  # missing cost
        w.writerow(["SKU-102", "10", "5", "50.00", "-2", "2026-12-14"])  # negative lead time

    return {
        "products": products_path,
        "sales": sales_path,
        "inventory": inventory_path,
    }

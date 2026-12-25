"""Deterministic zero-config SQLite demo dataset for offline SlateBI evaluation.

Populates an in-memory SQLite database with a realistic multi-region SaaS & retail
sales dataset (`sales_orders`, `regional_targets`) so anyone cloning SlateBI gets a
fully interactive dashboard out of the box—even completely offline.
"""

from __future__ import annotations

import random

from slate_server.dialects.sqlite import SqliteAdapter

REGIONS = [
    ("East", "华东区", 1.32),
    ("North", "华北区", 1.08),
    ("South", "华南区", 1.18),
    ("West", "西南区", 0.82),
]

PRODUCTS = [
    ("Cloud Platform", "云平台", 48000, 0.72),
    ("Data Suite", "数据套件", 36000, 0.68),
    ("Edge Device", "智能终端", 18500, 0.44),
    ("Enterprise Support", "企业服务", 24000, 0.78),
]

CHANNELS = ["直销", "渠道代理", "线上自助"]
CUSTOMERS = [
    "星河制造", "远景能源", "中科智联", "蓝鲸物流", "华泰建材",
    "启明医疗", "云帆零售", "瑞丰化工", "宏图电力", "恒信金融",
    "天枢汽车", "海川港务",
]


def seed_demo_sqlite(adapter: SqliteAdapter) -> None:
    """Create and populate demo tables inside the given SqliteAdapter."""
    conn = adapter._connect()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS sales_orders (
            order_id TEXT PRIMARY KEY,
            order_date TEXT NOT NULL,
            biz_month TEXT NOT NULL,
            region_code TEXT NOT NULL,
            region_name TEXT NOT NULL,
            product_line TEXT NOT NULL,
            channel TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            units INTEGER NOT NULL,
            revenue REAL NOT NULL,
            gross_profit REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS regional_targets (
            biz_month TEXT NOT NULL,
            region_code TEXT NOT NULL,
            region_name TEXT NOT NULL,
            target_revenue REAL NOT NULL,
            PRIMARY KEY (biz_month, region_code)
        );
        """
    )

    rng = random.Random(20260401)
    order_rows: list[tuple[object, ...]] = []
    target_rows: list[tuple[object, ...]] = []
    seq = 10001

    for month in range(1, 13):
        biz_month = f"2026-{month:02d}"
        # Mild seasonal lift in Q2/Q4
        season = 1.0 + (0.14 if month in (5, 6, 11, 12) else 0.04 if month in (3, 4, 9, 10) else -0.06)

        for region_code, region_name, region_factor in REGIONS:
            monthly_region_rev = 0.0
            for _, prod_name, base_price, margin_base in PRODUCTS:
                # 3~4 orders per region/product/month -> ~670 rows total
                n_orders = rng.randint(3, 4)
                for _ in range(n_orders):
                    day = rng.randint(1, 28)
                    order_date = f"{biz_month}-{day:02d}"
                    units = rng.randint(1, 5)
                    noise = rng.uniform(0.82, 1.22)
                    revenue = round(base_price * units * region_factor * season * noise / 10000.0, 2)
                    margin = min(max(margin_base + rng.uniform(-0.06, 0.05), 0.25), 0.88)
                    gross_profit = round(revenue * margin, 2)
                    channel = rng.choices(CHANNELS, weights=[0.48, 0.34, 0.18], k=1)[0]
                    customer = rng.choice(CUSTOMERS)

                    order_rows.append(
                        (
                            f"SO-{seq}",
                            order_date,
                            biz_month,
                            region_code,
                            region_name,
                            prod_name,
                            channel,
                            customer,
                            units,
                            revenue,
                            gross_profit,
                        )
                    )
                    monthly_region_rev += revenue
                    seq += 1

            target_rev = round(monthly_region_rev * rng.uniform(0.90, 1.08), 2)
            target_rows.append((biz_month, region_code, region_name, target_rev))

    cur.executemany(
        """
        INSERT OR REPLACE INTO sales_orders (
            order_id, order_date, biz_month, region_code, region_name,
            product_line, channel, customer_name, units, revenue, gross_profit
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        order_rows,
    )
    cur.executemany(
        """
        INSERT OR REPLACE INTO regional_targets (
            biz_month, region_code, region_name, target_revenue
        ) VALUES (?, ?, ?, ?)
        """,
        target_rows,
    )
    conn.commit()
    cur.close()


def create_demo_sqlite_adapter(max_concurrency: int = 8) -> SqliteAdapter:
    adapter = SqliteAdapter(":memory:", max_concurrency=max_concurrency)
    seed_demo_sqlite(adapter)
    return adapter

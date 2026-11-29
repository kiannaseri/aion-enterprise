"""SQLite data layer and deterministic synthetic operations dataset."""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

PRODUCTS = ("Black Tea 500g", "Earl Grey 250g", "Green Tea 200g", "Breakfast Tea 1kg")
REGIONS = ("North", "Central", "South")


def connect(db_path: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(db_path))
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database(db_path: str | Path) -> None:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS daily_operations (
                id INTEGER PRIMARY KEY,
                operation_date TEXT NOT NULL,
                region TEXT NOT NULL,
                product TEXT NOT NULL,
                units_sold INTEGER NOT NULL CHECK (units_sold >= 0),
                revenue_irr INTEGER NOT NULL CHECK (revenue_irr >= 0),
                production_units INTEGER NOT NULL CHECK (production_units >= 0),
                scrap_units INTEGER NOT NULL CHECK (scrap_units >= 0),
                inventory_units INTEGER NOT NULL CHECK (inventory_units >= 0)
            )
        """)
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_operations_date ON daily_operations(operation_date)"
        )
        count = connection.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0]
        if count == 0:
            seed_synthetic_data(connection)


def seed_synthetic_data(connection: sqlite3.Connection, *, today: date | None = None) -> None:
    """Insert reproducible fictional records; no external or company data is used."""
    end = today or date.today()
    rows = []
    for day_offset in range(89, -1, -1):
        current = end - timedelta(days=day_offset)
        for product_index, product in enumerate(PRODUCTS):
            for region_index, region in enumerate(REGIONS):
                base = 70 + product_index * 17 + region_index * 11
                seasonal = (current.toordinal() + product_index * 3 + region_index) % 19
                sold = base + seasonal
                production = sold + 18 + ((day_offset + region_index) % 13)
                scrap = (production * (2 + (product_index + day_offset) % 4)) // 100
                unit_price = 1_850_000 + product_index * 240_000 + region_index * 65_000
                inventory = 900 + product_index * 130 + region_index * 75 + (day_offset % 23)
                rows.append((
                    current.isoformat(), region, product, sold, sold * unit_price,
                    production, scrap, inventory
                ))
    connection.executemany("""
        INSERT INTO daily_operations (
            operation_date, region, product, units_sold, revenue_irr,
            production_units, scrap_units, inventory_units
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)

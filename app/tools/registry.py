"""Allowlisted, read-only analytics tools for AION agents.

Every tool is implemented with fixed parameterized SQL. No caller-supplied SQL,
table names, column names, or expressions are accepted.
"""
from __future__ import annotations

from typing import Any
import sqlite3

TOOL_CATALOG: list[dict[str, Any]] = [
    {
        "name": "sales_summary",
        "description": "Return total revenue, units sold, production, scrap, and scrap rate.",
        "category": "sales",
        "source": "daily_operations",
        "read_only": True,
        "parameters": ["start_date", "end_date"],
    },
    {
        "name": "top_product",
        "description": "Find the product with the highest number of units sold.",
        "category": "sales",
        "source": "daily_operations",
        "read_only": True,
        "parameters": ["start_date", "end_date"],
    },
    {
        "name": "region_performance",
        "description": "Compare revenue and units sold by region.",
        "category": "sales",
        "source": "daily_operations",
        "read_only": True,
        "parameters": ["start_date", "end_date"],
    },
    {
        "name": "scrap_by_product",
        "description": "Compare production, scrap units, and scrap rate by product.",
        "category": "production",
        "source": "daily_operations",
        "read_only": True,
        "parameters": ["start_date", "end_date"],
    },
    {
        "name": "inventory_snapshot",
        "description": "Return the inventory snapshot recorded on the end date.",
        "category": "inventory",
        "source": "daily_operations",
        "read_only": True,
        "parameters": ["end_date"],
    },
    {
        "name": "daily_trend",
        "description": "Return daily revenue, sales, production, and scrap totals.",
        "category": "operations",
        "source": "daily_operations",
        "read_only": True,
        "parameters": ["start_date", "end_date"],
    },
]

_TOOL_NAMES = {item["name"] for item in TOOL_CATALOG}


def list_tools() -> list[dict[str, Any]]:
    """Return a copy so callers cannot mutate the registry."""
    return [dict(item, parameters=list(item["parameters"])) for item in TOOL_CATALOG]


def execute_tool(
    name: str, db: sqlite3.Connection, start_date: str, end_date: str
) -> dict[str, Any]:
    """Execute one approved analytics tool and return its evidence.

    The caller must validate the inclusive date range before calling this
    function. All query values are passed as SQLite parameters.
    """
    if name not in _TOOL_NAMES:
        raise KeyError(name)

    row_count = db.execute(
        "SELECT COUNT(*) FROM daily_operations WHERE operation_date BETWEEN ? AND ?",
        (start_date, end_date),
    ).fetchone()[0]
    if row_count == 0:
        return {
            "tool": name,
            "period": {"start": start_date, "end": end_date},
            "data": None,
            "evidence": {
                "source": "daily_operations",
                "method": "fixed parameterized SQL aggregation",
                "read_only": True,
                "rows_found": 0,
            },
            "data_mode": "synthetic",
        }

    params = (start_date, end_date)
    if name == "sales_summary":
        row = db.execute(
            """SELECT SUM(revenue_irr) revenue_irr, SUM(units_sold) units_sold,
                      SUM(production_units) production_units, SUM(scrap_units) scrap_units
               FROM daily_operations WHERE operation_date BETWEEN ? AND ?""",
            params,
        ).fetchone()
        production = int(row["production_units"] or 0)
        scrap = int(row["scrap_units"] or 0)
        data = {
            "revenue_irr": int(row["revenue_irr"] or 0),
            "units_sold": int(row["units_sold"] or 0),
            "production_units": production,
            "scrap_units": scrap,
            "scrap_rate_percent": round(scrap / production * 100, 2) if production else 0,
        }
    elif name == "top_product":
        rows = db.execute(
            """SELECT product, SUM(units_sold) units_sold
               FROM daily_operations WHERE operation_date BETWEEN ? AND ?
               GROUP BY product ORDER BY units_sold DESC, product ASC LIMIT 1""",
            params,
        ).fetchall()
        data = dict(rows[0]) if rows else None
    elif name == "region_performance":
        rows = db.execute(
            """SELECT region, SUM(revenue_irr) revenue_irr, SUM(units_sold) units_sold
               FROM daily_operations WHERE operation_date BETWEEN ? AND ?
               GROUP BY region ORDER BY revenue_irr DESC, region ASC""",
            params,
        ).fetchall()
        data = [dict(row) for row in rows]
    elif name == "scrap_by_product":
        rows = db.execute(
            """SELECT product, SUM(production_units) production_units,
                      SUM(scrap_units) scrap_units
               FROM daily_operations WHERE operation_date BETWEEN ? AND ?
               GROUP BY product ORDER BY product""",
            params,
        ).fetchall()
        data = [
            {
                "product": row["product"],
                "production_units": int(row["production_units"] or 0),
                "scrap_units": int(row["scrap_units"] or 0),
                "scrap_rate_percent": round(
                    int(row["scrap_units"] or 0) / int(row["production_units"]) * 100, 2
                ) if row["production_units"] else 0,
            }
            for row in rows
        ]
    elif name == "inventory_snapshot":
        rows = db.execute(
            """SELECT product, region, SUM(inventory_units) inventory_units
               FROM daily_operations WHERE operation_date = ?
               GROUP BY product, region ORDER BY product, region""",
            (end_date,),
        ).fetchall()
        data = [dict(row) for row in rows]
    else:  # daily_trend; name has already passed the strict allowlist.
        rows = db.execute(
            """SELECT operation_date, SUM(revenue_irr) revenue_irr,
                      SUM(units_sold) units_sold, SUM(production_units) production_units,
                      SUM(scrap_units) scrap_units
               FROM daily_operations WHERE operation_date BETWEEN ? AND ?
               GROUP BY operation_date ORDER BY operation_date""",
            params,
        ).fetchall()
        data = [dict(row) for row in rows]

    return {
        "tool": name,
        "period": {"start": start_date, "end": end_date},
        "data": data,
        "evidence": {
            "source": "daily_operations",
            "method": "fixed parameterized SQL aggregation",
            "read_only": True,
        },
        "data_mode": "synthetic",
    }

"""AION read-only demo API and static dashboard."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db import connect, initialize_database

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB = Path("data/aion_demo.sqlite3")


class AnalystRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


def create_app(db_path: str | Path = DEFAULT_DB) -> FastAPI:
    database_path = Path(db_path)
    initialize_database(database_path)
    application = FastAPI(
        title="AION Enterprise",
        description="Evidence-first enterprise intelligence demo using fictional synthetic data.",
        version="0.2.0",
    )
    application.state.db_path = database_path
    application.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(BASE_DIR / "static" / "index.html")

    @application.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "data_mode": "synthetic"}

    @application.get("/api/summary")
    def summary() -> dict[str, Any]:
        start = (date.today() - timedelta(days=29)).isoformat()
        with connect(database_path) as db:
            row = db.execute("""
                SELECT SUM(revenue_irr) AS revenue,
                       SUM(units_sold) AS units_sold,
                       SUM(production_units) AS production,
                       SUM(scrap_units) AS scrap
                FROM daily_operations WHERE operation_date >= ?
            """, (start,)).fetchone()
            latest = db.execute("""
                SELECT SUM(inventory_units) FROM daily_operations
                WHERE operation_date = (SELECT MAX(operation_date) FROM daily_operations)
            """).fetchone()[0]
        production = int(row["production"] or 0)
        scrap = int(row["scrap"] or 0)
        return {
            "period_days": 30,
            "revenue_irr": int(row["revenue"] or 0),
            "units_sold": int(row["units_sold"] or 0),
            "production_units": production,
            "scrap_units": scrap,
            "scrap_rate_percent": round(scrap / production * 100, 2) if production else 0,
            "inventory_units_latest_day": int(latest or 0),
            "data_mode": "synthetic",
        }

    @application.get("/api/trends")
    def trends() -> list[dict[str, Any]]:
        start = (date.today() - timedelta(days=29)).isoformat()
        with connect(database_path) as db:
            rows = db.execute("""
                SELECT operation_date,
                       SUM(revenue_irr) AS revenue_irr,
                       SUM(units_sold) AS units_sold,
                       SUM(production_units) AS production_units,
                       SUM(scrap_units) AS scrap_units
                FROM daily_operations
                WHERE operation_date >= ?
                GROUP BY operation_date ORDER BY operation_date
            """, (start,)).fetchall()
        return [dict(row) for row in rows]

    @application.get("/api/operations")
    def operations(limit: int = 12) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 100))
        with connect(database_path) as db:
            rows = db.execute("""
                SELECT operation_date, region, product, units_sold, revenue_irr,
                       production_units, scrap_units
                FROM daily_operations
                ORDER BY operation_date DESC, region, product LIMIT ?
            """, (safe_limit,)).fetchall()
        return [dict(row) for row in rows]

    @application.post("/api/analyst")
    def analyst(request: AnalystRequest) -> dict[str, Any]:
        """Route only explicitly supported questions to fixed, parameterized SQL."""
        question = " ".join(request.question.strip().lower().replace("ي", "ی").replace("ك", "ک").split())
        start = (date.today() - timedelta(days=29)).isoformat()
        end = date.today().isoformat()

        def supported(metric: str, answer: str, evidence: dict[str, Any]) -> dict[str, Any]:
            return {
                "supported": True,
                "question": request.question,
                "answer": answer,
                "metric": metric,
                "period": {"days": 30, "start": start, "end": end},
                "evidence": [{
                    "source": "daily_operations",
                    "calculation": "deterministic SQL aggregation",
                    **evidence,
                }],
                "data_mode": "synthetic",
            }

        with connect(database_path) as db:
            # Order matters: regional revenue must not be mistaken for total revenue.
            if any(term in question for term in ("منطقه", "ناحیه", "region")) and any(
                term in question for term in ("فروش", "درآمد", "عملکرد", "revenue", "sales")
            ):
                row = db.execute("""
                    SELECT region, SUM(revenue_irr) AS revenue_irr,
                           SUM(units_sold) AS units_sold
                    FROM daily_operations WHERE operation_date >= ?
                    GROUP BY region ORDER BY revenue_irr DESC LIMIT 1
                """, (start,)).fetchone()
                if row is None:
                    return _no_data(request.question)
                return supported(
                    "top_region_by_revenue",
                    f"منطقه {row['region']} با فروش {int(row['revenue_irr']):,} ریال، بیشترین درآمد را در ۳۰ روز اخیر داشته است.",
                    {"region": row["region"], "revenue_irr": int(row["revenue_irr"]), "units_sold": int(row["units_sold"])},
                )

            if any(term in question for term in ("موجودی", "انبار", "inventory", "stock")):
                row = db.execute("""
                    SELECT operation_date, SUM(inventory_units) AS inventory_units
                    FROM daily_operations
                    WHERE operation_date = (SELECT MAX(operation_date) FROM daily_operations)
                    GROUP BY operation_date
                """).fetchone()
                if row is None or row["inventory_units"] is None:
                    return _no_data(request.question)
                value = int(row["inventory_units"])
                return supported(
                    "latest_inventory_units",
                    f"موجودی ثبت‌شده در آخرین روز داده، {value:,} واحد است.",
                    {"operation_date": row["operation_date"], "inventory_units": value},
                )

            if any(term in question for term in ("تولید", "production")):
                row = db.execute("""
                    SELECT SUM(production_units) AS production_units
                    FROM daily_operations WHERE operation_date >= ?
                """, (start,)).fetchone()
                if row["production_units"] is None:
                    return _no_data(request.question)
                value = int(row["production_units"])
                return supported(
                    "production_units",
                    f"مجموع تولید در ۳۰ روز اخیر {value:,} واحد است.",
                    {"production_units": value},
                )

            if any(term in question for term in ("ضایعات", "پرت", "scrap")):
                row = db.execute("""
                    SELECT SUM(scrap_units) AS scrap_units,
                           SUM(production_units) AS production_units
                    FROM daily_operations WHERE operation_date >= ?
                """, (start,)).fetchone()
                denominator = int(row["production_units"] or 0)
                if denominator == 0:
                    return _no_data(request.question)
                scrap = int(row["scrap_units"] or 0)
                value = round(scrap / denominator * 100, 2)
                return supported(
                    "scrap_rate_percent",
                    f"نرخ ضایعات در ۳۰ روز اخیر {value:.2f}٪ است.",
                    {"scrap_units": scrap, "production_units": denominator, "scrap_rate_percent": value},
                )

            if any(term in question for term in ("محصول پرفروش", "پرفروش‌ترین محصول", "top product", "best product")):
                row = db.execute("""
                    SELECT product, SUM(units_sold) AS units_sold
                    FROM daily_operations WHERE operation_date >= ?
                    GROUP BY product ORDER BY units_sold DESC LIMIT 1
                """, (start,)).fetchone()
                if row is None:
                    return _no_data(request.question)
                value = int(row["units_sold"])
                return supported(
                    "top_product_by_units",
                    f"پرفروش‌ترین محصول بر اساس تعداد واحد، {row['product']} با {value:,} واحد است.",
                    {"product": row["product"], "units_sold": value},
                )

            if any(term in question for term in ("تعداد فروش", "میزان فروش", "فروش", "درآمد", "revenue", "sales", "units sold")):
                row = db.execute("""
                    SELECT SUM(revenue_irr) AS revenue_irr, SUM(units_sold) AS units_sold
                    FROM daily_operations WHERE operation_date >= ?
                """, (start,)).fetchone()
                if row["revenue_irr"] is None:
                    return _no_data(request.question)
                revenue, units = int(row["revenue_irr"]), int(row["units_sold"])
                if any(term in question for term in ("تعداد", "واحد", "میزان فروش", "units sold")):
                    return supported(
                        "units_sold",
                        f"تعداد واحدهای فروخته‌شده در ۳۰ روز اخیر {units:,} واحد است.",
                        {"units_sold": units},
                    )
                return supported(
                    "revenue_irr",
                    f"مجموع مبلغ فروش ثبت‌شده در ۳۰ روز اخیر {revenue:,} ریال است.",
                    {"revenue_irr": revenue, "units_sold": units},
                )

        return {
            "supported": False,
            "question": request.question,
            "answer": "برای این سؤال داده یا محاسبه پشتیبانی‌شده‌ای تعریف نشده است؛ بنابراین پاسخ عددی ارائه نمی‌کنم.",
            "evidence": [],
            "data_mode": "synthetic",
        }

    return application


def _no_data(question: str) -> dict[str, Any]:
    return {
        "supported": False,
        "question": question,
        "answer": "برای این بازه داده کافی وجود ندارد؛ نمی‌توانم با اطمینان پاسخ بدهم.",
        "evidence": [],
        "data_mode": "synthetic",
    }


app = create_app()

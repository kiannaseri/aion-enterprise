"""AION read-only demo API and static dashboard."""
from __future__ import annotations

import sqlite3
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
        version="0.1.0",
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
        """Answer a deliberately small allowlist of questions with SQL-derived evidence."""
        question = request.question.strip().lower()
        start = (date.today() - timedelta(days=29)).isoformat()
        with connect(database_path) as db:
            if "scrap" in question or "ضایعات" in question:
                row = db.execute("""
                    SELECT SUM(scrap_units) AS numerator,
                           SUM(production_units) AS denominator
                    FROM daily_operations WHERE operation_date >= ?
                """, (start,)).fetchone()
                denominator = int(row["denominator"] or 0)
                if denominator == 0:
                    return _no_data(request.question)
                value = round(int(row["numerator"] or 0) / denominator * 100, 2)
                metric = "scrap_rate_percent"
                answer = f"نرخ ضایعات در ۳۰ روز اخیر {value:.2f}٪ است."
                evidence = {"scrap_units": int(row["numerator"]), "production_units": denominator}
            elif "revenue" in question or "فروش" in question or "درآمد" in question:
                row = db.execute("""
                    SELECT SUM(revenue_irr) AS value
                    FROM daily_operations WHERE operation_date >= ?
                """, (start,)).fetchone()
                if row["value"] is None:
                    return _no_data(request.question)
                value = int(row["value"])
                metric = "revenue_irr"
                answer = f"مجموع مبلغ فروش ثبت‌شده در ۳۰ روز اخیر {value:,} ریال است."
                evidence = {"revenue_irr": value}
            elif "top product" in question or "best product" in question or "محصول پرفروش" in question:
                row = db.execute("""
                    SELECT product, SUM(units_sold) AS units_sold
                    FROM daily_operations WHERE operation_date >= ?
                    GROUP BY product ORDER BY units_sold DESC LIMIT 1
                """, (start,)).fetchone()
                if row is None:
                    return _no_data(request.question)
                value = int(row["units_sold"])
                metric = "top_product_by_units"
                answer = f"پرفروش‌ترین محصول بر اساس تعداد واحد، {row['product']} با {value:,} واحد است."
                evidence = {"product": row["product"], "units_sold": value}
            else:
                return {
                    "supported": False,
                    "answer": "برای این سؤال داده یا محاسبه پشتیبانی‌شده‌ای تعریف نشده است؛ بنابراین پاسخ عددی ارائه نمی‌کنم.",
                    "evidence": [],
                }
        return {
            "supported": True,
            "question": request.question,
            "answer": answer,
            "metric": metric,
            "period": {"days": 30, "start": start, "end": date.today().isoformat()},
            "evidence": [{"source": "daily_operations", "calculation": "deterministic SQL aggregation", **evidence}],
            "data_mode": "synthetic",
        }

    return application


def _no_data(question: str) -> dict[str, Any]:
    return {
        "supported": False,
        "question": question,
        "answer": "برای این بازه داده کافی وجود ندارد؛ نمی‌توانم با اطمینان پاسخ بدهم.",
        "evidence": [],
    }


app = create_app()

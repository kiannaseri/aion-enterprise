"""AION read-only demo API with date-scoped analytics."""
from __future__ import annotations
from contextlib import asynccontextmanager, closing
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app.db import connect, initialize_database
from app.ai.provider import AIProvider, build_ai_provider
from app.ai.agent import choose_tool, render_answer
from app.tools.registry import list_tools, execute_tool
from app.imports.csv_preview import CSVPreviewError, MAX_CSV_BYTES, parse_csv_preview

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "aion_demo.sqlite3"

class AnalystRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    start_date: date | None = None
    end_date: date | None = None

class ToolRequest(BaseModel):
    start_date: date | None = None
    end_date: date | None = None

def normalize(question: str) -> str:
    return " ".join(question.strip().lower().replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ").split())

def period(db, start_date: date | None = None, end_date: date | None = None):
    latest = db.execute("SELECT MAX(operation_date) FROM daily_operations").fetchone()[0]
    if latest is None:
        return None, None
    latest_date = date.fromisoformat(latest)
    end = end_date or latest_date
    start = start_date or (end - timedelta(days=29))
    if start > end:
        raise HTTPException(status_code=422, detail="تاریخ شروع نباید بعد از تاریخ پایان باشد.")
    return start.isoformat(), end.isoformat()

def no_data(question: str, start=None, end=None):
    return {"supported": False, "question": question,
            "answer": "برای این بازه داده کافی وجود ندارد؛ نمی‌توانم با اطمینان پاسخ بدهم.",
            "period": {"start": start, "end": end}, "evidence": [], "data_mode": "synthetic"}

def create_app(db_path: str | Path = DEFAULT_DB, ai_provider: AIProvider | None = None):
    path = Path(db_path)
    @asynccontextmanager
    async def lifespan(application):
        initialize_database(path)
        yield
    provider = ai_provider or build_ai_provider()
    app = FastAPI(title="AION Enterprise", description="Evidence-first synthetic data demo", version="0.4.0", lifespan=lifespan)
    app.state.ai_provider = provider
    app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(BASE_DIR / "static" / "index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "data_mode": "synthetic"}

    @app.post("/api/import/preview")
    async def preview_csv_import(request: Request):
        """Validate a bounded CSV upload and return a preview; never persist uploaded data."""
        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if media_type not in {"text/csv", "application/csv", "application/vnd.ms-excel"}:
            raise HTTPException(status_code=415, detail="فایل باید با نوع محتوای CSV ارسال شود.")
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > MAX_CSV_BYTES:
                raise HTTPException(status_code=413, detail="حجم CSV نباید بیشتر از ۵ مگابایت باشد.")
        try:
            return parse_csv_preview(bytes(raw))
        except CSVPreviewError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/tools")
    def available_tools():
        """Discover the fixed allowlist available to AION agents."""
        return {"tools": list_tools(), "data_mode": "synthetic"}

    @app.post("/api/tools/{tool_name}")
    def invoke_tool(tool_name: str, req: ToolRequest):
        """Run one approved read-only tool; arbitrary SQL is never accepted."""
        if tool_name not in {item["name"] for item in list_tools()}:
            raise HTTPException(status_code=404, detail="ابزار تحلیلی مجاز پیدا نشد.")
        with closing(connect(path, readonly=True)) as db:
            start, end = period(db, req.start_date, req.end_date)
            if start is None:
                return {"tool": tool_name, "supported": False, "data": None,
                        "evidence": [], "data_mode": "synthetic"}
            try:
                return execute_tool(tool_name, db, start, end)
            except KeyError:
                raise HTTPException(status_code=404, detail="ابزار تحلیلی مجاز پیدا نشد.")

    @app.get("/api/ai/status")
    def ai_status():
        return {"provider": provider.name, "mode": "local-only" if provider.name == "ollama-local" else "disabled", "numeric_source": "deterministic SQL", "external_api": False}

    @app.get("/api/summary")
    def summary(start_date: date | None = None, end_date: date | None = None):
        with closing(connect(path, readonly=True)) as db:
            start, end = period(db, start_date, end_date)
            if start is None:
                return {"period_start": None, "period_end": None, "revenue_irr": 0, "units_sold": 0,
                        "production_units": 0, "scrap_units": 0, "scrap_rate_percent": 0,
                        "inventory_units_latest_day": 0, "data_available": False, "data_mode": "synthetic"}
            if db.execute(
                "SELECT 1 FROM daily_operations WHERE operation_date BETWEEN ? AND ? LIMIT 1",
                (start, end),
            ).fetchone() is None:
                return {"period_start": start, "period_end": end, "revenue_irr": 0, "units_sold": 0,
                        "production_units": 0, "scrap_units": 0, "scrap_rate_percent": 0,
                        "inventory_units_latest_day": 0, "data_available": False, "data_mode": "synthetic"}
            row = db.execute("""SELECT SUM(revenue_irr) revenue, SUM(units_sold) units,
                SUM(production_units) production, SUM(scrap_units) scrap
                FROM daily_operations WHERE operation_date BETWEEN ? AND ?""", (start, end)).fetchone()
            inventory = db.execute("SELECT SUM(inventory_units) FROM daily_operations WHERE operation_date = ?", (end,)).fetchone()[0]
        production, scrap = int(row["production"] or 0), int(row["scrap"] or 0)
        return {"period_start": start, "period_end": end, "revenue_irr": int(row["revenue"] or 0),
                "units_sold": int(row["units"] or 0), "production_units": production, "scrap_units": scrap,
                "scrap_rate_percent": round(scrap / production * 100, 2) if production else 0,
                "inventory_units_latest_day": int(inventory or 0), "data_available": True, "data_mode": "synthetic"}

    @app.get("/api/trends")
    def trends(start_date: date | None = None, end_date: date | None = None):
        with closing(connect(path, readonly=True)) as db:
            start, end = period(db, start_date, end_date)
            if start is None:
                return []
            rows = db.execute("""SELECT operation_date, SUM(revenue_irr) revenue_irr, SUM(units_sold) units_sold,
                SUM(production_units) production_units, SUM(scrap_units) scrap_units FROM daily_operations
                WHERE operation_date BETWEEN ? AND ? GROUP BY operation_date ORDER BY operation_date""", (start, end)).fetchall()
        return [dict(row) for row in rows]

    @app.get("/api/operations")
    def operations(limit: int = 12, start_date: date | None = None, end_date: date | None = None):
        with closing(connect(path, readonly=True)) as db:
            start, end = period(db, start_date, end_date)
            if start is None:
                return []
            rows = db.execute("""SELECT operation_date, region, product, units_sold, revenue_irr, production_units, scrap_units
                FROM daily_operations WHERE operation_date BETWEEN ? AND ?
                ORDER BY operation_date DESC, region, product LIMIT ?""", (start, end, max(1, min(limit, 100)))).fetchall()
        return [dict(row) for row in rows]

    @app.get("/api/insights")
    def insights(start_date: date | None = None, end_date: date | None = None):
        with closing(connect(path, readonly=True)) as db:
            start, end = period(db, start_date, end_date)
            if start is None:
                return {"period": {"start": start, "end": end}, "insights": []}
            waste = db.execute("""SELECT product, SUM(scrap_units) scrap, SUM(production_units) production
                FROM daily_operations WHERE operation_date BETWEEN ? AND ? GROUP BY product
                ORDER BY CAST(SUM(scrap_units) AS REAL) / NULLIF(SUM(production_units),0) DESC LIMIT 1""", (start, end)).fetchone()
            region = db.execute("""SELECT region, SUM(revenue_irr) revenue FROM daily_operations
                WHERE operation_date BETWEEN ? AND ? GROUP BY region ORDER BY revenue DESC LIMIT 1""", (start, end)).fetchone()
        items = []
        if waste and waste["production"]:
            rate = round(int(waste["scrap"]) / int(waste["production"]) * 100, 2)
            items.append({"type": "waste_rate", "title": "بالاترین نرخ ضایعات", "detail": f"{waste['product']} · {rate:.2f}٪",
                          "evidence": {"scrap_units": int(waste["scrap"]), "production_units": int(waste["production"])}})
        if region:
            items.append({"type": "revenue_leader", "title": "منطقه پیشتاز درآمد", "detail": f"{region['region']} · {int(region['revenue']):,} ریال",
                          "evidence": {"revenue_irr": int(region["revenue"])}})
        return {"period": {"start": start, "end": end}, "insights": items, "data_mode": "synthetic"}

    @app.post("/api/agent/ask")
    def agent_ask(req: AnalystRequest):
        """Use a local model only to select an allowlisted tool; SQL supplies every fact."""
        with closing(connect(path, readonly=True)) as db:
            start, end = period(db, req.start_date, req.end_date)
            if start is None:
                return no_data(req.question)
            tool_name, selection_mode = choose_tool(req.question, provider)
            if tool_name is None:
                return {
                    "supported": False,
                    "question": req.question,
                    "answer": "برای این سؤال ابزار تحلیلی پشتیبانی‌شده‌ای پیدا نشد؛ بنابراین پاسخ عددی ارائه نمی‌کنم.",
                    "tool": None,
                    "selection_mode": selection_mode,
                    "period": {"start": start, "end": end},
                    "data": None,
                    "evidence": [],
                    "data_mode": "synthetic",
                }
            result = execute_tool(tool_name, db, start, end)
            answer = render_answer(tool_name, result["data"])
            if answer is None:
                return no_data(req.question, start, end)
            explanation = None
            try:
                explanation = provider.explain(req.question, answer, [result["evidence"], result["data"]])
            except Exception:
                explanation = None
            return {
                "supported": True,
                "question": req.question,
                "tool": tool_name,
                "selection_mode": selection_mode,
                "answer": answer,
                "explanation": explanation,
                "ai_mode": provider.name,
                "period": {"start": start, "end": end},
                "data": result["data"],
                "evidence": [result["evidence"]],
                "data_mode": "synthetic",
            }

    @app.post("/api/analyst")
    def analyst(req: AnalystRequest):
        q = normalize(req.question)
        with closing(connect(path, readonly=True)) as db:
            start, end = period(db, req.start_date, req.end_date)
            if start is None:
                return no_data(req.question)
            if db.execute(
                "SELECT 1 FROM daily_operations WHERE operation_date BETWEEN ? AND ? LIMIT 1",
                (start, end),
            ).fetchone() is None:
                return no_data(req.question, start, end)
            where, params = "operation_date BETWEEN ? AND ?", (start, end)
            def result(metric, answer, evidence):
                cited = [{"source": "daily_operations", "calculation": "deterministic SQL aggregation", **evidence}]
                explanation = None
                try:
                    explanation = provider.explain(req.question, answer, cited)
                except Exception:
                    explanation = None
                return {"supported": True, "question": req.question, "answer": answer,
                        "explanation": explanation, "ai_mode": provider.name, "metric": metric,
                        "period": {"start": start, "end": end}, "evidence": cited, "data_mode": "synthetic"}
            if any(x in q for x in ("محصول پرفروش", "پرفروش ترین محصول", "top product", "best product")):
                row = db.execute("SELECT product, SUM(units_sold) units FROM daily_operations WHERE " + where +
                                 " GROUP BY product ORDER BY units DESC LIMIT 1", params).fetchone()
                if not row: return no_data(req.question, start, end)
                return result("top_product_by_units", f"پرفروش‌ترین محصول {row['product']} با {int(row['units']):,} واحد است.",
                              {"product": row["product"], "units_sold": int(row["units"])})
            if any(x in q for x in ("ضایعات", "پرت", "scrap")):
                row = db.execute("SELECT SUM(scrap_units) scrap, SUM(production_units) production FROM daily_operations WHERE " + where, params).fetchone()
                production, scrap = int(row["production"] or 0), int(row["scrap"] or 0)
                if not production: return no_data(req.question, start, end)
                rate = round(scrap / production * 100, 2)
                return result("scrap_rate_percent", f"نرخ ضایعات در بازه انتخابی {rate:.2f}٪ است.",
                              {"scrap_units": scrap, "production_units": production, "scrap_rate_percent": rate})
            if any(x in q for x in ("تولید", "production")):
                row = db.execute("SELECT SUM(production_units) value FROM daily_operations WHERE " + where, params).fetchone()
                value = int(row["value"] or 0)
                return result("production_units", f"مجموع تولید در بازه انتخابی {value:,} واحد است.",
                              {"production_units": value})

            if any(x in q for x in ("موجودی", "انبار", "inventory", "stock")):
                row = db.execute("SELECT SUM(inventory_units) value FROM daily_operations WHERE operation_date = ?",
                                 (end,)).fetchone()
                value = int(row["value"] or 0)
                if value == 0:
                    return no_data(req.question, start, end)
                return result("latest_inventory_units", f"موجودی ثبت‌شده در آخرین روز بازه {value:,} واحد است.",
                              {"operation_date": end, "inventory_units": value})

            if any(x in q for x in ("منطقه", "ناحیه", "region")) and any(
                x in q for x in ("فروش", "درآمد", "عملکرد", "revenue", "sales")
            ):
                row = db.execute("""SELECT region, SUM(revenue_irr) revenue FROM daily_operations
                    WHERE operation_date BETWEEN ? AND ? GROUP BY region ORDER BY revenue DESC LIMIT 1""",
                    (start, end)).fetchone()
                if not row:
                    return no_data(req.question, start, end)
                value = int(row["revenue"])
                return result("top_region_by_revenue", f"منطقه {row['region']} با درآمد {value:,} ریال پیشتاز است.",
                              {"region": row["region"], "revenue_irr": value})

            if any(x in q for x in ("revenue", "درآمد", "مجموع فروش", "مبلغ فروش")) or ("فروش" in q and "تعداد" not in q and "واحد" not in q):
                row = db.execute("SELECT SUM(revenue_irr) value FROM daily_operations WHERE " + where, params).fetchone()
                value = int(row["value"] or 0)
                return result("revenue_irr", f"مجموع فروش {value:,} ریال است.", {"revenue_irr": value})
            if any(x in q for x in ("تعداد فروش", "واحد فروخته", "units sold")):
                row = db.execute("SELECT SUM(units_sold) value FROM daily_operations WHERE " + where, params).fetchone()
                value = int(row["value"] or 0)
                return result("units_sold", f"تعداد فروش {value:,} واحد است.", {"units_sold": value})
            return {"supported": False, "question": req.question,
                    "answer": "برای این سؤال داده یا محاسبه پشتیبانی‌شده‌ای تعریف نشده است؛ بنابراین پاسخ عددی ارائه نمی‌کنم.",
                    "explanation": None, "ai_mode": provider.name, "period": {"start": start, "end": end},
                    "evidence": [], "data_mode": "synthetic"}
    return app

app = create_app()

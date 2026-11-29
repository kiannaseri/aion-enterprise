"""AION read-only demo API."""
from __future__ import annotations
from contextlib import closing
from contextlib import asynccontextmanager
from datetime import date,timedelta
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from typing import Any
from app.db import connect,initialize_database
BASE_DIR=Path(__file__).resolve().parent
DEFAULT_DB=Path(__file__).resolve().parents[1]/"data"/"aion_demo.sqlite3"
class AnalystRequest(BaseModel):
    question:str=Field(min_length=2,max_length=500)
def normalize(q):
    return " ".join(q.strip().lower().replace("ي","ی").replace("ك","ک").replace("\u200c"," ").split())
def period(db):
    end = db.execute("SELECT MAX(operation_date) FROM daily_operations").fetchone()[0]
    if end is None:
        return None, None
    start = (date.fromisoformat(end) - timedelta(days=29)).isoformat()
    return start, end
def no_data(q,start=None,end=None):
    return {"supported":False,"question":q,"answer":"برای این بازه داده کافی وجود ندارد؛ نمی‌توانم با اطمینان پاسخ بدهم.",
    "period":{"days":30,"start":start,"end":end},"evidence":[],"data_mode":"synthetic"}
def create_app(db_path: str|Path=DEFAULT_DB):
    path = Path(db_path)
    @asynccontextmanager
    async def lifespan(application):
        initialize_database(path)
        yield
    app=FastAPI(title="AION Enterprise",description="Evidence-first synthetic data demo",version="0.2.2",lifespan=lifespan)
    app.mount("/static",StaticFiles(directory=BASE_DIR/"static"),name="static")
    @app.get("/",include_in_schema=False)
    def dashboard(): return FileResponse(BASE_DIR/"static"/"index.html")
    @app.get("/api/health")
    def health(): return {"status":"ok","data_mode":"synthetic"}
    @app.get("/api/summary")
    def summary():
        with closing(connect(path,readonly=True)) as db:
            start,end=period(db)
            row=db.execute("""SELECT SUM(revenue_irr) revenue,SUM(units_sold) units,
            SUM(production_units) production,SUM(scrap_units) scrap FROM daily_operations
            WHERE operation_date BETWEEN ? AND ?""",(start,end)).fetchone()
            inventory=db.execute("SELECT SUM(inventory_units) FROM daily_operations WHERE operation_date=?",(end,)).fetchone()[0]
        production=int(row["production"] or 0); scrap=int(row["scrap"] or 0)
        return {"period_days":30,"period_start":start,"period_end":end,"revenue_irr":int(row["revenue"] or 0),
        "units_sold":int(row["units"] or 0),"production_units":production,"scrap_units":scrap,
        "scrap_rate_percent":round(scrap/production*100,2) if production else 0,
        "inventory_units_latest_day":int(inventory or 0),"data_mode":"synthetic"}
    @app.get("/api/trends")
    def trends():
        with closing(connect(path,readonly=True)) as db:
            start,end=period(db)
            rows=db.execute("""SELECT operation_date,SUM(revenue_irr) revenue_irr,SUM(units_sold) units_sold,
            SUM(production_units) production_units,SUM(scrap_units) scrap_units FROM daily_operations
            WHERE operation_date BETWEEN ? AND ? GROUP BY operation_date ORDER BY operation_date""",(start,end)).fetchall()
        return [dict(r) for r in rows]
    @app.get("/api/operations")
    def operations(limit:int=12):
        with closing(connect(path,readonly=True)) as db:
            rows=db.execute("""SELECT operation_date,region,product,units_sold,revenue_irr,production_units,scrap_units
            FROM daily_operations ORDER BY operation_date DESC,region,product LIMIT ?""",(max(1,min(limit,100)),)).fetchall()
        return [dict(r) for r in rows]
    @app.post("/api/analyst")
    def analyst(req:AnalystRequest):
        q=normalize(req.question)
        with closing(connect(path,readonly=True)) as db:
            start,end=period(db)
            def result(metric,answer,evidence):
                return {"supported":True,"question":req.question,"answer":answer,"metric":metric,
                "period":{"days":30,"start":start,"end":end},"evidence":[{"source":"daily_operations",
                "calculation":"deterministic SQL aggregation",**evidence}],"data_mode":"synthetic"}
            if any(x in q for x in ("محصول پرفروش","پرفروش ترین محصول","top product","best product")):
                r=db.execute("""SELECT product,SUM(units_sold) units FROM daily_operations WHERE operation_date BETWEEN ? AND ?
                GROUP BY product ORDER BY units DESC LIMIT 1""",(start,end)).fetchone()
                if not r:return no_data(req.question,start,end)
                return result("top_product_by_units",f"پرفروش‌ترین محصول {r['product']} با {int(r['units']):,} واحد است.",
                {"product":r["product"],"units_sold":int(r["units"])})
            if any(x in q for x in ("ضایعات","پرت","scrap")):
                r=db.execute("""SELECT SUM(scrap_units) scrap,SUM(production_units) production FROM daily_operations
                WHERE operation_date BETWEEN ? AND ?""",(start,end)).fetchone()
                prod=int(r["production"] or 0); scrap=int(r["scrap"] or 0)
                if not prod:return no_data(req.question,start,end)
                rate=round(scrap/prod*100,2)
                return result("scrap_rate_percent",f"نرخ ضایعات در ۳۰ روز اخیر {rate:.2f}٪ است.",
                {"scrap_units":scrap,"production_units":prod,"scrap_rate_percent":rate})
            if any(x in q for x in ("revenue","درآمد","مجموع فروش","مبلغ فروش")) or ("فروش" in q and "تعداد" not in q and "واحد" not in q):
                r=db.execute("SELECT SUM(revenue_irr) v FROM daily_operations WHERE operation_date BETWEEN ? AND ?",(start,end)).fetchone()
                v=int(r["v"] or 0)
                return result("revenue_irr",f"مجموع فروش {v:,} ریال است.",{"revenue_irr":v})
            if any(x in q for x in ("تعداد فروش","واحد فروخته","units sold")):
                r=db.execute("SELECT SUM(units_sold) v FROM daily_operations WHERE operation_date BETWEEN ? AND ?",(start,end)).fetchone()
                v=int(r["v"] or 0)
                return result("units_sold",f"تعداد فروش {v:,} واحد است.",{"units_sold":v})
            return {"supported":False,"question":req.question,"answer":"برای این سؤال داده یا محاسبه پشتیبانی‌شده‌ای تعریف نشده است؛ بنابراین پاسخ عددی ارائه نمی‌کنم.",
            "period":{"days":30,"start":start,"end":end},"evidence":[],"data_mode":"synthetic"}
    return app
app=create_app()

"""SQLite data layer and deterministic synthetic operations dataset."""
from __future__ import annotations
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
PRODUCTS=("Black Tea 500g","Earl Grey 250g","Green Tea 200g","Breakfast Tea 1kg")
REGIONS=("North","Central","South")
SEED_END_DATE=date(2026,1,30)
def connect(db_path: str|Path, *, readonly=False):
    path=Path(db_path).resolve()
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) if readonly else sqlite3.connect(str(path))
    db.row_factory=sqlite3.Row
    return db
def initialize_database(db_path):
    path=Path(db_path); path.parent.mkdir(parents=True,exist_ok=True)
    with closing(connect(path)) as db:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS daily_operations (
            id INTEGER PRIMARY KEY, operation_date TEXT NOT NULL, region TEXT NOT NULL, product TEXT NOT NULL,
            units_sold INTEGER NOT NULL CHECK(units_sold>=0), revenue_irr INTEGER NOT NULL CHECK(revenue_irr>=0),
            production_units INTEGER NOT NULL CHECK(production_units>=0), scrap_units INTEGER NOT NULL CHECK(scrap_units>=0),
            inventory_units INTEGER NOT NULL CHECK(inventory_units>=0))""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_operations_date ON daily_operations(operation_date)")
            if db.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0]==0: seed_synthetic_data(db)
def seed_synthetic_data(db, *, today=SEED_END_DATE):
    rows=[]
    for offset in range(89,-1,-1):
        current=today-timedelta(days=offset)
        for pi,product in enumerate(PRODUCTS):
            for ri,region in enumerate(REGIONS):
                sold=70+pi*17+ri*11+(current.toordinal()+pi*3+ri)%19
                production=sold+18+(offset+ri)%13
                scrap=production*(2+(pi+offset)%4)//100
                price=1850000+pi*240000+ri*65000
                inventory=900+pi*130+ri*75+offset%23
                rows.append((current.isoformat(),region,product,sold,sold*price,production,scrap,inventory))
    db.executemany("""INSERT INTO daily_operations(operation_date,region,product,units_sold,revenue_irr,
    production_units,scrap_units,inventory_units) VALUES(?,?,?,?,?,?,?,?)""",rows)

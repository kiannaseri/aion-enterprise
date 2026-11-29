from contextlib import closing
from fastapi.testclient import TestClient
from app.db import connect, initialize_database
from app.main import create_app
def client_for(tmp_path):
    path=tmp_path/"test.sqlite3"
    initialize_database(path)  # TestClient is intentionally used without its context manager here.
    return TestClient(create_app(path)),path
def ask(client,q):
    r=client.post("/api/analyst",json={"question":q});assert r.status_code==200;return r.json()
def test_health(tmp_path):
    c,_=client_for(tmp_path);assert c.get("/api/health").json()=={"status":"ok","data_mode":"synthetic"}
def test_exact_kpis(tmp_path):
    c,_=client_for(tmp_path);b=c.get("/api/summary").json()
    assert (b["period_start"],b["period_end"])==("2026-01-01","2026-01-30")
    assert b["revenue_irr"]==97_020_435_000 and b["units_sold"]==41_774
    assert b["production_units"]==50_246 and b["scrap_units"]==1_597 and b["scrap_rate_percent"]==3.18
def test_trends_and_limit_clamp(tmp_path):
    c,_=client_for(tmp_path);assert len(c.get("/api/trends").json())==30
    assert len(c.get("/api/operations?limit=5").json())==5
    assert len(c.get("/api/operations?limit=10000").json())==100
    assert len(c.get("/api/operations?limit=-5").json())==1
def test_top_product_routing_and_exact_value(tmp_path):
    c,_=client_for(tmp_path);b=ask(c,"محصول پرفروش کدام است؟")
    assert b["metric"]=="top_product_by_units"
    assert b["evidence"][0]["product"]=="Breakfast Tea 1kg" and b["evidence"][0]["units_sold"]==12_678
def test_revenue_and_scrap_exact_values(tmp_path):
    c,_=client_for(tmp_path);rev=ask(c,"مجموع فروش چقدر است؟");scrap=ask(c,"نرخ ضایعات چقدر است؟")
    assert rev["evidence"][0]["revenue_irr"]==97_020_435_000
    assert scrap["evidence"][0]["scrap_units"]==1_597 and scrap["evidence"][0]["production_units"]==50_246
def test_unsupported_response_consistent(tmp_path):
    c,_=client_for(tmp_path);b=ask(c,"آب و هوای فردا چطور است؟")
    assert not b["supported"] and b["question"]=="آب و هوای فردا چطور است؟"
    assert b["data_mode"]=="synthetic" and b["period"]["start"]=="2026-01-01" and b["evidence"]==[]
def test_readonly_and_seed_count(tmp_path):
    c,path=client_for(tmp_path)
    with closing(connect(path,readonly=True)) as db: before=db.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0]
    c.get("/api/summary");ask(c,"مجموع فروش چقدر است؟")
    with closing(connect(path,readonly=True)) as db: after=db.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0]
    assert before==after==1080
    try:
        with closing(connect(path,readonly=True)) as db: db.execute("DELETE FROM daily_operations")
    except Exception: pass
    else: raise AssertionError("readonly connection accepted DELETE")
def test_validation_and_dashboard(tmp_path):
    c,_=client_for(tmp_path);assert c.post("/api/analyst",json={"question":""}).status_code==422
    assert "AION Enterprise" in c.get("/").text

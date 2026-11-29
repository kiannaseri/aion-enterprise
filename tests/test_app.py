from contextlib import closing
from datetime import date
import pytest
from fastapi.testclient import TestClient
from app.db import connect, initialize_database
from app.main import create_app
from app.ai.provider import OllamaLocalProvider

def client_for(tmp_path):
    path=tmp_path/"test.sqlite3"
    initialize_database(path)
    return TestClient(create_app(path)),path

def ask(client,question,**kwargs):
    response=client.post("/api/analyst",json={"question":question,**kwargs})
    assert response.status_code==200
    return response.json()

def test_health(tmp_path):
    client,_=client_for(tmp_path)
    assert client.get("/api/health").json()=={"status":"ok","data_mode":"synthetic"}

def test_default_period_exact_kpis(tmp_path):
    client,_=client_for(tmp_path);body=client.get("/api/summary").json()
    assert (body["period_start"],body["period_end"])==("2026-01-01","2026-01-30")
    assert body["revenue_irr"]==97_020_435_000 and body["units_sold"]==41_774
    assert body["production_units"]==50_246 and body["scrap_units"]==1_597 and body["scrap_rate_percent"]==3.18

def test_custom_date_range_filters_every_dashboard_resource(tmp_path):
    client,_=client_for(tmp_path)
    params="?start_date=2026-01-10&end_date=2026-01-19"
    summary=client.get("/api/summary"+params).json()
    trends=client.get("/api/trends"+params).json()
    operations=client.get("/api/operations"+params).json()
    insights=client.get("/api/insights"+params).json()
    assert summary["period_start"]=="2026-01-10" and summary["period_end"]=="2026-01-19"
    assert len(trends)==10 and all("2026-01-1" in row["operation_date"] for row in trends)
    assert operations and all("2026-01-" in row["operation_date"] for row in operations)
    assert insights["period"]["start"]=="2026-01-10" and len(insights["insights"])==2

def test_analyst_obeys_selected_date_range(tmp_path):
    client,_=client_for(tmp_path)
    result=ask(client,"مجموع فروش چقدر است؟",start_date="2026-01-10",end_date="2026-01-19")
    assert result["period"]=={"start":"2026-01-10","end":"2026-01-19"}
    assert result["evidence"][0]["revenue_irr"]>0

def test_invalid_date_range_returns_422(tmp_path):
    client,_=client_for(tmp_path)
    assert client.get("/api/summary?start_date=2026-01-20&end_date=2026-01-10").status_code==422
    assert client.get("/api/insights?start_date=2026-01-20&end_date=2026-01-10").status_code==422

def test_top_product_routing_and_exact_value(tmp_path):
    client,_=client_for(tmp_path);body=ask(client,"محصول پرفروش کدام است؟")
    assert body["metric"]=="top_product_by_units"
    assert body["evidence"][0]["product"]=="Breakfast Tea 1kg"
    assert body["evidence"][0]["units_sold"]==12_678

def test_revenue_scrap_and_unsupported_question(tmp_path):
    client,_=client_for(tmp_path)
    revenue=ask(client,"مجموع فروش چقدر است؟")
    scrap=ask(client,"نرخ ضایعات چقدر است؟")
    unknown=ask(client,"آب و هوای فردا چطور است؟")
    assert revenue["evidence"][0]["revenue_irr"]==97_020_435_000
    assert scrap["evidence"][0]["scrap_units"]==1_597
    assert unknown["supported"] is False and unknown["evidence"]==[]
    assert unknown["data_mode"]=="synthetic"

def test_read_only_database_and_limit_clamp(tmp_path):
    client,path=client_for(tmp_path)
    with closing(connect(path,readonly=True)) as db: count=db.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0]
    assert count==1080
    assert len(client.get("/api/operations?limit=10000").json())==100
    with pytest.raises(Exception):
        with closing(connect(path,readonly=True)) as db: db.execute("DELETE FROM daily_operations")

def test_dashboard_and_validation(tmp_path):
    client,_=client_for(tmp_path)
    assert "AION Enterprise" in client.get("/").text
    assert client.post("/api/analyst",json={"question":""}).status_code==422

def test_ai_provider_disabled_by_default(tmp_path):
    client,_=client_for(tmp_path)
    assert client.get("/api/ai/status").json()=={
        "provider":"disabled","mode":"disabled","numeric_source":"deterministic SQL","external_api":False}
    result=ask(client,"مجموع فروش چقدر است؟")
    assert result["ai_mode"]=="disabled" and result["explanation"] is None

def test_injected_ai_provider_only_explains_sql_evidence(tmp_path):
    class FakeProvider:
        name="test-provider"
        def explain(self,question,deterministic_answer,evidence):
            assert question=="مجموع فروش چقدر است؟"
            assert "ریال" in deterministic_answer
            assert evidence[0]["source"]=="daily_operations"
            return "توضیح آزمایشی مبتنی بر شواهد"
    path=tmp_path/"provider.sqlite3"
    initialize_database(path)
    client=TestClient(create_app(path,ai_provider=FakeProvider()))
    result=ask(client,"مجموع فروش چقدر است؟")
    assert result["ai_mode"]=="test-provider"
    assert result["explanation"]=="توضیح آزمایشی مبتنی بر شواهد"
    assert result["evidence"][0]["revenue_irr"]>0

def test_analyst_supports_production_inventory_and_region(tmp_path):
    client,_=client_for(tmp_path)
    production=ask(client,"مجموع تولید چقدر است؟")
    inventory=ask(client,"موجودی انبار چقدر است؟")
    region=ask(client,"کدام منطقه بیشترین فروش را دارد؟")
    assert production["metric"]=="production_units"
    assert production["evidence"][0]["production_units"]==50_246
    assert inventory["metric"]=="latest_inventory_units"
    assert inventory["evidence"][0]["inventory_units"]==14_040
    assert region["metric"]=="top_region_by_revenue"
    assert region["evidence"][0]["region"]=="South"

def test_ollama_adapter_rejects_non_loopback_and_proxy_urls():
    import pytest
    with pytest.raises(ValueError):
        OllamaLocalProvider("https://example.com", "model")
    with pytest.raises(ValueError):
        OllamaLocalProvider("http://user:pass@localhost:11434", "model")


def test_tool_registry_exposes_only_approved_read_only_tools(tmp_path):
    client,_=client_for(tmp_path)
    response=client.get("/api/tools")
    assert response.status_code==200
    tools=response.json()["tools"]
    names={tool["name"] for tool in tools}
    assert names=={
        "sales_summary","top_product","region_performance",
        "scrap_by_product","inventory_snapshot","daily_trend"
    }
    assert all(tool["read_only"] is True for tool in tools)
    assert all(tool["source"]=="daily_operations" for tool in tools)


def test_sales_summary_tool_returns_sql_evidence_and_expected_values(tmp_path):
    client,_=client_for(tmp_path)
    result=client.post("/api/tools/sales_summary",json={}).json()
    assert result["tool"]=="sales_summary"
    assert result["data"]["revenue_irr"]==97_020_435_000
    assert result["data"]["units_sold"]==41_774
    assert result["data"]["scrap_rate_percent"]==3.18
    assert result["evidence"]["method"]=="fixed parameterized SQL aggregation"
    assert result["evidence"]["read_only"] is True


def test_product_region_scrap_inventory_and_trend_tools(tmp_path):
    client,_=client_for(tmp_path)
    top=client.post("/api/tools/top_product",json={}).json()
    regions=client.post("/api/tools/region_performance",json={}).json()
    scrap=client.post("/api/tools/scrap_by_product",json={}).json()
    inventory=client.post("/api/tools/inventory_snapshot",json={}).json()
    trend=client.post("/api/tools/daily_trend",json={}).json()
    assert top["data"]["product"]=="Breakfast Tea 1kg"
    assert regions["data"][0]["region"]=="South"
    assert len(scrap["data"])==4 and all("scrap_rate_percent" in row for row in scrap["data"])
    assert sum(row["inventory_units"] for row in inventory["data"])==14_040
    assert len(trend["data"])==30


def test_tool_api_obeys_inclusive_date_range(tmp_path):
    client,_=client_for(tmp_path)
    result=client.post("/api/tools/daily_trend",json={
        "start_date":"2026-01-10","end_date":"2026-01-19"
    }).json()
    assert result["period"]=={"start":"2026-01-10","end":"2026-01-19"}
    assert len(result["data"])==10


def test_unknown_tool_and_arbitrary_sql_are_rejected(tmp_path):
    client,path=client_for(tmp_path)
    before=client.get("/api/summary").json()["revenue_irr"]
    response=client.post("/api/tools/sales_summary;DROP%20TABLE%20daily_operations",json={})
    assert response.status_code==404
    after=client.get("/api/summary").json()["revenue_irr"]
    assert before==after


def test_tool_api_rejects_reversed_date_range(tmp_path):
    client,_=client_for(tmp_path)
    response=client.post("/api/tools/sales_summary",json={
        "start_date":"2026-01-20","end_date":"2026-01-10"
    })
    assert response.status_code==422


def test_agent_endpoint_uses_allowlisted_tool_with_deterministic_fallback(tmp_path):
    client,_=client_for(tmp_path)
    result=client.post("/api/agent/ask",json={"question":"مجموع فروش چقدر است؟"}).json()
    assert result["supported"] is True
    assert result["tool"]=="sales_summary"
    assert result["selection_mode"]=="deterministic"
    assert result["data"]["revenue_irr"]==97_020_435_000
    assert result["evidence"][0]["source"]=="daily_operations"


def test_agent_endpoint_uses_local_model_only_to_select_tool(tmp_path):
    class FakeLocalProvider:
        name="ollama-local"
        def select_tool(self,question,tools):
            assert question=="هر منطقه چقدر فروش داشته؟"
            assert {item["name"] for item in tools}=={
                "sales_summary","top_product","region_performance",
                "scrap_by_product","inventory_snapshot","daily_trend"
            }
            return "region_performance"
        def explain(self,question,deterministic_answer,evidence):
            assert "منطقه" in deterministic_answer
            assert evidence[0]["source"]=="daily_operations"
            return "مقایسه مناطق بر اساس داده SQL انجام شد."
    path=tmp_path/"agent.sqlite3"
    initialize_database(path)
    client=TestClient(create_app(path,ai_provider=FakeLocalProvider()))
    result=client.post("/api/agent/ask",json={
        "question":"هر منطقه چقدر فروش داشته؟",
        "start_date":"2026-01-10","end_date":"2026-01-19"
    }).json()
    assert result["tool"]=="region_performance"
    assert result["selection_mode"]=="ollama-tool-selection"
    assert result["period"]=={"start":"2026-01-10","end":"2026-01-19"}
    assert result["explanation"]=="مقایسه مناطق بر اساس داده SQL انجام شد."
    assert result["data"][0]["region"]=="South"


def test_agent_rejects_model_tool_name_outside_allowlist(tmp_path):
    class MaliciousProvider:
        name="ollama-local"
        def select_tool(self,question,tools):
            return "execute_sql"
        def explain(self,*args):
            raise AssertionError("unsupported model selection must not reach explanation")
    path=tmp_path/"agent.sqlite3"
    initialize_database(path)
    client=TestClient(create_app(path,ai_provider=MaliciousProvider()))
    result=client.post("/api/agent/ask",json={
        "question":"مجموع فروش چقدر است؟"
    }).json()
    assert result["supported"] is True
    assert result["tool"]=="sales_summary"
    assert result["selection_mode"]=="deterministic-fallback"


def test_agent_returns_unsupported_for_question_without_tool(tmp_path):
    client,_=client_for(tmp_path)
    result=client.post("/api/agent/ask",json={"question":"آب و هوای فردا چطور است؟"}).json()
    assert result["supported"] is False
    assert result["tool"] is None
    assert result["evidence"]==[]


def test_empty_selected_period_is_reported_as_no_data_not_zero(tmp_path):
    client,_=client_for(tmp_path)
    params={"start_date":"2025-01-01","end_date":"2025-01-31"}
    summary=client.get("/api/summary",params=params).json()
    analyst=client.post("/api/analyst",json={"question":"مجموع فروش چقدر است؟",**params}).json()
    tool=client.post("/api/tools/sales_summary",json=params).json()
    agent=client.post("/api/agent/ask",json={"question":"مجموع فروش چقدر است؟",**params}).json()
    assert summary["data_available"] is False
    assert analyst["supported"] is False and analyst["period"]=={"start":"2025-01-01","end":"2025-01-31"}
    assert tool["data"] is None and tool["evidence"]["rows_found"]==0
    assert agent["supported"] is False


def test_csv_preview_endpoint_validates_but_never_persists(tmp_path):
    client,path=client_for(tmp_path)
    with closing(connect(path,readonly=True)) as db:
        before=db.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0]
    csv_body=chr(10).join([
        "operation_date,region,product,units_sold,revenue_irr,production_units,scrap_units,inventory_units",
        "2026-01-01,North,Black Tea 500g,10,1000,12,1,20",
    ])+chr(10)
    response=client.post("/api/import/preview",content=csv_body.encode("utf-8"),headers={"Content-Type":"text/csv"})
    assert response.status_code==200
    assert response.json()["persisted"] is False
    assert response.json()["row_count"]==1
    with closing(connect(path,readonly=True)) as db:
        after=db.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0]
    assert before==after


def test_csv_preview_endpoint_rejects_wrong_content_type(tmp_path):
    client,_=client_for(tmp_path)
    response=client.post("/api/import/preview",content="not csv",headers={"Content-Type":"text/plain"})
    assert response.status_code==415

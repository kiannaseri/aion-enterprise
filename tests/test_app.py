from fastapi.testclient import TestClient

from app.main import create_app


def client_for(tmp_path):
    return TestClient(create_app(tmp_path / "test.sqlite3"))


def ask(client, question):
    response = client.post("/api/analyst", json={"question": question})
    assert response.status_code == 200
    return response.json()


def test_health_and_synthetic_mode(tmp_path):
    response = client_for(tmp_path).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "data_mode": "synthetic"}


def test_summary_is_calculated_and_nonzero(tmp_path):
    response = client_for(tmp_path).get("/api/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["data_mode"] == "synthetic"
    assert body["revenue_irr"] > 0
    assert body["production_units"] >= body["scrap_units"]
    assert 0 <= body["scrap_rate_percent"] <= 100


def test_trends_and_operations_are_returned(tmp_path):
    client = client_for(tmp_path)
    trends = client.get("/api/trends").json()
    operations = client.get("/api/operations?limit=5").json()
    assert len(trends) <= 30
    assert len(trends) > 0
    assert len(operations) == 5
    assert all("operation_date" in row for row in operations)


def test_analyst_answers_supported_scrap_question_with_evidence(tmp_path):
    body = ask(client_for(tmp_path), "نرخ ضایعات چقدر است؟")
    assert body["supported"] is True
    assert body["metric"] == "scrap_rate_percent"
    assert body["evidence"][0]["production_units"] > 0


def test_analyst_supports_production_inventory_and_sales_volume(tmp_path):
    client = client_for(tmp_path)
    production = ask(client, "مجموع تولید چقدر است؟")
    inventory = ask(client, "موجودی انبار چقدر است؟")
    volume = ask(client, "تعداد فروش چقدر است؟")
    assert production["metric"] == "production_units"
    assert inventory["metric"] == "latest_inventory_units"
    assert volume["metric"] == "units_sold"
    assert inventory["evidence"][0]["inventory_units"] > 0


def test_analyst_supports_best_performing_region(tmp_path):
    body = ask(client_for(tmp_path), "کدام منطقه بیشترین فروش را دارد؟")
    assert body["supported"] is True
    assert body["metric"] == "top_region_by_revenue"
    assert body["evidence"][0]["region"] in {"North", "Central", "South"}


def test_analyst_refuses_unsupported_question(tmp_path):
    body = ask(client_for(tmp_path), "آب و هوای فردا چطور است؟")
    assert body["supported"] is False
    assert body["evidence"] == []


def test_analyst_rejects_empty_question(tmp_path):
    response = client_for(tmp_path).post("/api/analyst", json={"question": ""})
    assert response.status_code == 422


def test_dashboard_is_served(tmp_path):
    response = client_for(tmp_path).get("/")
    assert response.status_code == 200
    assert "AION Enterprise" in response.text

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.solvers.neural import neural_available

client = TestClient(app)
BASE = {"n_orders": 30, "seed": 2, "time_limit_s": 3}


@pytest.mark.integration
def test_health_and_meta():
    assert client.get("/api/health").json() == {"status": "ok"}
    meta = client.get("/api/meta").json()
    assert meta["depot"]["name"].startswith("IA DELIVERY") and len(meta["engines"]) == 5


@pytest.mark.integration
def test_scenario_preview_lists_orders():
    data = client.post("/api/scenario", json=BASE).json()
    assert len(data["orders"]) + len(data["rejected"]) == 30


@pytest.mark.integration
def test_plan_with_ortools_returns_a_valid_solution():
    data = client.post("/api/plan", json={**BASE, "engine": "ortools"}).json()
    assert data["kpis"]["valid"] and data["kpis"]["on_time_pct"] == 100
    served = [s["order_id"] for r in data["routes"] for s in r["stops"]]
    assert len(served) == len(set(served)) == 30
    assert data["kpis"]["fleet"] <= data["kpis"]["trips"]


@pytest.mark.integration
@pytest.mark.skipif(not neural_available(), reason="neural weights not trained")
def test_plan_with_neural_engine():
    data = client.post("/api/plan", json={**BASE, "engine": "neural"}).json()
    assert data["kpis"]["valid"] and data["kpis"]["engine"] == "neural"


@pytest.mark.integration
def test_compare_returns_one_row_per_engine():
    data = client.post("/api/compare", json={**BASE, "engines": ["nearest", "single"]}).json()
    assert [r["engine"] for r in data["rows"]] == ["nearest", "single"]
    assert min(r["gap_pct"] for r in data["rows"]) == pytest.approx(0)


@pytest.mark.integration
def test_unknown_engine_and_bad_values_are_rejected():
    assert client.post("/api/plan", json={**BASE, "engine": "magic"}).status_code == 422
    assert client.post("/api/plan", json={**BASE, "n_orders": 0}).status_code == 422
    assert client.post("/api/plan", json={**BASE, "freshness": 5}).status_code == 422


@pytest.mark.integration
def test_static_frontend_is_served():
    page = client.get("/")
    assert page.status_code == 200 and "IA Delivery" in page.text


@pytest.mark.integration
def test_roads_endpoint_reports_service_errors(monkeypatch):
    from src import api, roads

    def fail(points):
        raise roads.RoadServiceError("offline")

    monkeypatch.setattr(api, "road_route", fail)
    response = client.post("/api/roads", json={"points": [[2.4, 41.5], [-3.7, 40.4]]})
    assert response.status_code == 502


@pytest.mark.integration
def test_roads_endpoint_validates_input():
    assert client.post("/api/roads", json={"points": [[2.4, 41.5]]}).status_code == 422


@pytest.mark.integration
def test_custom_orders_roundtrip():
    template = client.get("/api/orders/template.csv").content.decode("utf-8-sig")
    imported = client.post("/api/import", json={"csv": template}).json()
    assert imported["errors"] == [] and len(imported["orders"]) == 3
    plan = client.post("/api/plan", json={"engine": "nearest", "orders": imported["orders"]}).json()
    assert plan["kpis"]["orders"] == 3 and plan["kpis"]["on_time_pct"] == 100


@pytest.mark.integration
def test_import_reports_errors_with_line_numbers():
    csv = "pedido;fecha;destino;producto;cantidad\n1;2026-11-25;Atlantida;Leche Entera 1;5\n2;mañana;Sevilla;Leche Entera 1;5\n"
    errors = client.post("/api/import", json={"csv": csv}).json()["errors"]
    assert len(errors) == 2 and errors[0].startswith("Línea 2") and errors[1].startswith("Línea 3")


@pytest.mark.integration
def test_import_accepts_province_name_as_destination():
    csv = "pedido,fecha,destino,producto,cantidad\n7,25/11/2026,Sevilla,Leche Entera 1,40\n"
    data = client.post("/api/import", json={"csv": csv}).json()
    assert data["errors"] == [] and data["orders"][0]["lines"] == [[1, 40]]


@pytest.mark.integration
def test_auto_engine_picks_the_cheapest_plan():
    auto = client.post("/api/plan", json={**BASE, "engine": "auto"}).json()
    assert auto["kpis"]["engine"] == "auto" and auto["kpis"]["engine_chosen"] in ("ortools", "neural", "nearest")
    nearest = client.post("/api/plan", json={**BASE, "engine": "nearest"}).json()
    assert auto["kpis"]["km"] <= nearest["kpis"]["km"] + 1e-6

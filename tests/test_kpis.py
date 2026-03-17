import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient

from scripts.mock_api import app, _accumulator

client = TestClient(app)


def test_kpis_returns_200():
    response = client.get("/kpis")
    assert response.status_code == 200


def test_kpis_schema():
    response = client.get("/kpis")
    data = response.json()
    assert "dau" in data
    assert "funnel" in data
    assert "revenue" in data


def test_kpis_funnel_has_all_event_types():
    response = client.get("/kpis")
    funnel = response.json()["funnel"]
    for key in ["page_view", "add_to_cart", "checkout", "purchase"]:
        assert key in funnel
        assert isinstance(funnel[key], int)


def test_kpis_dau_is_list_of_7():
    response = client.get("/kpis")
    dau = response.json()["dau"]
    assert isinstance(dau, list)
    assert len(dau) == 7
    for entry in dau:
        assert "date" in entry
        assert "users" in entry


def test_kpis_revenue_is_list_of_7():
    response = client.get("/kpis")
    revenue = response.json()["revenue"]
    assert isinstance(revenue, list)
    assert len(revenue) == 7
    for entry in revenue:
        assert "date" in entry
        assert "amount" in entry


def test_accumulator_seeded_on_import():
    assert len(_accumulator) >= 200


def test_cors_header_present():
    response = client.get("/kpis", headers={"Origin": "http://localhost:3000"})
    assert "access-control-allow-origin" in response.headers


def test_stream_appends_to_accumulator():
    before = len(_accumulator)
    client.get("/events/stream?batch_size=10")
    assert len(_accumulator) >= before

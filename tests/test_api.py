"""Kiểm thử API tính toán và tệp tĩnh (đã đăng nhập)."""
import json

import pytest


@pytest.fixture
def sample(admin):
    return admin.call("GET", "/api/defaults")["json"]


def test_health_public(client):
    r = client.call("GET", "/api/health")
    assert r["status"] == 200 and r["json"]["status"] == "ok"
    assert r["headers"]["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("name", ["options", "defaults", "materials", "ranges", "soils", "k65"])
def test_data_endpoints(admin, name):
    r = admin.call("GET", f"/api/{name}")
    assert r["status"] == 200 and r["json"] is not None


def test_index_and_assets_served(client):
    r = client.call("GET", "/")
    assert r["status"] == 200 and b"ADM-Pro" in r["body"]
    assert client.call("GET", "/login.html")["status"] == 200
    assert client.call("GET", "/assets/css/app.css")["status"] == 200
    assert client.call("GET", "/assets/js/app.js")["status"] == 200
    assert client.call("GET", "/admin/")["status"] == 200
    assert client.call("GET", "/admin")["status"] == 308


def test_path_traversal_blocked(client):
    assert client.call("GET", "/../admpro/wsgi.py")["status"] == 404
    assert client.call("GET", "/assets/../../requirements.txt")["status"] == 404


def test_unknown_routes(admin):
    assert admin.call("GET", "/api/nope")["status"] == 404
    assert admin.call("DELETE", "/api/calc")["status"] == 405


def test_calc_sample(admin, sample):
    r = admin.call("POST", "/api/calc", sample)
    assert r["status"] == 200
    data = r["json"]
    assert len(data["results"]) == len(sample["alternatives"]) >= 2
    assert data["eyc"]["Eyc"] > 0 and data["model"]


def test_docx_sample(admin, sample):
    r = admin.call("POST", "/api/docx", sample)
    assert r["status"] == 200
    assert r["body"][:2] == b"PK"                       # .docx là tệp zip
    assert "attachment" in r["headers"]["Content-Disposition"]


def test_bad_json_and_validation(admin, sample):
    env_body = admin.call("POST", "/api/calc", None)
    assert env_body["status"] == 411                    # thiếu nội dung
    bad = json.loads(json.dumps(sample))
    bad["project"]["E0"] = "abc"
    assert admin.call("POST", "/api/calc", bad)["status"] == 400


def test_body_size_limit(admin, monkeypatch):
    from admpro import web
    monkeypatch.setattr(web, "MAX_BODY", 10)
    assert admin.call("POST", "/api/calc", {"x": "y" * 50})["status"] == 413

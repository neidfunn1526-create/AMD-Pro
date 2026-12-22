"""Kiểm thử ứng dụng WSGI không cần mở cổng mạng."""
import io
import json

import pytest

from admpro.wsgi import app


def call(method, path, body=None):
    raw = json.dumps(body).encode() if body is not None else b""
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "CONTENT_LENGTH": str(len(raw)),
           "wsgi.input": io.BytesIO(raw)}
    out = {}

    def start(status, headers):
        out["status"], out["headers"] = int(status.split()[0]), dict(headers)

    out["body"] = b"".join(app(env, start))
    return out


@pytest.fixture(scope="module")
def sample():
    return json.loads(call("GET", "/api/defaults")["body"])


def test_health():
    r = call("GET", "/api/health")
    assert r["status"] == 200 and json.loads(r["body"])["status"] == "ok"
    assert r["headers"]["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("name", ["options", "defaults", "materials", "ranges", "soils", "k65"])
def test_data_endpoints(name):
    r = call("GET", f"/api/{name}")
    assert r["status"] == 200
    json.loads(r["body"])


def test_index_and_assets_served():
    r = call("GET", "/")
    assert r["status"] == 200 and b"ADM-Pro" in r["body"]
    assert call("GET", "/assets/css/app.css")["status"] == 200
    assert call("GET", "/assets/js/app.js")["status"] == 200


def test_path_traversal_blocked():
    assert call("GET", "/../admpro/wsgi.py")["status"] == 404
    assert call("GET", "/assets/../../requirements.txt")["status"] == 404


def test_unknown_routes():
    assert call("GET", "/api/nope")["status"] == 404
    assert call("DELETE", "/api/calc")["status"] == 405


def test_calc_sample(sample):
    r = call("POST", "/api/calc", sample)
    assert r["status"] == 200
    data = json.loads(r["body"])
    assert len(data["results"]) == len(sample["alternatives"]) >= 2
    assert data["eyc"]["Eyc"] > 0 and data["model"]


def test_docx_sample(sample):
    r = call("POST", "/api/docx", sample)
    assert r["status"] == 200
    assert r["body"][:2] == b"PK"                       # .docx là tệp zip
    assert "attachment" in r["headers"]["Content-Disposition"]


def test_bad_json_and_validation(sample):
    env = {"REQUEST_METHOD": "POST", "PATH_INFO": "/api/calc", "CONTENT_LENGTH": "3", "wsgi.input": io.BytesIO(b"{{{")}
    got = {}
    app(env, lambda s, h: got.update(status=int(s.split()[0])))
    assert got["status"] == 400
    bad = json.loads(json.dumps(sample))
    bad["project"]["E0"] = "abc"
    assert call("POST", "/api/calc", bad)["status"] == 400


def test_body_size_limit():
    env = {"REQUEST_METHOD": "POST", "PATH_INFO": "/api/calc", "CONTENT_LENGTH": str(50 * 1024 * 1024),
           "wsgi.input": io.BytesIO(b"")}
    got = {}
    app(env, lambda s, h: got.update(status=int(s.split()[0])))
    assert got["status"] == 413

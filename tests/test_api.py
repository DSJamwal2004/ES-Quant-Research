"""Integration tests for the research API, store and reproducibility guarantees."""

import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ES_RESEARCH_DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("RESEARCH_API_TOKEN", raising=False)
    from src.api.app import app
    with TestClient(app) as c:
        yield c


def test_health_and_datasets(client):
    assert client.get("/api/health").json()["status"] == "ok"
    ds = {d["id"]: d for d in client.get("/api/datasets").json()}
    assert ds["es-daily-synthetic"]["provenance"] == "synthetic"
    assert ds["es-daily-synthetic"]["quality_status"] == "fail"   # splice detected
    detail = client.get("/api/datasets/es-daily-synthetic").json()
    codes = {i["code"] for i in detail["quality"]["issues"]}
    assert {"suspected_splice", "constant_volatility_signature"} <= codes
    assert "path" not in detail


def test_run_persist_rerun_reproducible(client):
    body = {"dataset_id": "es-daily-synthetic", "name": "t",
            "config": {"start": "2015-01-01", "end": "2019-12-31"}}
    r = client.post("/api/experiments", json=body)
    assert r.status_code == 201
    e = r.json()
    assert e["status"] == "completed"
    assert e["dataset_provenance"] == "synthetic"
    assert e["equity"]["date"][0] >= "2015-01-01" and e["equity"]["date"][-1] <= "2019-12-31"
    assert e["config"]["strategy"]["lookback"] == 20            # defaults normalised & stored
    assert len(e["dataset_sha256"]) == 64
    rr = client.post(f"/api/experiments/{e['id']}/rerun").json()
    assert rr["parent_id"] == e["id"]
    assert rr["metrics"]["values"] == e["metrics"]["values"]
    assert rr["trades"] == e["trades"]


def test_validation_rejects_bad_config(client):
    bad = [{"strategy": {"lookback": 2}}, {"strategy": {"allow_long": False, "allow_short": False}},
           {"sizing": {"min_contracts": 5, "max_contracts": 2}}, {"start": "2020-01-01", "end": "2019-01-01"},
           {"start": "01/01/2020"}]
    for cfg in bad:
        r = client.post("/api/experiments", json={"dataset_id": "es-daily-synthetic", "name": "x", "config": cfg})
        assert r.status_code == 422, cfg
    assert client.post("/api/experiments", json={"dataset_id": "../etc", "name": "x"}).status_code == 422


def test_too_short_dataset_fails_cleanly(client):
    r = client.post("/api/experiments", json={"dataset_id": "es-daily-qc-2024q1", "name": "x",
                                              "config": {"strategy": {"lookback": 60}}})
    assert r.status_code == 422
    failed = [x for x in client.get("/api/experiments").json() if x["status"] == "failed"]
    assert failed and failed[0]["error"]


def test_token_required_when_configured(client, monkeypatch):
    monkeypatch.setenv("RESEARCH_API_TOKEN", "s3cret")
    body = {"dataset_id": "es-daily-synthetic", "name": "x", "config": {"start": "2018-01-01"}}
    assert client.post("/api/experiments", json=body).status_code == 401
    ok = client.post("/api/experiments", json=body, headers={"Authorization": "Bearer s3cret"})
    assert ok.status_code == 201
    assert client.get("/api/experiments").status_code == 200        # reads stay open


def test_csv_exports_and_compare_and_delete(client):
    e = client.post("/api/experiments", json={"dataset_id": "es-daily-synthetic", "name": "a",
                                              "config": {"start": "2012-01-01", "end": "2016-12-31"}}).json()
    t = client.get(f"/api/experiments/{e['id']}/trades.csv")
    assert t.status_code == 200 and t.text.startswith("signal_date,")
    q = client.get(f"/api/experiments/{e['id']}/equity.csv")
    assert q.text.startswith("date,equity,benchmark")
    cmp = client.get(f"/api/compare?ids={e['id']}").json()["experiments"][0]
    assert cmp["curve"]["growth"][0] == pytest.approx(1.0)
    assert client.delete(f"/api/experiments/{e['id']}").status_code == 200
    assert client.get(f"/api/experiments/{e['id']}").status_code == 404


def test_metrics_are_json_safe(client):
    e = client.post("/api/experiments", json={"dataset_id": "es-daily-synthetic", "name": "a",
                                              "config": {"start": "2013-01-01", "end": "2013-03-01"}}).json()
    json.dumps(e, allow_nan=False)  # no NaN/inf anywhere in the payload

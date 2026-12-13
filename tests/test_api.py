import pytest
from fastapi.testclient import TestClient

from app import copilot
from app.data import get_catalog
from app.main import app

client = TestClient(app)
MAYA = next(p for p in get_catalog().presets if p["id"] == "maya")


def body(**extra):
    return {"profession": "nursing", "licenses": MAYA["licenses"],
            "credits": MAYA["credits"], "today": "2026-12-06", **extra}


def test_meta():
    r = client.get("/api/meta")
    assert r.status_code == 200
    data = r.json()
    assert data["states_by_profession"]["nursing"] == ["CA", "FL", "TX"]
    assert {p["id"] for p in data["presets"]} == {"maya", "jordan", "priya"}
    assert "FL" in data["default_expiry"]["nursing"]
    assert isinstance(data["copilot_live"], bool)


def test_analyze_endpoint_maya():
    r = client.post("/api/analyze", json=body())
    assert r.status_code == 200
    data = r.json()
    assert data["analysis"]["states"][0]["state"] == "FL"
    assert data["plan"]["remaining_gaps"] == []


@pytest.mark.parametrize("licenses", [
    [],
    [{"state": s, "expires_on": "2027-06-30"} for s in ("FL", "TX", "CA", "FL")],
    [{"state": "NY", "expires_on": "2027-06-30"}],
    [{"state": "FL", "expires_on": "2027-06-30"}, {"state": "FL", "expires_on": "2027-07-31"}],
])
def test_analyze_rejects_bad_states(licenses):
    r = client.post("/api/analyze", json=body(licenses=licenses))
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_analyze_rejects_bad_profession():
    assert client.post("/api/analyze", json=body(profession="law")).status_code == 422


def test_parse_credits_upload():
    csv = "title,provider,completed_on,hours,topics,states_valid\nA,X,2026-01-01,2,general,any\n"
    r = client.post("/api/parse-credits", files={"file": ("c.csv", csv, "text/csv")})
    assert r.status_code == 200
    assert len(r.json()["credits"]) == 1


def test_sample_csv_parses():
    r = client.get("/api/sample.csv")
    assert r.status_code == 200
    up = client.post("/api/parse-credits", files={"file": ("s.csv", r.text, "text/csv")})
    assert len(up.json()["credits"]) == 3 and up.json()["errors"] == []


def test_copilot_endpoint_falls_back(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(copilot, "has_credentials", lambda: False)
    r = client.post("/api/copilot", json=body(question="What's due first?"))
    assert r.status_code == 200
    assert r.headers["x-copilot-mode"] == "demo"
    assert "Florida" in r.text

    def boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr(copilot, "has_credentials", lambda: True)
    monkeypatch.setattr(copilot, "_claude_stream", boom)
    r = client.post("/api/copilot", json=body(question="What's due first?"))
    assert r.status_code == 200
    assert "Florida" in r.text


def test_index_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "illustrative sample data" in r.text


@pytest.mark.parametrize("bad_credit", [
    {"completed_on": "2026-01-01", "hours": 2, "topics": ["general"]},                      # no title
    {"title": 5, "completed_on": "2026-01-01", "hours": 2, "topics": ["general"]},          # non-string title
    {"title": "A", "completed_on": "2026-01-01", "hours": "nan", "topics": ["general"]},    # NaN hours
    {"title": "A", "completed_on": "2026-01-01", "hours": -5, "topics": ["general"]},       # negative hours
    {"title": "A", "completed_on": "not-a-date", "hours": 2, "topics": ["general"]},        # bad date
    {"title": "A", "completed_on": "2026-01-01", "hours": 2, "topics": "general"},          # topics not a list
])
def test_malformed_credit_is_422_not_500(bad_credit):
    credits = [{"id": "x", **bad_credit}]
    assert client.post("/api/analyze", json=body(credits=credits)).status_code == 422
    assert client.post("/api/copilot", json=body(credits=credits, question="hi")).status_code == 422


def test_index_is_not_cached():
    # Browsers must re-check the page so they pick up new versions of the app.
    assert client.get("/").headers.get("cache-control") == "no-cache"


def test_copilot_rejects_overlong_question():
    r = client.post("/api/copilot", json=body(question="x" * 501))
    assert r.status_code == 422


def test_daily_limit_switches_to_builtin_answers(monkeypatch):
    from app import main
    calls = []
    monkeypatch.setattr(copilot, "has_credentials", lambda: True)
    monkeypatch.setattr(copilot, "_claude_stream", lambda *a, **k: calls.append(1) or iter(["Live answer."]))
    monkeypatch.setattr(main, "DAILY_LIMIT", 2)
    monkeypatch.setattr(main, "_usage", {})
    modes = [client.post("/api/copilot", json=body(question="What's due first?")).headers["x-copilot-mode"]
             for _ in range(3)]
    assert modes == ["live", "live", "demo"]
    assert len(calls) == 2

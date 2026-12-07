from datetime import date, timedelta

from app.data import load_catalog
from app.engine import analyze, default_expiry

TODAY = date(2026, 12, 6)
CAT = load_catalog()


def preset(pid):
    return next(p for p in CAT.presets if p["id"] == pid)


def run(pid):
    p = preset(pid)
    return analyze(p["profession"], p["licenses"], p["credits"], CAT, TODAY)


def by_state(result):
    return {s["state"]: s for s in result["states"]}


def credit(cid, hours, topics, completed_on="2026-06-01", states_valid="any"):
    return {"id": cid, "title": cid, "provider": "x", "completed_on": completed_on,
            "hours": hours, "topics": topics, "states_valid": states_valid}


def test_maya_preset_statuses():
    s = by_state(run("maya"))
    assert s["FL"]["status"] == "at_risk"
    assert s["FL"]["days_left"] == 56
    assert s["TX"]["status"] == "on_track"
    assert s["CA"]["status"] == "on_track"


def test_topic_gap_even_when_hours_met():
    res = analyze("nursing", [{"state": "FL", "expires_on": "2027-09-30"}],
                  [credit("g", 24, ["general"])], CAT, TODAY)
    fl = res["states"][0]
    assert fl["total_gap"] == 0
    assert len(fl["topic_gaps"]) == 4
    assert fl["status"] != "complete"


def test_credit_outside_window_ignored():
    res = analyze("nursing", [{"state": "CA", "expires_on": "2027-07-06"}],
                  [credit("old", 5, ["general"], completed_on="2025-01-01")], CAT, TODAY)
    ca = res["states"][0]
    assert ca["hours_have"] == 0
    assert {"id": "old", "reason": "outside current cycle"} in ca["ignored_credits"]


def test_future_dated_credit_ignored():
    res = analyze("nursing", [{"state": "CA", "expires_on": "2027-07-06"}],
                  [credit("future", 5, ["general"], completed_on="2027-01-01")], CAT, TODAY)
    assert res["states"][0]["hours_have"] == 0


def test_state_specific_credit():
    res = analyze(
        "nursing",
        [{"state": "FL", "expires_on": "2027-09-30"}, {"state": "TX", "expires_on": "2027-09-30"}],
        [credit("fl", 2, ["fl_laws_rules"], states_valid=["FL"])], CAT, TODAY)
    s = by_state(res)
    assert "fl_laws_rules" not in {g["topic_id"] for g in s["FL"]["topic_gaps"]}
    assert "fl" in s["FL"]["counted_credit_ids"]
    assert {"id": "fl", "reason": "not valid in TX"} in s["TX"]["ignored_credits"]


def test_overdue_and_boundary():
    def status(expires):
        res = analyze("nursing", [{"state": "CA", "expires_on": expires.isoformat()}], [], CAT, TODAY)
        return res["states"][0]["status"]

    assert status(TODAY - timedelta(days=1)) == "overdue"
    assert status(TODAY + timedelta(days=90)) == "at_risk"
    assert status(TODAY + timedelta(days=91)) == "on_track"


def test_summary_next_deadline():
    summary = run("maya")["summary"]
    assert summary["next_deadline"]["state"] == "FL"
    assert summary["needs_action"] == 3
    assert summary["total"] == 3


def test_jordan_and_priya():
    j = by_state(run("jordan"))
    assert j["TX"]["status"] == "at_risk"
    assert j["FL"]["status"] == "on_track"
    assert j["FL"]["total_gap"] == 0  # hours met, ethics still missing
    assert run("priya")["states"][0]["status"] == "complete"


def test_default_expiry_is_month_end():
    rule = CAT.rules[("nursing", "FL")]
    assert default_expiry(rule, TODAY) == date(2027, 12, 31)

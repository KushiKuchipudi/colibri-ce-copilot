from datetime import date

from app.data import load_catalog
from app.engine import analyze
from app.recommend import build_plan

TODAY = date(2026, 12, 6)
CAT = load_catalog()


def plan_for(profession, licenses, credits):
    return build_plan(analyze(profession, licenses, credits, CAT, TODAY), profession, CAT, credits)


def preset_plan(pid):
    p = next(p for p in CAT.presets if p["id"] == pid)
    return plan_for(p["profession"], p["licenses"], p["credits"])


def test_plan_closes_all_gaps_for_maya():
    plan = preset_plan("maya")
    assert plan["items"]
    assert plan["remaining_gaps"] == []


def test_plan_closes_all_gaps_for_jordan():
    assert preset_plan("jordan")["remaining_gaps"] == []


def test_multi_state_course_preferred():
    plan = plan_for("nursing",
                    [{"state": "FL", "expires_on": "2027-09-30"},
                     {"state": "TX", "expires_on": "2027-09-30"}], [])
    ht = [i for i in plan["items"] if "human_trafficking" in i["course"]["topics"]]
    assert len(ht) == 1
    assert ht[0]["states"] == ["FL", "TX"]
    assert ht[0]["multi_state"] is True
    assert plan["remaining_gaps"] == []


def test_complete_profile_has_empty_plan():
    plan = preset_plan("priya")
    assert plan["items"] == []
    assert plan["total_price"] == 0


def test_no_course_outside_profession():
    for pid in ("maya", "jordan"):
        p = next(p for p in CAT.presets if p["id"] == pid)
        for item in preset_plan(pid)["items"]:
            assert item["course"]["profession"] == p["profession"]


def test_totals_match_items():
    plan = preset_plan("maya")
    assert plan["total_hours"] == sum(i["course"]["hours"] for i in plan["items"])
    assert plan["total_price"] == sum(i["course"]["price"] for i in plan["items"])


def test_maya_plan_has_multi_state_course():
    items = preset_plan("maya")["items"]
    ht = next(i for i in items if "human_trafficking" in i["course"]["topics"])
    assert ht["states"] == ["FL", "TX"]
    assert ht["multi_state"] is True


def test_already_taken_course_not_recommended():
    p = next(p for p in CAT.presets if p["id"] == "maya")
    taken = {c["title"].lower() for c in p["credits"]}
    for item in preset_plan("maya")["items"]:
        assert item["course"]["title"].lower() not in taken


def test_course_taken_in_previous_cycle_is_recommended_again():
    old = {"id": "o", "title": "Human Trafficking: Recognize & Respond", "provider": "x",
           "completed_on": "2023-05-01", "hours": 2, "topics": ["human_trafficking"], "states_valid": "any"}
    plan = plan_for("nursing", [{"state": "FL", "expires_on": "2027-09-30"}], [old])
    assert plan["remaining_gaps"] == []
    assert any(i["course"]["id"] == "n-trafficking" for i in plan["items"])

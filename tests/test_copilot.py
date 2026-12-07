from datetime import date

from app.copilot import fallback_answer
from app.data import load_catalog
from app.engine import analyze
from app.recommend import build_plan

TODAY = date(2026, 12, 6)
CAT = load_catalog()
MAYA = next(p for p in CAT.presets if p["id"] == "maya")
ANALYSIS = analyze("nursing", MAYA["licenses"], MAYA["credits"], CAT, TODAY)
PLAN = build_plan(ANALYSIS, "nursing", CAT, MAYA["credits"])


def ask(q):
    return fallback_answer(q, ANALYSIS, PLAN)


def test_fallback_deadline():
    answer = ask("What's due first?")
    assert "Florida" in answer
    assert "56 days" in answer


def test_fallback_missing_state():
    answer = ask("What am I missing in Florida?")
    fl = next(s for s in ANALYSIS["states"] if s["state"] == "FL")
    for gap in fl["topic_gaps"]:
        assert gap["label"] in answer


def test_fallback_missing_by_code():
    assert "Implicit Bias" in ask("what do I need for CA")


def test_fallback_multi_state():
    answer = ask("Which course counts in the most states?")
    assert "Human Trafficking: Recognize & Respond" in answer


def test_fallback_hours_left():
    answer = ask("How many hours do I have left?")
    assert "4" in answer and "10" in answer  # FL 4h short, CA 10h short


def test_fallback_consequence():
    assert "renew" in ask("What happens if I miss Florida?").lower()


def test_fallback_unknown_question():
    assert "Try asking" in ask("tell me a joke")


def test_fallback_deadline_does_not_repeat_heading():
    assert ask("What's due first?").count("Florida (due") == 0


def test_hours_left_does_not_double_count_topic_hours():
    answer = ask("How many hours do I have left?")
    assert "including" in answer and "plus" not in answer


def test_hours_left_does_not_claim_full_coverage_with_remaining_gaps():
    plan = {**PLAN, "remaining_gaps": [{"state": "FL", "topic_id": "human_trafficking", "hours": 2}]}
    answer = fallback_answer("How many hours do I have left?", ANALYSIS, plan)
    assert "closes all of it" not in answer

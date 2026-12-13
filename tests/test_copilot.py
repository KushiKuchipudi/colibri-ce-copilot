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


def _stream(monkeypatch, claude):
    from app import copilot
    monkeypatch.setattr(copilot, "has_credentials", lambda: True)
    monkeypatch.setattr(copilot, "_claude_stream", claude)
    return "".join(copilot.stream_answer("What's due first?", ANALYSIS, PLAN, MAYA, CAT, TODAY))


def test_failed_live_call_is_labelled_as_builtin_answer(monkeypatch):
    from app import copilot

    def boom(*a, **k):
        raise RuntimeError("network down")
    out = _stream(monkeypatch, boom)
    assert out.startswith(copilot.FALLBACK_NOTICE)
    assert "Florida" in out


def test_successful_live_call_has_no_fallback_notice(monkeypatch):
    from app import copilot
    out = _stream(monkeypatch, lambda *a, **k: iter(["Florida first."]))
    assert out == "Florida first."
    assert copilot.FALLBACK_NOTICE not in out

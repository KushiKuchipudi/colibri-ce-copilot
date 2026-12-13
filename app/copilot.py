"""The compliance copilot: Claude when credentials exist, scripted answers otherwise.

The copilot never computes compliance. It only reads analyze() / build_plan() output,
so it can't contradict the dashboard.
"""
import json
import os
from collections.abc import Iterator
from datetime import date
from pathlib import Path

from app.data import Catalog

MODEL = os.environ.get("COPILOT_MODEL", "claude-opus-5-5")

SUGGESTED = [
    "What's due first?",
    "What am I missing in Florida?",
    "Which course counts in the most states?",
    "How many hours do I have left?",
    "What happens if I miss a deadline?",
]

STATE_NAMES = {"FL": "Florida", "TX": "Texas", "CA": "California"}


def has_credentials() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY")) or (Path.home() / ".config" / "anthropic").exists()


# ---------- scripted fallback ----------

def _fmt_hours(h: float) -> str:
    return f"{h:g} hour" + ("" if h == 1 else "s")


def _fmt_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def _mentioned_state(question: str, analysis: dict) -> dict | None:
    q = question.lower()
    words = set(q.replace("?", " ").replace(",", " ").split())
    for s in analysis["states"]:
        if s["state_name"].lower() in q or s["state"].lower() in words:
            return s
    return None


def _describe_gaps(s: dict, heading: bool = True) -> str:
    if s["status"] == "complete":
        return f"{s['state_name']}: you're fully compliant. Nothing left to take this cycle."
    parts = []
    if s["topic_gaps"]:
        topics = ", ".join(f"{g['label']} ({_fmt_hours(g['gap'])})" for g in s["topic_gaps"])
        parts.append(f"required topics still missing: {topics}")
    if s["total_gap"] > 0:
        parts.append(f"{_fmt_hours(s['total_gap'])} short of the {s['hours_required']}-hour total "
                     f"({s['hours_have']:g} counted so far)")
    text = "; ".join(parts) + "."
    if not heading:
        return text[0].upper() + text[1:]
    return f"{s['state_name']} (due {_fmt_date(s['expires_on'])}, {s['days_left']} days): " + text


def _answer_deadline(analysis, plan, question):
    nxt = analysis["summary"]["next_deadline"]
    if not nxt:
        return "You don't have any licenses set up yet."
    s = next(x for x in analysis["states"] if x["state"] == nxt["state"])
    if s["status"] == "complete":
        return (f"Your next renewal is {s['state_name']} on {_fmt_date(s['expires_on'])} "
                f"({s['days_left']} days), and you're already fully compliant there.")
    lead = (f"{s['state_name']} is due first: {_fmt_date(s['expires_on'])}, "
            f"which is {s['days_left']} days away.")
    if s["days_left"] < 0:
        lead = (f"{s['state_name']} is overdue: it expired {_fmt_date(s['expires_on'])}, "
                f"{-s['days_left']} days ago.")
    return lead + "\n\n" + _describe_gaps(s, heading=False) + "\n\n" + _plan_line(plan, s["state"])


def _plan_line(plan, state):
    picks = [i for i in plan["items"] if state in i["states"]]
    if not picks:
        return ""
    names = ", ".join(i["course"]["title"] for i in picks)
    return f"Your plan covers it with: {names}."


def _answer_missing(analysis, plan, question):
    s = _mentioned_state(question, analysis)
    states = [s] if s else analysis["states"]
    return "\n\n".join(_describe_gaps(x) for x in states)


def _answer_multi_state(analysis, plan, question):
    multi = sorted((i for i in plan["items"] if i["multi_state"]),
                   key=lambda i: -len(i["states"]))
    if not multi:
        if not plan["items"]:
            return "You have no gaps right now, so there's nothing to recommend."
        return ("None of your recommended courses overlap across states this cycle. "
                "Each one closes a gap in a single state.")
    lines = [f"• {i['course']['title']} ({_fmt_hours(i['course']['hours'])}, ${i['course']['price']}) "
             f"counts in {len(i['states'])} states: "
             + ", ".join(STATE_NAMES.get(st, st) for st in i["states"]) for i in multi]
    return "These courses count toward more than one of your licenses:\n" + "\n".join(lines)


def _answer_hours_left(analysis, plan, question):
    lines = []
    for s in analysis["states"]:
        topic_hours = sum(g["gap"] for g in s["topic_gaps"])
        if s["status"] == "complete":
            lines.append(f"• {s['state_name']}: done ({s['hours_have']:g}/{s['hours_required']} hours).")
        else:
            short = (f"{s['total_gap']:g} hours short of the total "
                     f"({s['hours_have']:g}/{s['hours_required']})")
            if topic_hours:
                short += (f", including {_fmt_hours(topic_hours)} of required topics" if s["total_gap"]
                          else f"; total hours are met but {_fmt_hours(topic_hours)} of required topics remain")
            lines.append(f"• {s['state_name']}: {short}.")
    tail = ""
    if plan["items"] and not plan["remaining_gaps"]:
        tail = (f"\n\nThe recommended plan closes all of it with {plan['total_hours']:g} hours "
                f"of courses (${plan['total_price']:g}).")
    elif plan["items"]:
        tail = ("\n\nThe recommended plan closes most of it, but some gaps can't be covered "
                "from the current catalog.")
    return "\n".join(lines) + tail


def _answer_consequence(analysis, plan, question):
    s = _mentioned_state(question, analysis) or next(
        (x for x in analysis["states"] if x["status"] != "complete"), None)
    where = f"in {s['state_name']} " if s else ""
    return (f"If you don't finish your CE before the deadline {where}you generally can't renew "
            "an active license on time. Most boards then require you to make up the hours, may "
            "add late fees or a disciplinary citation, and you can't practice on an expired "
            "license. The exact consequences vary by board, so check with your state board."
            + (f"\n\n{_describe_gaps(s)}" if s and s["status"] != "complete" else ""))


INTENTS = [
    (("due", "first", "deadline", "when"), _answer_deadline),
    (("most states", "count", "both", "twice", "overlap"), _answer_multi_state),
    (("missing", "need", "gap", "left to take"), _answer_missing),
    (("how many", "hours left", "remaining"), _answer_hours_left),
    (("miss", "late", "expire", "happens"), _answer_consequence),
]


def fallback_answer(question: str, analysis: dict, plan: dict) -> str:
    q = question.lower()
    for keywords, handler in INTENTS:
        if any(k in q for k in keywords):
            return handler(analysis, plan, question).strip()
    return ("I can answer questions about your licenses, gaps and deadlines. Try asking: "
            + " · ".join(f"\"{s}\"" for s in SUGGESTED))


# ---------- Claude ----------

SYSTEM_TEMPLATE = """You are the CE Compliance Copilot from Colibri Group. You help one licensed \
professional understand their continuing-education (CE) status across their states.

Today's date is {today}.

Ground every answer in the data below. It was computed by the app and is the source of truth:
- Use the hours, dates and day counts given. Never recompute or estimate them. Write whole \
hours without decimals (24 hours, not 24.0) and dates like 31 Jan 2027.
- Recommend only courses that appear in the recommended plan or the catalog below.
- If the data doesn't answer the question, say so briefly.
- Keep answers short (under 150 words), friendly and plain-spoken. Use short bullet lists when \
listing more than two things.
- When you state a rule, add a brief reminder that the rules here are illustrative sample data \
and should be verified with the state board.

PROFILE
{profile}

STATE RULES (illustrative sample data)
{rules}

COMPLIANCE ANALYSIS
{analysis}

RECOMMENDED PLAN
{plan}

CATALOG (courses for this profession)
{catalog}
"""


def _system_prompt(analysis, plan, profile, catalog: Catalog, today: date) -> str:
    profession = profile["profession"]
    rules = [catalog.rules[(profession, s["state"])] for s in analysis["states"]]
    courses = [{k: c[k] for k in ("title", "hours", "topics", "states_approved", "price")}
               for c in catalog.courses if c["profession"] == profession]
    slim_plan = {**plan, "items": [{"title": i["course"]["title"], "hours": i["course"]["hours"],
                                    "price": i["course"]["price"], "states": i["states"],
                                    "closes": i["closes"]} for i in plan["items"]]}
    dump = lambda x: json.dumps(x, indent=1)
    return SYSTEM_TEMPLATE.format(
        today=today.isoformat(),
        profile=dump({"profession": profession, "licenses": profile["licenses"],
                      "credits": profile["credits"]}),
        rules=dump(rules), analysis=dump(analysis), plan=dump(slim_plan), catalog=dump(courses))


def _claude_stream(system: str, question: str) -> Iterator[str]:
    import anthropic

    client = anthropic.Anthropic()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=2000,
        system=system,
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": question}],
    ) as stream:
        yield from stream.text_stream


FALLBACK_NOTICE = "(Claude isn't reachable right now, so this is a built-in answer.)\n\n"


def stream_answer(question: str, analysis: dict, plan: dict, profile: dict,
                  catalog: Catalog, today: date) -> Iterator[str]:
    """Yields answer text. Falls back to the scripted answer on any problem."""
    if not has_credentials():
        yield fallback_answer(question, analysis, plan)
        return
    sent_any = False
    try:
        for chunk in _claude_stream(_system_prompt(analysis, plan, profile, catalog, today), question):
            sent_any = True
            yield chunk
    except Exception:  # any API/network/auth problem: the demo must keep working
        if sent_any:
            yield "\n\n(Connection to the AI service was interrupted. Here's the quick answer.)\n\n"
        else:
            yield FALLBACK_NOTICE
        yield fallback_answer(question, analysis, plan)

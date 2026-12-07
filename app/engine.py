"""Gap analysis: which credits count in each state, and what's still missing.

Pure functions. The copilot and the UI only ever read this output.
"""
import calendar
from datetime import date

from app.data import Catalog

AT_RISK_DAYS = 90


def _add_months(d: date, months: int) -> date:
    total = d.year * 12 + (d.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def default_expiry(rule: dict, today: date) -> date:
    """Suggested expiry for a new license: end of the month, half a cycle from today."""
    d = _add_months(today, rule["cycle_months"] // 2)
    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def _valid_in(credit: dict, state: str) -> bool:
    valid = credit.get("states_valid", "any")
    return valid == "any" or state in valid


def _status(has_gaps: bool, days_left: int) -> str:
    if not has_gaps:
        return "complete"
    if days_left < 0:
        return "overdue"
    if days_left <= AT_RISK_DAYS:
        return "at_risk"
    return "on_track"


def analyze_state(profession: str, license: dict, credits: list[dict],
                  catalog: Catalog, today: date) -> dict:
    state = license["state"]
    rule = catalog.rules[(profession, state)]
    expires_on = date.fromisoformat(license["expires_on"])
    cycle_start = _add_months(expires_on, -rule["cycle_months"])

    counted, ignored = [], []
    for c in credits:
        completed = date.fromisoformat(c["completed_on"])
        if not (cycle_start <= completed <= today):
            ignored.append({"id": c["id"], "reason": "outside current cycle"})
        elif not _valid_in(c, state):
            ignored.append({"id": c["id"], "reason": f"not valid in {state}"})
        else:
            counted.append(c)

    hours_have = sum(float(c["hours"]) for c in counted)
    topic_gaps, topics_met = [], []
    for t in rule["mandatory_topics"]:
        have = sum(float(c["hours"]) for c in counted if t["topic_id"] in c["topics"])
        entry = {"topic_id": t["topic_id"], "label": catalog.topic_label(t["topic_id"]),
                 "required": t["hours"], "have": have}
        if have < t["hours"]:
            topic_gaps.append({**entry, "gap": t["hours"] - have})
        else:
            topics_met.append(entry)

    total_gap = max(0.0, rule["total_hours"] - hours_have)
    days_left = (expires_on - today).days
    return {
        "state": state,
        "state_name": rule["state_name"],
        "license_label": rule["license_label"],
        "status": _status(bool(topic_gaps) or total_gap > 0, days_left),
        "expires_on": expires_on.isoformat(),
        "days_left": days_left,
        "cycle_start": cycle_start.isoformat(),
        "hours_have": hours_have,
        "hours_required": rule["total_hours"],
        "total_gap": total_gap,
        "topic_gaps": topic_gaps,
        "topics_met": topics_met,
        "counted_credit_ids": [c["id"] for c in counted],
        "ignored_credits": ignored,
    }


def analyze(profession: str, licenses: list[dict], credits: list[dict],
            catalog: Catalog, today: date) -> dict:
    states = sorted(
        (analyze_state(profession, lic, credits, catalog, today) for lic in licenses),
        key=lambda s: s["expires_on"],
    )
    needing = [s for s in states if s["status"] != "complete"]
    upcoming = [s for s in needing if s["days_left"] >= 0] or needing or states
    nxt = upcoming[0] if upcoming else None
    return {
        "states": states,
        "summary": {
            "needs_action": len(needing),
            "total": len(states),
            "next_deadline": (
                {"state": nxt["state"], "state_name": nxt["state_name"],
                 "date": nxt["expires_on"], "days_left": nxt["days_left"]}
                if nxt else None
            ),
        },
    }

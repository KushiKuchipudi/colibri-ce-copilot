"""Builds a course plan from the mock Colibri catalog that closes every gap.

Greedy: topic gaps first (weighted x2), then remaining total hours, picking the
course with the best gap-hours-closed per dollar. Courses that close gaps in
several states at once win naturally because their score adds up across states.
"""
from app.data import Catalog

TOPIC_WEIGHT = 2
EPS = 1e-9


def _needs(analysis: dict) -> dict[tuple[str, str | None], float]:
    need = {}
    for s in analysis["states"]:
        for g in s["topic_gaps"]:
            need[(s["state"], g["topic_id"])] = float(g["gap"])
        if s["total_gap"] > 0:
            need[(s["state"], None)] = float(s["total_gap"])
    return need


def _matches(course: dict, need: dict) -> list[tuple[str, str | None]]:
    """Needs this course would reduce. Topic matches imply a total-hours match too."""
    keys = []
    for (state, topic), hours in need.items():
        if hours <= EPS or state not in course["states_approved"]:
            continue
        if topic is None or topic in course["topics"]:
            keys.append((state, topic))
    return keys


def _score(course: dict, need: dict) -> float:
    score = 0.0
    for key in _matches(course, need):
        weight = 1 if key[1] is None else TOPIC_WEIGHT
        score += weight * min(need[key], course["hours"])
    return score


def build_plan(analysis: dict, profession: str, catalog: Catalog,
               credits: list[dict] = ()) -> dict:
    """credits: the user's credits. Courses already counting this cycle aren't recommended again;
    ones taken in an earlier cycle can be (CE is usually retaken every cycle)."""
    need = _needs(analysis)
    counted = {cid for s in analysis["states"] for cid in s["counted_credit_ids"]}
    taken = {c["title"].strip().lower() for c in credits if c["id"] in counted}
    pool = [c for c in catalog.courses
            if c["profession"] == profession and c["title"].strip().lower() not in taken]
    items = []

    while any(h > EPS for h in need.values()):
        scored = [(c, _score(c, need)) for c in pool]
        scored = [(c, s) for c, s in scored if s > EPS]
        if not scored:
            break
        course, _ = max(
            scored,
            key=lambda cs: (cs[1] / max(cs[0]["price"], 1),
                            len(cs[0]["states_approved"]),
                            [-ord(ch) for ch in cs[0]["id"]]),
        )
        closes = []
        for state, topic in _matches(course, need):
            used = min(need[(state, topic)], course["hours"])
            need[(state, topic)] -= used
            closes.append({"state": state, "topic_id": topic,
                           "label": catalog.topic_label(topic) if topic else "Total hours",
                           "hours": used})
        states = sorted({c["state"] for c in closes})
        items.append({"course": course, "closes": closes, "states": states,
                      "multi_state": len(states) >= 2})
        pool.remove(course)

    remaining = [{"state": s, "topic_id": t, "hours": h}
                 for (s, t), h in need.items() if h > EPS]
    return {
        "items": items,
        "total_hours": sum(i["course"]["hours"] for i in items),
        "total_price": sum(i["course"]["price"] for i in items),
        "remaining_gaps": remaining,
    }

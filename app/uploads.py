"""Turns an uploaded CSV/JSON file into credit records, with row-level errors."""
import csv
import io
import json
import math
from datetime import date

from app.data import Catalog

COLUMNS = ["title", "provider", "completed_on", "hours", "topics", "states_valid"]
REQUIRED = ["title", "completed_on", "hours", "topics"]
STATES = {"FL", "TX", "CA"}


def _split(value) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value or "").split(";") if v.strip()]


def _to_credit(row: dict, n: int, catalog: Catalog) -> tuple[dict | None, str | None]:
    title = str(row.get("title") or "").strip()
    if not title:
        return None, "title is required"
    try:
        hours = float(row.get("hours"))
    except (TypeError, ValueError):
        hours = -1
    if not math.isfinite(hours) or hours <= 0:
        return None, "hours must be a positive number"
    try:
        completed = date.fromisoformat(str(row.get("completed_on") or "").strip())
    except ValueError:
        return None, "completed_on must be a date like 2026-03-15"
    topics = _split(row.get("topics")) or ["general"]
    unknown = [t for t in topics if t not in catalog.topics]
    if unknown:
        return None, f"unknown topic '{unknown[0]}'"
    raw_states = row.get("states_valid") or "any"
    if isinstance(raw_states, str) and raw_states.strip().lower() in ("", "any"):
        states_valid = "any"
    else:
        states_valid = [s.upper() for s in _split(raw_states)]
        bad = [s for s in states_valid if s not in STATES]
        if bad:
            return None, f"unknown state '{bad[0]}'"
    return {
        "id": f"upl-{n}",
        "title": title,
        "provider": str(row.get("provider") or "Uploaded").strip(),
        "completed_on": completed.isoformat(),
        "hours": hours,
        "topics": topics,
        "states_valid": states_valid,
    }, None


def _collect(rows, catalog: Catalog, first_row_number: int):
    credits, errors = [], []
    for i, row in enumerate(rows):
        credit, err = _to_credit(row, len(credits) + 1, catalog)
        if err:
            errors.append(f"Row {i + first_row_number}: {err}")
        else:
            credits.append(credit)
    return credits, errors


def parse_credits_csv(text: str, catalog: Catalog) -> tuple[list[dict], list[str]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    fields = [f.strip() for f in (reader.fieldnames or [])]
    missing = [c for c in REQUIRED if c not in fields]
    if missing:
        return [], [f"Missing column(s): {', '.join(missing)}. Expected: {', '.join(COLUMNS)}"]
    rows = [{(k or "").strip(): v for k, v in r.items()} for r in reader]
    return _collect(rows, catalog, first_row_number=2)  # row 1 is the header


def parse_credits_json(text: str, catalog: Catalog) -> tuple[list[dict], list[str]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return [], ["File is not valid JSON"]
    if isinstance(data, dict):
        data = data.get("credits", [])
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        return [], ["JSON must be a list of credit objects"]
    return _collect(data, catalog, first_row_number=1)


SAMPLE_CSV = (
    "title,provider,completed_on,hours,topics,states_valid\n"
    "Florida Laws & Rules Refresher,Colibri Healthcare,2026-09-15,2,fl_laws_rules,FL\n"
    "Recognizing Impairment in the Workplace,Colibri Healthcare,2026-10-03,2,recognizing_impairment,FL\n"
    "Stroke Care Update,Hospital in-service,2026-11-12,3,general,any\n"
)

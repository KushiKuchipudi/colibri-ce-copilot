"""FastAPI app: serves the single-page front end and the JSON API."""
import os
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import copilot
from app.data import PROFESSIONS, get_catalog
from app.engine import analyze, default_expiry
from app.recommend import build_plan
from app.uploads import SAMPLE_CSV, parse_credits_csv, parse_credits_json

STATIC = Path(__file__).resolve().parent.parent / "static"
MAX_STATES = 3
# Live Claude answers allowed per day (protects the API key's credit on a public link).
DAILY_LIMIT = int(os.environ.get("COPILOT_DAILY_LIMIT", "100"))
LIMIT_NOTICE = "(Today's live AI limit has been reached, so this is a built-in answer.)\n\n"
_usage: dict[str, int] = {}

app = FastAPI(title="CE Compliance Copilot")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class License(BaseModel):
    state: str
    expires_on: date


class Credit(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=200)
    provider: str = ""
    completed_on: date
    hours: float = Field(gt=0, le=500, allow_inf_nan=False)
    topics: list[str] = Field(min_length=1)
    states_valid: Literal["any"] | list[str] = "any"


class Profile(BaseModel):
    profession: str
    licenses: list[License]
    credits: list[Credit] = Field(default_factory=list)
    today: date | None = None


class CopilotRequest(Profile):
    question: str = Field(min_length=1, max_length=500)


def _validate(p: Profile) -> None:
    cat = get_catalog()
    if p.profession not in PROFESSIONS:
        raise HTTPException(422, f"Unknown profession '{p.profession}'.")
    states = [lic.state for lic in p.licenses]
    if not 1 <= len(states) <= MAX_STATES:
        raise HTTPException(422, f"Choose between 1 and {MAX_STATES} states.")
    if len(set(states)) != len(states):
        raise HTTPException(422, "Each state can only be added once.")
    offered = cat.states_for(p.profession)
    for s in states:
        if s not in offered:
            raise HTTPException(422, f"{s} isn't available yet. Choose from {', '.join(offered)}.")


def _run(p: Profile):
    _validate(p)
    cat = get_catalog()
    today = p.today or date.today()
    licenses = [{"state": lic.state, "expires_on": lic.expires_on.isoformat()} for lic in p.licenses]
    credits = [c.model_dump(mode="json") for c in p.credits]
    analysis = analyze(p.profession, licenses, credits, cat, today)
    plan = build_plan(analysis, p.profession, cat, credits)
    return analysis, plan, licenses, credits, today


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/meta")
def meta():
    cat = get_catalog()
    today = date.today()
    return {
        "professions": PROFESSIONS,
        "states_by_profession": {p: cat.states_for(p) for p in PROFESSIONS},
        "state_names": {state: rule["state_name"] for (_, state), rule in cat.rules.items()},
        "topics": cat.topics,
        "presets": cat.presets,
        "default_expiry": {p: {s: default_expiry(cat.rules[(p, s)], today).isoformat()
                               for s in cat.states_for(p)} for p in PROFESSIONS},
        "rules": [r for r in cat.rules.values()],
        "copilot_live": copilot.has_credentials(),
        "suggested_questions": copilot.SUGGESTED,
    }


@app.post("/api/analyze")
def analyze_endpoint(p: Profile):
    analysis, plan, _, _, _ = _run(p)
    return {"analysis": analysis, "plan": plan}


@app.post("/api/parse-credits")
async def parse_credits(file: UploadFile = File(...)):
    raw = await file.read()
    if len(raw) > 1_000_000:
        return {"credits": [], "errors": ["File is too large (max 1 MB)."]}
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return {"credits": [], "errors": ["File must be a UTF-8 CSV or JSON file."]}
    cat = get_catalog()
    name = (file.filename or "").lower()
    if name.endswith(".json") or text.lstrip().startswith(("[", "{")):
        credits, errors = parse_credits_json(text, cat)
    else:
        credits, errors = parse_credits_csv(text, cat)
    return {"credits": credits, "errors": errors}


def _take_quota() -> bool:
    day = date.today().isoformat()
    used = _usage.get(day, 0)
    if used >= DAILY_LIMIT:
        return False
    _usage.clear()
    _usage[day] = used + 1
    return True


@app.post("/api/copilot")
def copilot_endpoint(req: CopilotRequest):
    analysis, plan, licenses, credits, today = _run(req)
    profile = {"profession": req.profession, "licenses": licenses, "credits": credits}
    if not copilot.has_credentials():
        mode, stream = "demo", copilot.stream_answer(req.question, analysis, plan, profile, get_catalog(), today)
    elif _take_quota():
        mode, stream = "live", copilot.stream_answer(req.question, analysis, plan, profile, get_catalog(), today)
    else:
        mode, stream = "demo", iter([LIMIT_NOTICE + copilot.fallback_answer(req.question, analysis, plan)])
    return StreamingResponse(stream, media_type="text/plain; charset=utf-8",
                             headers={"X-Copilot-Mode": mode})


@app.get("/api/sample.csv")
def sample_csv():
    return PlainTextResponse(SAMPLE_CSV, media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="sample-credits.csv"'})

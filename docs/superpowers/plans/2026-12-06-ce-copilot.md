# CE Compliance Copilot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A locally runnable web prototype where a nurse or real estate agent picks 1–3 states, loads credits, and sees per-state compliance gaps, a Colibri course plan, and a copilot that answers questions about their status.

**Architecture:** FastAPI serves a no-build vanilla HTML/CSS/JS page plus a JSON API. All compliance logic lives in pure Python modules (`engine`, `recommend`), driven by JSON data files. The copilot reads only the engine's output: Claude when credentials exist, deterministic templates otherwise.

**Tech Stack:** Python 3.14, FastAPI, uvicorn, anthropic SDK, pytest, httpx; vanilla ES modules + CSS.

**Spec:** `docs/plans/ce-copilot-design.md`

## Global Constraints

- No Node, no build step, no database. State lives in the browser (`localStorage`).
- Run with: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/uvicorn app.main:app --reload`
- Every page shows the footer: "Rules are illustrative sample data — verify with your state board."
- The copilot never computes compliance. It only reads `analyze()` / `build_plan()` output.
- Copilot model: `claude-opus-5-5`, overridable with `COPILOT_MODEL`. Effort `low`, streaming, server-side refusal fallback (`betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`). Before writing copilot code, read the claude-api skill's `python/claude-api/README.md` and `streaming.md`.
- The demo must fully work with no API key and no internet. Any API error falls back to the simulated answer.
- Engine functions take an explicit `today: date`. Tests pin `today = date(2026, 12, 6)`.
- Allowed statuses: `complete`, `on_track`, `at_risk`, `overdue`. The at-risk threshold is 90 days.

## Review Focus

1. **Credit completed before the cycle window or after today:** it is ignored, and listed as not counted with a reason. → Task 2 test `test_credit_outside_window_ignored`.
2. **Uploaded CSV with bad rows** (a missing or negative hours value, a bad date, an unknown topic): valid rows still import, and each bad row returns an error naming its row number. → Task 4 test `test_parse_csv_row_errors`.
3. **State-specific credit (FL Laws & Rules) when the user is also licensed in TX:** it counts for FL only. → Task 2 test `test_state_specific_credit`.
4. **Copilot without credentials or with an API failure:** it returns the fallback answer, not an error. → Task 4 test `test_copilot_endpoint_falls_back`.
5. **Profile with 0 or more than 3 states, or a state not offered for the profession:** the API returns 422 with a readable message. → Task 4 test `test_analyze_rejects_bad_states`.

---

### Task 1: Project scaffold, data files, data loader

**Files:**
- Create: `requirements.txt`, `.gitignore` (`.venv/`, `__pycache__/`, `.pytest_cache/`), `app/__init__.py`, `app/data.py`
- Create: `data/topics.json`, `data/rules.json`, `data/courses.json`, `data/presets.json`
- Test: `tests/test_data.py`

**Interfaces:**
- Produces: `load_catalog(data_dir: Path = DATA_DIR) -> Catalog`. `Catalog` is a dataclass with these fields:
  - `topics: dict[str, str]` (topic_id → label)
  - `rules: dict[tuple[str, str], dict]`, keyed by `(profession, state)`
  - `courses: list[dict]`
  - `presets: list[dict]`
- Produces: `Catalog.states_for(profession: str) -> list[str]`
- Professions are `"nursing"` and `"real_estate"`.

**Rules values to write into `rules.json`** (the `source_note` is "Illustrative sample modeled on state board requirements"):

| profession | state | cycle_months | total_hours | mandatory topics (topic_id: hours) |
|---|---|---|---|---|
| nursing | FL | 24 | 24 | medical_errors 2, fl_laws_rules 2, human_trafficking 2, recognizing_impairment 2 |
| nursing | TX | 24 | 20 | nursing_jurisprudence 2, human_trafficking 2 |
| nursing | CA | 24 | 30 | implicit_bias 1 |
| real_estate | TX | 24 | 18 | legal_update 8, contracts 3 |
| real_estate | FL | 24 | 14 | core_law 3, ethics 3 |
| real_estate | CA | 48 | 45 | ethics 3, agency 3, trust_fund 3, fair_housing 3, risk_management 3, implicit_bias 2, management_supervision 3 |

- Topics also include `general` (General Elective).
- Each `courses.json` entry has `id, title, profession, hours, topics[], states_approved[], price, format, brand_line`. There are about 30 courses, and every mandatory topic above has at least one course.
- Include at least three multi-state courses:
  - human trafficking, approved for FL and TX nursing
  - implicit bias, approved for CA and for any nursing state
  - ethics, approved for FL and CA real estate
- `fl_laws_rules` and `core_law` courses are approved for FL only. `nursing_jurisprudence` courses are approved for TX only.
- `presets.json` has 3 presets, each with `id, name, title, profession, licenses: [{state, expires_on}], credits[]`:
  - `maya`: RN in FL/TX/CA. FL expires 2027-01-31 and has gaps (at risk). TX expires 2027-07-31 and is complete. CA expires 2027-07-06 and has gaps (on track).
  - `jordan`: Realtor in TX/FL. TX expires 2027-02-28 and has gaps (at risk). FL expires 2027-09-30 and has gaps (on track).
  - `priya`: RN in CA. Expires 2027-10-31 and is complete.
- Credit shape: `{id, title, provider, completed_on, hours, topics[], states_valid}`. `states_valid` is either `"any"` or a list of state codes.

- [ ] **Step 1: Write the failing tests** in `tests/test_data.py`:
  - `test_catalog_loads`: `len(cat.rules) == 6`, and `cat.states_for("nursing") == ["CA", "FL", "TX"]` (sorted).
  - `test_all_referenced_topics_exist`: every topic id used in rules, courses and preset credits is in `cat.topics`.
  - `test_every_mandatory_topic_has_a_course`: for each rule and each mandatory topic, some course of that profession has the topic and is approved in that state.
- [ ] **Step 2: Create a venv, install, and run the tests.** Run `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pytest tests/test_data.py -v`. Expected: FAIL (`app.data` missing).
- [ ] **Step 3: Write `requirements.txt`** (`fastapi`, `uvicorn[standard]`, `anthropic`, `pytest`, `httpx`, `python-multipart`), the data files and `app/data.py`.
- [ ] **Step 4: Run** `.venv/bin/pytest tests/test_data.py -v`. Expected: 3 passed.

### Task 2: Gap engine

**Files:**
- Create: `app/engine.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Consumes: `Catalog` from Task 1.
- Produces: `analyze(profession: str, licenses: list[dict], credits: list[dict], catalog: Catalog, today: date) -> dict`. It returns this shape:
  ```
  {"states": [StateResult, ...],
   "summary": {"needs_action": int, "total": int, "next_deadline": {"state", "date", "days_left"} | None}}
  ```
- `StateResult` is a dict:
  ```
  {state, status, expires_on (ISO), days_left, cycle_start (ISO),
   hours_have, hours_required, total_gap,
   topic_gaps: [{topic_id, label, required, have, gap}],
   topics_met: [{topic_id, label, required, have}],
   counted_credit_ids: [str],
   ignored_credits: [{id, reason}]}
  ```
- Produces: `default_expiry(rule: dict, today: date) -> date`, which returns the last day of the month `cycle_months // 2` months after `today`.

**Rules to implement** (spec §6.4):
- Window: `cycle_start = expires_on − cycle_months` (same day of month, clamped to the month length).
- A credit counts if `cycle_start <= completed_on <= today` and `states_valid == "any"` or the state is in `states_valid`.
- Ignore reasons are exactly `"outside current cycle"` and `"not valid in <STATE>"`.
- Topic `have` is the sum of the hours of counted credits tagged with that topic. A multi-topic credit gives its full hours to each topic.
- `hours_have` is the sum of the hours of counted credits, each counted once. `total_gap = max(0, total_hours − hours_have)`.
- `topic_gaps` must be checked separately from `total_gap`. A state can meet its hours and still miss a topic.
- Status rules:
  - no topic gaps and `total_gap == 0` → `complete`
  - otherwise, `days_left < 0` → `overdue`
  - otherwise, `days_left <= 90` → `at_risk`
  - otherwise → `on_track`
- States are sorted by `expires_on`.

- [ ] **Step 1: Write the failing tests** (`today = date(2026, 12, 6)`):
  - `test_maya_preset_statuses`: analyzing preset `maya` gives FL `at_risk` with `days_left == 56`, TX `complete` and CA `on_track`.
  - `test_topic_gap_even_when_hours_met`: an FL nursing license with 24 general hours in the window has `total_gap == 0`, 4 entries in `topic_gaps` and status not `complete`.
  - `test_credit_outside_window_ignored`: a credit dated before `cycle_start` lands in `ignored_credits` with reason `"outside current cycle"` and is not counted in `hours_have`.
  - `test_state_specific_credit`: a credit with `states_valid ["FL"]` and topic `fl_laws_rules`, for a licensee in FL and TX, closes the FL topic and appears in TX `ignored_credits` with `"not valid in TX"`.
  - `test_overdue_and_boundary`: `expires_on = today − 1 day` with gaps gives `overdue`. `expires_on = today + 90 days` with gaps gives `at_risk`. `+91` gives `on_track`.
  - `test_summary_next_deadline`: for `maya`, `summary.next_deadline.state == "FL"` and `needs_action == 2`.
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_engine.py -v`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `analyze` and `default_expiry` in `app/engine.py`. If needed, adjust the preset credits from Task 1 so the expected statuses hold.
- [ ] **Step 4: Run** `.venv/bin/pytest -v`. Expected: all pass.

### Task 3: Course recommendations

**Files:**
- Create: `app/recommend.py`
- Test: `tests/test_recommend.py`

**Interfaces:**
- Consumes: the `analyze()` output and `Catalog`.
- Produces: `build_plan(analysis: dict, profession: str, catalog: Catalog) -> dict`, returning:
  ```
  {"items": [{"course": dict,
              "closes": [{"state", "topic_id" | None, "hours"}],
              "states": [str],
              "multi_state": bool}],
   "total_hours": float,
   "total_price": float,
   "remaining_gaps": [...]}
  ```
  `remaining_gaps` is empty when everything is closed.

**Algorithm** (spec §6.5, greedy):
```
need = {(state, topic_id): gap for every topic gap} ∪ {(state, None): total_gap}
loop:
  candidates = profession courses not yet picked
  score(c) = Σ over (state, t) in need where state ∈ c.states_approved and
             (t is None or t ∈ c.topics) of min(need, c.hours)
             — topic needs are weighted ×2 so topic gaps get filled first
  pick the max score/price (tie → more states, then lower id); stop when score == 0
  subtract c.hours from each matched (state, t) need, and from (state, None) for every
  approved state that still has a total need (a course counts once toward each state's total)
```
- `multi_state` is true when `len(states) >= 2`. `states` lists the states where the course closed something.

- [ ] **Step 1: Write the failing tests:**
  - `test_plan_closes_all_gaps_for_maya`: `remaining_gaps == []`.
  - `test_multi_state_course_preferred`: for `maya`, some item has a `human_trafficking` topic, `states` includes FL, and `multi_state` is true if TX had that gap. Also build a profile where FL and TX both lack human trafficking, and assert that exactly one human-trafficking course is picked, with `states == ["FL", "TX"]`.
  - `test_complete_profile_has_empty_plan`: for `priya`, `items == []` and `total_price == 0`.
  - `test_no_course_outside_profession`: every item's course has the requested profession.
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_recommend.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `build_plan`.
- [ ] **Step 4: Run** `.venv/bin/pytest -v`. Expected: all pass.

### Task 4: API, CSV upload parsing, copilot (fallback + Claude)

**Files:**
- Create: `app/uploads.py`, `app/copilot.py`, `app/main.py`
- Test: `tests/test_uploads.py`, `tests/test_copilot.py`, `tests/test_api.py`

**Interfaces:**
- Consumes: `load_catalog`, `analyze`, `default_expiry`, `build_plan`.
- Produces: `parse_credits_csv(text: str, catalog: Catalog) -> tuple[list[dict], list[str]]`.
  - The columns are `title, provider, completed_on, hours, topics, states_valid`. `topics` is separated by `;`. `states_valid` is `any` or codes separated by `;`.
  - Error strings look like `"Row 3: hours must be a positive number"`.
  - Each imported credit gets an `id` of the form `upl-<n>`.
- Produces: `has_credentials() -> bool`. It is true if `ANTHROPIC_API_KEY` is set or `~/.config/anthropic` exists.
- Produces: `fallback_answer(question: str, analysis: dict, plan: dict) -> str`. It matches these intents by keywords, in this order:
  - `deadline` ("due", "first", "deadline", "when")
  - `missing` ("missing", "need", "gap", plus a state name or code)
  - `multi_state` ("most states", "count", "both", "twice")
  - `hours_left` ("how many", "hours left", "remaining")
  - `consequence` ("miss", "late", "expire")
  - Otherwise, a help message listing the suggested questions.
- Produces: `stream_answer(question, analysis, plan, profile, catalog) -> Iterator[str]`.
  - It yields text chunks from Claude: `client.messages.stream(...)` with the Global Constraints model settings, `max_tokens=2000`, and the system prompt from spec §7 containing the rules, analysis and plan JSON plus today's date.
  - On any exception, or when `has_credentials()` is false, it yields `fallback_answer(...)` instead.
- Routes in `app/main.py`:
  - `GET /` serves `static/index.html`; `/static` is mounted.
  - `GET /api/meta` returns `{professions, states_by_profession, topics, presets, default_expiry: {profession: {state: ISO}}, copilot_live: bool}`.
  - `POST /api/analyze` takes body `{profession, licenses, credits, today?}` and returns `{analysis, plan}`. It returns 422 when there are 0 or more than 3 licenses, a duplicate state, or a state not in `states_for(profession)`.
  - `POST /api/parse-credits` takes form field `file` (CSV or JSON) and returns `{credits, errors}`.
  - `POST /api/copilot` takes body `{question, profession, licenses, credits, today?}`. It recomputes the analysis and plan on the server and returns a `StreamingResponse` with `text/plain`. The header `X-Copilot-Mode` is `live` or `demo`.
  - `GET /api/sample.csv` returns a 3-row sample.

- [ ] **Step 1: Write the failing tests:**
  - `test_parse_csv_valid`: 2 good rows produce 2 credits with float hours and list topics.
  - `test_parse_csv_row_errors`: rows with hours `-1`, date `2026-13-01` and topic `astrology` each produce one error naming row numbers 2, 3 and 4, and the valid row is still returned.
  - `test_fallback_deadline`: for `maya`, "What's due first?" contains `"Florida"` (or `"FL"`) and `"56 days"`.
  - `test_fallback_missing_state`: "What am I missing in Florida?" mentions each FL `topic_gaps` label.
  - `test_fallback_unknown_question`: "tell me a joke" returns text containing `"Try asking"`.
  - `test_analyze_endpoint_maya`: POSTing the maya preset with `today = "2026-12-06"` returns 200, and `analysis.states[0].state == "FL"`.
  - `test_analyze_rejects_bad_states`: 4 licenses → 422; state `"NY"` → 422; zero licenses → 422.
  - `test_copilot_endpoint_falls_back`: with `monkeypatch.delenv("ANTHROPIC_API_KEY")` and `has_credentials` patched to `False`, the response is 200, `X-Copilot-Mode == "demo"` and the body is non-empty. Then patch `has_credentials → True` and make the client raise. The response is still 200 with the fallback text.
- [ ] **Step 2: Run** `.venv/bin/pytest -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** `uploads.py`, `copilot.py` and `main.py`. Create a placeholder `static/index.html` so `/` works.
- [ ] **Step 4: Run** `.venv/bin/pytest -v`. Expected: all pass.

### Task 5: Front end

**Files:**
- Create: `static/index.html`, `static/styles.css`, `static/app.js`

**Interfaces:**
- Consumes: the Task 4 routes exactly as defined.

**Screens** (spec §5):
1. **Setup.** Profession segmented toggle, then state chips (max 3; extra clicks show "Up to 3 states"), with an expiry date per chosen state pre-filled from `default_expiry`. Below that are three cards: "Try a sample profile" (preset buttons), "Upload credits" (file input to `/api/parse-credits`, showing errors inline, plus a sample CSV link) and "Add manually" (title, hours, date, topic multi-select, states-valid).
2. **Dashboard.** It has these parts, top to bottom:
   - Header with name, profession and states, plus an [Edit] button.
   - Overall banner (from `summary`).
   - One card per state: status pill, deadline and days left, hours progress bar, missing topics, met topics collapsed.
   - "Your plan to get compliant" list. Each item shows title, hours, the states it closes and a ★ "Counts in N states" badge. "Enroll" opens a mock toast.
   - Credits table with a delete button per row; ignored credits are greyed with their reason.
   - "How we calculate" tooltip text from spec §6.4.
3. **Copilot drawer.** A floating button opens the drawer. It shows suggested-question chips and a "Demo mode: simulated answers" badge when `copilot_live` is false. It streams the `fetch` body via `ReadableStream` into the message bubble.

**Behavior:**
- Every change to states, expiry or credits re-POSTs `/api/analyze` and re-renders.
- The profile is saved in `localStorage` under the key `ce-copilot-profile`. "Reset demo" clears it.

**Visual:**
- Spec §5.3: CSS variables `--accent: #2f6fed`, `--ok: #1f9d55`, `--warn: #d97706`, `--bad: #dc2626`.
- System font stack, 12px radius cards, max-width 1120px.
- Responsive grid: 3 columns down to 1 column below 760px.

- [ ] **Step 1: Write the three files.**
- [ ] **Step 2: Run the server** with `.venv/bin/uvicorn app.main:app --port 8000` and open `http://localhost:8000` in the built-in browser.
- [ ] **Step 3: Click through each preset.**
  - Maya shows FL amber "At risk · 56 days" (relative to the real date), TX green and CA blue/neutral "On track".
  - The plan shows at least one "Counts in 2 states" badge.
  - No console errors.
- [ ] **Step 4: Check the other inputs.**
  - Uploading `/api/sample.csv` adds 3 credits.
  - A manual credit updates the cards.
  - Asking the copilot "What's due first?" streams an answer with the demo badge visible.
  - Narrowing the viewport to 375px keeps the layout readable.

### Task 6: README and final verification

**Files:**
- Create: `README.md`. It covers what this is, the run command, a 2-minute demo script (Maya → plan badge → copilot), how to enable live Claude (`ant auth login` or set `ANTHROPIC_API_KEY`), and the data disclaimer.

- [ ] **Step 1: Write README.md.**
- [ ] **Step 2: Run** `.venv/bin/pytest -v`. Expected: all pass. Restart the server and re-run the Task 5 Step 3 click-through.

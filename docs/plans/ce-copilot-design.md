# State-by-State Licensing & CE Compliance Copilot: Design Spec

*Date: 2026-12-06 · Status: draft for approval*

## 1. Intent

This is a prototype web app built for Colibri Group to show:

1. the candidate's ability to turn a real Colibri business problem into a polished product;
2. fluent use of Claude and Superpowers to design and build it quickly.

Colibri sells continuing education (CE) to regulated professionals. For those professionals, staying licensed in several states is confusing. Every state has its own renewal cycle, total hours and mandatory topics. The Copilot answers one question for a single professional: **"Am I compliant everywhere I'm licensed, and what exactly do I take next?"** It then points straight to the Colibri courses that close each gap.

**Who uses it:** one licensee, either a nurse or a real estate agent, who holds licenses in 1–3 states and checks their own status.
**Who sees the demo:** Colibri reviewers. It must feel like a real product in the first 30 seconds.

## 2. Goals, non-goals, anti-goals

**Goals**
- Pick a profession and 1–3 states, then load credits from a demo preset, a file upload or manual entry. A dashboard then shows the status immediately.
- An accurate, explainable gap analysis per state: hours completed vs. required, missing mandatory topics, and days to deadline.
- Course recommendations from a mock Colibri catalog that close every gap. Courses that satisfy several states at once are highlighted.
- An AI copilot that answers questions about *this user's* status. It uses Claude when credentials are present and a deterministic fallback otherwise.
- High visual craft: clean, calm and trustworthy, with fast interactions.

**Non-goals (MVP)**
- Accounts, login or a database. State lives in the browser.
- Reading PDF or image certificates. See "Later."
- Real checkout. The "Enroll" button is a mock.
- Exhaustive or legally accurate state rules.
- Employer or team views.

**Anti-goals** (the prototype has failed if any of these are true)
- The copilot states compliance facts that contradict the dashboard.
- The app looks like a generic data dashboard instead of a consumer product.
- The demo breaks without an API key or internet connection.
- Rules data is presented as authoritative. Every screen footer says the rules are illustrative and must be verified with the state board.

## 3. Constraints

- **Local machine:** Python 3.14 is available, but Node.js and Homebrew are not. About 11 GiB of disk is free.
- **Scope:** 2 professions × 3 states, all with clean mock data.
- **Demo:** it must run locally with one command, and fully work offline in fallback mode.

## 4. Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| **A** | Python (FastAPI) backend with a hand-built HTML/CSS/JS front end and no build step | Needs no installs beyond pip. The logic is in Python, which the candidate can explain. The API key stays server-side. The front end is hand-written. | **Chosen by the user** |
| B | Next.js (React + TypeScript) | Industry-standard and easy to host on Vercel, but requires installing Node and writing TypeScript. | Rejected |
| C | Streamlit | Fastest to build, but it looks like a data app, which works against the polish goal. | Rejected |

Also decided with the user:
- **Persona:** a single professional ("my licenses, my gaps, my deadlines").
- **Build order:** the core rules, gap analysis and recommendations come first, with a simulated copilot fallback. Real Claude and hosting are wired in once the core flow works.

## 5. User experience

### 5.1 Flow
1. **Welcome / setup:** a profession toggle (Nursing | Real Estate), state chips (pick 1–3), and a credit source: **Try a sample profile** (presets), **Upload credits** (CSV/JSON) or **Add manually**.
2. **Dashboard:** the result appears immediately. The user can edit states or credits and everything recalculates live.
3. **Copilot panel:** a chat drawer with suggested questions.

### 5.2 Dashboard sketch
```
┌───────────────────────────────────────────────────────────────┐
│ CE Compliance Copilot          Maya Chen, RN · FL TX CA  [Edit]│
├───────────────────────────────────────────────────────────────┤
│ Overall: ⚠ 2 of 3 licenses need action · next deadline 47 days │
├──────────────┬──────────────┬─────────────────────────────────┤
│ FLORIDA  RN  │ TEXAS  RN    │ CALIFORNIA  RN                  │
│ ⚠ At risk    │ ✓ On track   │ ✕ Gaps · due in 212 days        │
│ due Apr 30   │ due Jul 31   │                                 │
│ ███████░░ 18/24 hrs        │ ████░░░░ 12/30 hrs              │
│ Missing:     │ All topics ✓ │ Missing: Implicit Bias (1h)     │
│ · Med Errors │              │                                 │
│ · FL Laws    │              │                                 │
├──────────────┴──────────────┴─────────────────────────────────┤
│ Your plan to get compliant           6 courses · 21 hrs · $89 │
│ ▸ Preventing Medical Errors (2h)    FL       [Enroll]          │
│ ▸ Implicit Bias in Healthcare (1h)  CA       [Enroll]          │
│ ▸ Human Trafficking Awareness (2h)  FL + TX  ★ counts twice    │
├───────────────────────────────────────────────────────────────┤
│ Credits on file (9)   [+ Add] [Upload]                         │
├───────────────────────────────────────────────────────────────┤
│ 💬 Ask Copilot: "What's due first?" "Which course counts in   │
│    the most states?" "What happens if I miss Florida?"         │
└───────────────────────────────────────────────────────────────┘
Footer: Rules are illustrative sample data — verify with your state board.
```

### 5.3 Visual direction
- A light, airy layout with one accent color and status colors: green for complete or on track, amber for at risk, red for gaps past the threshold or overdue.
- System font stack, generous whitespace, rounded cards, subtle progress bars, no chart libraries.
- Responsive down to tablet width. Mobile is a nice-to-have.

## 6. Domain model and rules

### 6.1 Data files (`data/`)
- **`rules.json`:** one entry per `(profession, state)` pair, containing:
  - `cycle_months`
  - `renewal_rule`, a simple deterministic rule (for example "last day of birth month, every 2 years") that is turned into a concrete `next_deadline`
  - `total_hours`
  - `mandatory_topics`: a list of `{topic_id, label, hours, note?}`
  - `max_online_hours?` (optional, shown informationally only)
  - `source_note`
- **`topics.json`:** a canonical topic vocabulary (for example `medical_errors`, `human_trafficking`, `implicit_bias`, `fair_housing`, `ethics`, `legal_update`, `agency`) so that credits, rules and courses all use the same tags.
- **`courses.json`:** a mock Colibri catalog of about 25–35 courses. Each has `id`, `title`, `profession`, `hours`, `topics[]`, `states_approved[]`, `price`, `format` and `brand_line`. All names and prices are invented.
- **`presets.json`:** 3–4 sample professionals, each with a profession, states, license dates and a list of completed credits.

### 6.2 State coverage (illustrative values, loosely modeled on real boards)

| Profession | States | Flavor |
|---|---|---|
| Nursing (RN) | FL, TX, CA | FL: 24 h every 2 years, with state-specific topics (medical errors, FL laws and rules, human trafficking, recognizing impairment). TX: 20 h, including jurisprudence/ethics and human trafficking. CA: 30 h, including implicit bias. |
| Real Estate (salesperson) | TX, FL, CA | TX: 18 h, including legal update and contracts. FL: 14 h, including core law and ethics. CA: 45 h over 4 years with several required topics. |

The exact numbers are the builder's call within this "flavor." They must be internally consistent and visibly labeled as sample data.

### 6.3 Credit record
`{id, title, provider, completed_on, hours, topics[], states_valid: "any" | [state codes]}`. `states_valid` handles state-specific courses. For example, an FL Laws & Rules credit counts only for FL.

### 6.4 Gap engine rules (`app/engine.py`, pure functions)
For each selected state:
0. **Deadline:** each license in the profile has an `expires_on` date, which comes from the preset or is entered by the user. In setup, it is pre-filled from the state's `renewal_rule` so the user can accept the default.
1. **Cycle window:** compute `cycle_start = expires_on − cycle_months`. Only credits completed inside the window count.
2. **Eligibility:** a credit counts for a state if `states_valid` is "any" or includes that state. *Simplification:* a course approved in one state is assumed acceptable in others unless it is marked state-specific. This assumption is stated in the UI's "How we calculate" tooltip.
3. **Mandatory topics:** for each required topic, sum the hours from eligible credits tagged with that topic. If the total is below the required hours, it's a gap of `required − have` hours. A credit tagged with several topics applies its full hours to each of those topics. This is a builder's call that keeps the logic readable, and it is noted in the tooltip.
4. **Total hours:** hours applied to mandatory topics also count toward the total, so they are not counted twice. `total_gap = max(0, total_required − eligible_hours)`.
5. **Status:**
   - `complete`: no gaps.
   - `on_track`: gaps exist and the deadline is more than 90 days away.
   - `at_risk`: gaps exist and the deadline is 90 days away or less.
   - `overdue`: the deadline has passed and gaps remain.
6. **Output:** each state gets `{state, status, deadline, days_left, hours_have, hours_required, topic_gaps[], total_gap, counted_credit_ids[]}`. An overall summary sits on top.

The engine is deterministic and has unit tests. The copilot never computes compliance itself; it only reads this output.

### 6.5 Recommendations
- **Input:** all topic gaps and total-hour gaps across the selected states.
- **Greedy algorithm:**
  1. Cover topic gaps first, choosing the course that closes the most remaining topic-gap hours across states, per dollar.
  2. Then fill the remaining total hours with general courses approved for the most still-short states.
- Courses that close gaps in 2 or more states get a **"counts in N states"** badge. This is a key "wow" moment and also reflects Colibri's value: buy once, satisfy several states.
- **Output:** an ordered plan with the reason each course is included (for example "closes FL Medical Errors (2h)") and the total hours and price.

## 7. AI Copilot

- **Endpoint:** `POST /api/copilot` with `{question, profile, analysis}`. The server recomputes the analysis from the profile instead of trusting what the client sends.
- **With credentials** (`ANTHROPIC_API_KEY` set, or `ant auth login` done):
  - Uses the official `anthropic` Python SDK with model `claude-opus-5-5` (configurable with the `COPILOT_MODEL` env var).
  - Streams the response, with effort `low` for snappy chat.
  - Turns on server-side refusal fallbacks.
  - The system prompt contains: the role (a CE compliance assistant for Colibri), the rules JSON for the user's states, the engine's analysis JSON, the recommended plan, today's date and the instruction to stay grounded in this data.
  - The prompt also says to cite numbers exactly as given, recommend only catalog courses, and add a short "verify with your board" note where it's relevant.
  - The response is streamed to the UI.
- **Without credentials:** deterministic fallback mode.
  - Keyword/intent matching covers: what's due first, what am I missing in X, which course counts in the most states, how many hours left, what if I miss a deadline.
  - Answers are templated from the same analysis.
  - A subtle "Demo mode: simulated answers" badge appears.
  - Unknown questions get a friendly reply plus suggested questions.
- **Errors:** any API error falls back to the simulated answer, so the demo never shows a stack trace.

## 8. Credits input

- **Presets:** one-click profiles, for example:
  - Maya, RN in FL/TX/CA (mixed status)
  - Jordan, Realtor in TX/FL (at risk soon)
  - Priya, RN in CA (complete)
- **Upload:** a CSV (`title, provider, completed_on, hours, topics, states_valid`) or JSON file. Rows are validated, with row-level error messages. A downloadable sample CSV template is provided.
- **Manual add:** a small form with a topic multi-select.
- **Persistence:** the current profile is saved in `localStorage`. A "Reset demo" button clears it.

## 9. Architecture

```
colibri-prototype/
  app/
    main.py        FastAPI app: serves static/ and the JSON API
    engine.py      gap analysis + deadline math (pure)
    recommend.py   course plan (pure)
    copilot.py     Claude call + fallback answers
    data.py        loads/validates data/*.json at startup
  data/            rules.json, topics.json, courses.json, presets.json
  static/          index.html, styles.css, app.js (vanilla, ES modules)
  tests/           pytest for engine, recommend, fallback copilot
  requirements.txt fastapi, uvicorn, anthropic, pytest, httpx
  README.md        run instructions + demo script
```

**API**
- `GET /api/meta`: professions, states, topics and presets.
- `POST /api/analyze`: takes `{profession, licenses: [{state, expires_on}], credits[], today?}` and returns `{analysis, plan}`. The optional `today` is used so tests and demos give the same results every time.
- `POST /api/copilot`: returns a streamed text response.
- `GET /api/sample.csv`

**Run:** `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/uvicorn app.main:app --reload`

## 10. Testing

- Unit tests (pytest) cover:
  - the cycle window
  - state-specific credits
  - topic gaps vs. total gaps (no double counting)
  - each status threshold
  - recommendations closing all gaps
  - the multi-state badge
- A fallback copilot test checks that the answer for each intent matches the analysis numbers.
- A manual click-through of every preset in the browser before calling it done.

## 11. Later (after the core works)

1. Real Claude copilot verified end to end with the user's credentials.
2. Hosting, for example on Render's free tier, with the key as a server env var and fallback mode as the default if it's missing.
3. Certificate extraction: upload a PDF certificate and have Claude pull out the title, hours, date and topics into a credit row the user can confirm.
4. Deadline reminders (.ics download).

## 12. Builder's calls (decided by Claude, open to change)

- Choice of 3 states (FL, TX, CA) per profession.
- Exact hour numbers and topics in the sample rules.
- The 90-day "at risk" threshold.
- Greedy recommendation by gap hours per dollar.
- CSV/JSON upload instead of PDF parsing in the MVP.
- `localStorage` persistence.
- Copilot model `claude-opus-5-5` at low effort.
- Visual style and the placement of the chat drawer.

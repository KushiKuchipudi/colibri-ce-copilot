# CE Compliance Copilot

A prototype web app for **Colibri Group**. A nurse or real estate agent who is licensed in up to three states can see, in one screen:

- **My licenses:** each state's status (complete, on track, at risk or overdue), its renewal deadline and the hours completed.
- **My gaps:** missing mandatory topics (for example Florida Laws & Rules or Implicit Bias) and any shortfall in total hours.
- **My plan:** the Colibri courses that close every gap. Courses that count in several states at once get a ★ badge.
- **Copilot:** an AI assistant that answers questions about the user's own status. It runs on Claude when credentials are available, and falls back to built-in answers so the demo always works offline.

> Rules and courses are **illustrative sample data** loosely modeled on real state boards. Verify actual requirements with your state board.

## Run it

You need Python 3.10 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

Then open http://localhost:8000.

Run the tests:

```bash
.venv/bin/pytest -q
```

### Turn on the live AI copilot (optional)

Without credentials, the copilot runs in **demo mode** and answers from built-in templates. To use Claude, put your API key in a file named `.env.local` in the project folder (it is git-ignored, so the key never gets committed):

```
ANTHROPIC_API_KEY=sk-ant-...
```

Then start the server with that file:

```bash
.venv/bin/uvicorn app.main:app --port 8000 --env-file .env.local
```

The copilot badge shows **Live · Claude**. If Claude can't be reached, the answer says it's a built-in answer and the badge switches back to Demo.

The model defaults to `claude-opus-5-5`. Set `COPILOT_MODEL` to change it. If the API is unreachable, the app falls back to demo answers automatically.

### Host it online (Render)

`render.yaml` deploys the app as a free Render web service. In Render, choose **New → Blueprint**, connect this repository, and enter `ANTHROPIC_API_KEY` when asked. The key is stored only in Render, never in the repo.

On a public link, live Claude answers are capped at `COPILOT_DAILY_LIMIT` per day (default 100); after that the copilot uses built-in answers. Questions are limited to 500 characters. A free Render service sleeps when idle, so the first visit can take about a minute.

## 2-minute demo script

1. **Open the app** and click **Maya Chen, RN**. She's a travel nurse licensed in Florida, Texas and California.
2. **Read the banner.** It shows that 3 of 3 licenses need action and Florida is due in 56 days. The Florida card is amber because of the at-risk deadline. It lists the missing topics and a 4-hour shortfall.
3. **Scroll to "Your plan."** *Human Trafficking: Recognize & Respond* has the **★ Counts in 2 states** badge: one $15 course closes a gap in both Florida and Texas.
4. **Click "Mark done"** on that course. Texas turns **Complete** and Florida moves closer, live.
5. **Click "Ask Copilot"** and choose "What's due first?" or "Which course counts in the most states?"
6. **Upload credits.** Download **Sample CSV**, then click **Upload credits** and choose that file. The Florida card updates.
7. **Compare the other samples.** Click **Reset demo**, then try **Jordan** (a Texas/Florida realtor who has enough Florida hours but is still missing Ethics) and **Priya** (fully compliant).

## How it's built

| Part | File | What it does |
|---|---|---|
| Compliance logic | `app/engine.py` | Applies the cycle window, state-specific credits, topic vs. total-hour gaps and the status rules (at risk = 90 days or less with gaps). |
| Course plan | `app/recommend.py` | Greedy plan: closes topic gaps first, then hours, choosing the most gap closed per dollar. Prefers courses that count in several states and skips courses already taken. |
| Copilot | `app/copilot.py` | Claude (streaming, grounded only in the computed analysis), with a scripted fallback. |
| API | `app/main.py` | FastAPI: `/api/meta`, `/api/analyze`, `/api/parse-credits`, `/api/copilot` and `/api/sample.csv`. |
| Front end | `static/` | Vanilla HTML/CSS/JS with no build step. The profile is saved in the browser. |
| Data | `data/` | Rules for 2 professions × 3 states, about 30 mock courses and 3 sample profiles. |

The copilot never calculates compliance itself. It only explains what the engine computed, so it can't contradict the dashboard.

Design and process documents live in `docs/`:

- Design spec: `docs/plans/ce-copilot-design.md`
- Implementation plan: `docs/superpowers/plans/2026-12-06-ce-copilot.md`

The app was built with Claude Code using the Superpowers workflow:

1. Brainstorming
2. Written spec
3. Implementation plan
4. Test-driven execution
5. Code review

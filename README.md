# CE Compliance Copilot

**A prototype I built for Colibri Group, using Claude Code and the Superpowers workflow.**

### ▶ Live app: **[ce-copilot.onrender.com](https://ce-copilot.onrender.com)**

It helps a nurse or real estate agent licensed in up to three states see, on one screen, where they stand in every state: their deadlines, their missing requirements and the Colibri courses that close the gaps. An AI Copilot powered by Claude explains it all in plain English.

> The free hosting plan sleeps when idle, so the first visit can take about a minute to load.

---

## Try it in 2 minutes

1. Open the [live app](https://ce-copilot.onrender.com) and click **Maya Chen, RN**, a travel nurse licensed in Florida, Texas and California.
2. Look at the license cards. Florida is **at risk**: its deadline is close and required topics are missing.
3. Scroll to **Your plan**. One $15 course has the **★ Counts in 2 states** badge: it closes a gap in Florida *and* Texas.
4. Click **Mark done** on that course and watch the cards update.
5. Click **Ask Copilot** and ask anything in your own words, such as *"I only have one weekend free. What should I do first?"*
6. Click **Reset demo** and try **Jordan** (enough hours, still missing Ethics) and **Priya** (fully compliant).

---

## The problem I found

As an MBA business analyst, I look for places where a customer's problem and a business opportunity are the same thing. I found one in Colibri's world.

Nurses and real estate agents licensed in several states face different renewal rules in every state: different total hours, different required topics and different deadlines. Many track this by hand, and one missed requirement can put a license at risk. Colibri sells the continuing-education (CE) courses that satisfy these rules. So the gap a professional is worried about is exactly the course Colibri can offer them.

## The solution, and why it's realistic

I designed a tool that shows each professional, on one screen, where they stand in every state and which Colibri courses close their gaps. Courses that count in several states are flagged as the best value. I judged this realistic because:

- **It uses data Colibri already has:** state requirements and its own course catalog.
- **It asks little of the customer:** enter your licenses and completed courses, and get answers.
- **It serves both sides:** professionals stay compliant with less effort, and Colibri recommends the right course at the moment of need.
- **It keeps AI accurate where accuracy matters:** a rules engine calculates every status, and the AI only explains those results.

## How I built it with AI

I wanted to show that a business analyst can take an idea from problem to working product with AI, not just a slide deck. I used **Claude Code** as my developer and **Superpowers** as the process. Superpowers is a set of workflow skills that makes Claude work like a disciplined engineering team: clarify the requirements, write a spec, plan, test and review, instead of jumping straight to code.

My role was the one I'd play on any project: business analyst and product owner. I defined the problem, set the requirements and scope, made the product decisions, directed the build and tested the result.

| Stage | What happened | Evidence |
|---|---|---|
| 1. Brainstorming | Claude asked me focused questions before building anything. I set the audience, the scope and the build order, and chose the technical approach from three options. | [Design spec](docs/plans/ce-copilot-design.md) |
| 2. Design spec | My decisions were written up as goals, non-goals, compliance rules and recommendation logic. I approved it before any code was written. | [Design spec](docs/plans/ce-copilot-design.md) |
| 3. Build plan | The spec was split into 6 tasks, each naming the tests that prove it works. | [Build plan](docs/superpowers/plans/2026-12-06-ce-copilot.md) |
| 4. Test-driven build | For each feature, a test was written first and seen to fail, then the code was written until it passed. Each task has its own commit. | [Commit history](https://github.com/KushiKuchipudi/colibri-ce-copilot/commits/main) |
| 5. Independent review | A fresh AI reviewer that had not seen the build checked the whole project. It found 4 real bugs; each was fixed with a test written first. | Commit `7eed9d5` |
| 6. Testing in the browser | I tried every feature myself: all sample profiles, uploads, manual entry, the Copilot, phone-width layout, saved data. | |
| 7. Going live | I connected the Copilot to the real Claude API, fixed what live testing surfaced, added usage limits and deployed the app on Render. | Commit `db592ba` |

When an early version was only a layout, I pushed back and had it build the real working logic. That was the turning point from a mock-up to a working prototype.

### Decisions I made

| Decision | What I chose | Why |
|---|---|---|
| Who it serves | One professional tracking their own licenses | Keeps the screen focused on "my licenses, my gaps, my deadlines" |
| Scope | Nursing and Real Estate × Florida, Texas, California | Two core Colibri markets with very different rules; enough states to show overlap |
| Build order | Rules, gap analysis and course plan first; AI second | The core value had to work before the AI layer |
| AI safety | Claude explains results but never calculates them | The Copilot can't contradict the dashboard or invent a deadline |
| Reliability | A built-in fallback when Claude is unavailable | The demo never breaks |
| Technology | Python (FastAPI) + plain HTML, CSS and JavaScript | Simple to run, no build step |

### What testing and review caught

| Found by | Problem | Fix |
|---|---|---|
| Code review | Malformed credit data crashed the server | It is now rejected with a clear error |
| Code review | An uploaded "nan" hours value was accepted | Uploads reject non-numbers |
| Code review | A course from a previous renewal cycle was never recommended again | Only courses counting this cycle are skipped |
| Code review | The Copilot counted required-topic hours twice | Rewrote the calculation |
| Live testing | The badge said "Live" even when a built-in answer was shown | The answer and badge now say so |
| Live testing | Answers showed raw formatting symbols | Answers are formatted cleanly |
| Going public | Anyone with the link could use up the API credit | Live answers are capped per day; questions are capped at 500 characters |

---

## What the app does

| Feature | What you see |
|---|---|
| Setup | Pick a sample person, or choose a profession, up to 3 states and expiry dates |
| License cards | Each state's status (Complete, On track, At risk, Overdue), deadline, hours progress and missing required topics |
| Course plan | Colibri courses that close every gap, with hours and price; ★ badge for courses that count in several states |
| Mark done | Marks a course finished so you can watch gaps close live |
| Upload credits | Import completed courses from CSV or JSON; bad rows are named, good rows are kept |
| Add credit | Enter a completed course by hand, or remove one |
| AI Copilot | Ask questions about your own status; answered by Claude using your data |

> Rules and courses are **illustrative sample data**, loosely modeled on real state boards. Verify actual requirements with your state board.

## How it works

| Part | File | What it does |
|---|---|---|
| Rules engine | `app/engine.py` | Counts only credits inside the current renewal window and approved for the state; checks required topics and total hours separately; marks a license at risk at 90 days or less with gaps |
| Course plan | `app/recommend.py` | Closes required topics first, then hours, choosing the most gap closed per dollar; prefers multi-state courses; skips courses already counted this cycle |
| Copilot | `app/copilot.py` | Sends the engine's results to Claude, which explains them; falls back to built-in answers |
| API | `app/main.py` | FastAPI endpoints, input validation and usage limits |
| Front end | `static/` | Plain HTML, CSS and JavaScript; your profile is saved in your browser |
| Data | `data/` | Rules for 2 professions × 3 states, 31 mock courses and 3 sample people |
| Tests | `tests/` | 58 automated tests covering the data, engine, plan, uploads, Copilot and API |

---

## Run it on your own computer

You need Python 3.10 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

Then open http://localhost:8000. Run the tests with `.venv/bin/pytest -q`.

**To use live Claude:** put your Anthropic API key in a file named `.env.local` (git-ignored, so it is never committed):

```
ANTHROPIC_API_KEY=sk-ant-...
```

and start the server with `--env-file .env.local` added to the command above. Without a key, the Copilot answers from built-in templates. The model defaults to `claude-opus-5-5`; set `COPILOT_MODEL` to change it.

**To host it:** `render.yaml` deploys the app as a free Render web service. In Render, choose **New → Blueprint**, connect this repository and enter `ANTHROPIC_API_KEY` when asked. Live answers are capped at `COPILOT_DAILY_LIMIT` per day (default 100).

## What I'd do next

1. **Colibri insights view:** analytics across many professionals, such as the most-missed topics, licenses at risk this quarter and which multi-state courses would sell best.
2. **Insurance Agent as a third profession:** a data change, not a rebuild.
3. **Reading PDF certificates with Claude** to fill in completed courses automatically.
4. **Calendar reminders** before each deadline.

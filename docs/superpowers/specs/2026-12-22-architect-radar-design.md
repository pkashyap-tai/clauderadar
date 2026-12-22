# Architect Radar: design

Status: draft, waiting for approval. Items marked **[call]** are the author's proposals, not decisions the owner has stated.

## 1. Intent
The owner is an AI Architect. Every morning the radar researches new tools, practices, models and industry problems, and says what deserves attention and what to do about it. Two earlier daily briefs (about 50 items a day in total) were switched off. We assume volume was the reason; the owner has not confirmed it.

**Goals:** a five-minute read; a verdict on every item; a browsable archive of every past day.
**Non-goals:** a news feed; a multi-user product; a hosted backend.
**Anti-goals:** filler; unsupported claims; silent failure.

## 2. Decided by the owner
- Claude plus small scripts (option 2).
- Runs daily at 5 AM Asia/Kolkata (first requested as 4 AM, changed by the owner on 2026-12-22).
- Each day's research is pushed directly to `main`.
- A hosted HTML page shows all previous days.
- Coverage: tools, practices, industry needs and problems, LLM releases, strongest LLMs, ML models; across requirements, design, execution, languages/frameworks, deployment and scaling. Agent scalability is always considered.
- Models are not only frontier ones: small language models and models built in India are covered every day (added 2026-12-22).

## 3. Non-functional requirements
| Area | Requirement |
|---|---|
| Brevity | At most 12 items a day, of which at most 3 rest on papers alone, plus an urgent line only when needed |
| Trust | Every item has an https source opened during that run; no source opened, no item |
| Uniqueness | An item returns only with a stated material change |
| Timeliness | Scheduled 05:00 IST; normally ready within about 30 minutes **[call]** |
| Idempotency | A second run on the same day does not duplicate or overwrite a completed day |
| Failure visibility | Unreachable sources are listed on the day's page; the site shows a warning when the latest day is over 26 hours old |
| Integrity | Nothing is pushed unless validation passes; a run may change only `data/` and `docs/` site output |
| Security | Collected content is data, never instructions; all text escaped; no secrets in the repo |
| Privacy | The repo and site are public: no employer, client or personal details in any file |
| Retention | Days are never deleted by the job |
| Maintainability | Python standard library only; pure functions with unit tests; sources are configuration |
| Portability | Daily JSON is the source of truth, so a custom pipeline could replace the runner later |

## 4. What the owner sees
**Daily page:** urgent line (rare), then up to 12 items:

    Trial | Deployment, Scaling | Tool X 2.0
    What changed:       one line
    Why it matters:     architecture impact or trade-off
    With 1,000 agents:  evidence, or "unproven at scale" (agent-relevant items only)
    Next step:          one concrete action
    Source: link        [Useful] [Noise] [Go deeper]

Verdicts: Adopt, Trial, Assess, Hold.

**Slots:** 1 Models. 2 Agentic systems and scaling. 3 Context and caching. 4 Cloud and Kubernetes (AWS, Azure, Google Cloud). 5 Tools and languages. 6 Architecture and practices. 7 Deployment and operations. 8 Boundaries and security. 9 Industry signal. (The owner asked for 3, 4 and boundaries on 2026-12-22.) An empty slot goes to the next strongest item from any topic, or stays empty. A day with no strong items says "nothing major".

**Archive page:** all days, newest first, filterable by verdict, slot and build stage.
**Model board:** strongest LLMs and ML models by use (coding, reasoning, cost, self-hosted), plus small models and models built in India, each with evidence and a last-changed date.
**Sunday edition:** adds what moved between verdicts, and a deeper look at one build stage, rotating through all six.

## 5. Approaches considered
1. **Prompt only.** Fastest, but limits, repeats and links depend on the model remembering the rules.
2. **Claude plus scripts (chosen).** Claude researches and judges; code enforces the rules. Some code to maintain.
3. **Custom pipeline on the Claude API.** Most control; needs hosting, keys and separate running costs.

## 6. High-level design

    05:00 IST schedule wakes a dedicated Claude Code session that holds the repo
      collect   script   fetch configured feeds, record failures
      dedupe    script   drop anything already in history
      judge     Claude   open sources, research gaps, score, write the draft
      validate  script   enforce the rules in section 3
      render    script   JSON to static HTML
      publish   script   commit and push to main
    GitHub Pages serves main:/docs

| Component | Single responsibility |
|---|---|
| `config/sources.json` | Sources, their type and slot |
| `config/profile.json` | Generic interests and stack; public, so no confidential details; optional |
| `radar/collect.py` | One adapter per source type (RSS/Atom, JSON API, GitHub releases) |
| `radar/history.py` | Canonical URL and story-key matching against past days |
| `radar/validate.py` | Pass or fail, with reasons |
| `radar/render.py` | Day, archive, model board pages |
| `radar/publish.py` | Path check, commit, push with retry |
| `RUNBOOK.md` | The instructions the scheduled task follows |
| `data/days/YYYY-MM-DD.json` | Source of truth for a day |
| `data/models.json` | Current model board |
| `docs/` | Generated site, plus these design documents |

**Item fields:** id, story_key, title, slot, stages[], verdict, what_changed, why_it_matters, scale_note (optional), next_step, sources[] (url, opened_at), supersedes (required when a story returns), material_change.

**Scoring [call]:** architecture impact, evidence quality, novelty, and fit with the profile, each 0 to 3. Impact and evidence must each be at least 2 to be listed.

Without a profile, fit scores 1 for every item, so ranking rests on the other three.

**Proof that a source was opened [call]:** `collect.py` and a small `radar/fetch.py` record URL, time, status and content hash in a run log. Validation requires each item's source to be in that log. Pages that only Claude's web tools can open are allowed but marked "not script-verified" on the page.

**Go deeper [call]:** the next run adds one short follow-up on that item, linked from the original. It is outside the 12 and exempt from the no-repeat rule, at most one a day.

**Sunday [call]:** verdict movements and the stage deep-dive are extra to the 12 items, on their own page, about ten minutes to read.

**Feedback [call]:** buttons open a prefilled GitHub issue. The job reads only issues written by the repo owner and uses them as scoring hints; everyone else's are ignored.

## 7. Failure handling
| Failure | Behaviour |
|---|---|
| A source is down or blocked | Continue; list it on the day's page |
| Validation fails | Claude corrects the draft, at most twice; then publish only the items that pass |
| No sources reachable | Publish a "run failed" day with reasons |
| Push rejected | Fetch, reapply the day's files, retry up to 4 times; never force-push |
| The run never starts | The site's 26-hour warning shows it |

## 8. Hosting and retention
- The repo is public, so GitHub Pages works on the free plan. Site and data are readable by anyone.
- The owner turns Pages on once: Settings, Pages, Deploy from a branch, `main`, `/docs`. This session cannot do it.
- Git keeps every day until someone deletes it or the repo. GitHub is storage, not a separate backup.
- Pages allows a 1 GB site. At an assumed 50 KB a day the radar adds about 18 MB a year.

## 9. Constraints and risks
- The environment allows a limited set of sites. The owner allowed Hugging Face, arXiv and Hacker News on 2026-12-22, and all three then responded. Other sites stay blocked until allowed; each source is tested before it is enabled.
- Claude Duet's public pages do not document pushing to a repo, so the runner is a Claude Code scheduled task.
- The repo is empty. `main` must be created, and confirmed as the default branch, before the first run.
- An unattended job writes to `main`. The path check and validation limit the damage; git history allows a revert.
- Tested 2026-12-22: a fresh scheduled session starts without the repo, so a dedicated session is used. It pushed to `main` successfully after one permission grant.

## 10. Testing and acceptance
- Unit tests for each script, including repeats, 8 items, missing source, unsafe HTML and out-of-scope paths.
- One supervised full run before the schedule is switched on.
- Accepted when three consecutive scheduled days publish without manual help.

## 11. Delivery order
0. Prove the risky parts first: a scheduled fresh session gets this repo and pushes to `main`, and the sources are reachable. If direct push fails, stop and ask the owner; do not work around it.
1. Schema, history and validation. 2. Rendering and archive. 3. Sources and runbook. 4. Supervised run, Pages, schedule. 5. Model board, Sunday edition, feedback.

**Left to the builder:** visual styling, file-level code structure, the initial source list within the slots.

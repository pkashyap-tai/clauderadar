# Architect Radar Implementation Plan

> **For agentic workers:** execute inline with superpowers:executing-plans. The owner asked for build, first run and schedule in one go.

**Goal:** A daily, validated research radar published to `main` with an interactive hosted page.
**Architecture:** Python scripts collect, check and render; Claude researches and judges between them. JSON is the source of truth; one static page reads it.
**Tech Stack:** Python 3.11+ standard library, plain HTML/CSS/JS, git, GitHub Pages.
**Spec:** `docs/superpowers/specs/2026-12-22-architect-radar-design.md`

## Global Constraints
- At most 12 items a day (raised from 7 on 2026-12-22); every source https and opened in that run.
- Runs change only `data/`, `docs/index.html` and `docs/archive/`. Never force-push.
- A completed day is never overwritten. No personal, client or employer details.

## Review Focus
- A feed returns malformed XML: recorded as a failed source, run continues.
- Collected text contains HTML or `</script>`: shown as text, never executed.
- The same story returns under a URL with tracking parameters: treated as a repeat.
- The run happens twice in a day: second one stops without changes.
- `main` moved during the run: rebase own commit and retry.

## Tasks
- [x] **0. Prove the runner.** Create `main`, make it default, run a scheduled fresh session that pushes a probe file. If it cannot, stop and ask.
- [x] **1. Rules.** `radar/model.py` (enums, `canonical_url(url) -> str`), `radar/history.py` (`load_days(root) -> list[dict]`, `find_repeat(item, days) -> str | None`), `radar/validate.py` (`check_item(item, log, days) -> list[str]`, `check_day(day, log, days) -> list[str]`). Tests: 8 items, repeats, unopened source, low scores, missing scale note.
- [x] **2. Collection.** `radar/fetch.py` (`fetch(url, log) -> bytes | None`), `radar/collect.py` (`parse(kind, body, source) -> list[dict]`, `collect(...)`), `config/sources.json`. Tests: RSS, Atom, malformed XML, DOCTYPE refused.
- [x] **3. Page.** `radar/render.py` (`render(root) -> None`), `radar/template.html`. Tabs: Today, Topics, Build stages, Models, Problems, Weekly, Archive; search across all. Recent 60 days inline, older months in `docs/archive/YYYY-MM.json`. Tests: script-breaking text is escaped, months split.
- [x] **4. Publishing.** `radar/publish.py` (`check_paths(paths) -> list[str]`, `publish(root, message)`), `radar/__main__.py` commands, `RUNBOOK.md`. Tests: out-of-scope path refused, diverged `main` recovered against a local bare repo.
- [x] **5. First run.** Follow `RUNBOOK.md` for today; check the page in a browser, desktop and phone, light and dark.
- [x] **6. Schedule.** 05:00 Asia/Kolkata, into the dedicated runner session daily; owner turns on Pages.

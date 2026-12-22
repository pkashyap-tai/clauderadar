# Architect Radar

A short daily radar for an AI Architect: at most 12 items on models, agentic systems, context and caching, cloud and Kubernetes, tools, architecture, operations, boundaries and industry, each with a verdict and a next step.

- **Read it:** `docs/index.html`, hosted at https://pkashyap-tai.github.io/clauderadar/ once GitHub Pages is on (Settings, Pages, Deploy from a branch, `main`, `/docs`).
- **How a run works:** `RUNBOOK.md`
- **Tune it:** `config/sources.json` and `config/profile.json`. This repo is public, so keep client and employer details out.
- **Data:** one JSON file a day in `data/days`, kept forever.
- **Test:** `python3 -m unittest discover -s tests -t .` (Python 3.11+, no dependencies)

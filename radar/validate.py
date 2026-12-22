"""The rules that must never depend on the model remembering them."""
import re

from .history import find_repeat, source_ids
from .model import MAX_ITEMS, MAX_PAPERS, SLOTS, STAGES, VERDICTS, canonical_url, is_https

LIMITS = {"id": 40, "story_key": 80, "title": 110, "what_changed": 400,
          "why_it_matters": 500, "next_step": 300}


def _text(obj, name, limit):
    value = obj.get(name)
    if not isinstance(value, str) or not value.strip():
        return [f"{name}: required"]
    return [f"{name}: longer than {limit} characters"] if len(value) > limit else []


def check_sources(sources, log):
    if not isinstance(sources, list) or not sources:
        return ["sources: at least one is required"]
    opened = {canonical_url(u) for u, entry in log.items() if entry.get("ok")}
    errors = []
    for source in sources:
        if not isinstance(source, dict) or not is_https(source.get("url")):
            errors.append("sources: every source needs an https url")
            continue
        errors += _text(source, "label", 80)
        via = source.get("opened_via")
        if via not in ("script", "web"):
            errors.append("sources: opened_via must be script or web")
        elif via == "script" and canonical_url(source["url"]) not in opened:
            errors.append(f"sources: {source['url']} was not opened in this run")
    return errors


def check_item(item, log, days):
    if not isinstance(item, dict):
        return ["item: must be an object"]
    errors = [e for name, limit in LIMITS.items() for e in _text(item, name, limit)]
    if item.get("slot") not in list(SLOTS):
        errors.append(f"slot: must be one of {', '.join(SLOTS)}")
    if item.get("verdict") not in list(VERDICTS):
        errors.append(f"verdict: must be one of {', '.join(VERDICTS)}")
    stages = item.get("stages")
    if not isinstance(stages, list) or not stages or any(s not in list(STAGES) for s in stages):
        errors.append(f"stages: one or more of {', '.join(STAGES)}")
    scores = item.get("scores")
    if not isinstance(scores, dict) or any(
            type(scores.get(k)) is not int or not 0 <= scores[k] <= 3
            for k in ("impact", "evidence", "novelty", "fit")):
        errors.append("scores: impact, evidence, novelty and fit must be whole numbers 0 to 3")
    else:
        errors += [f"scores: {k} must be at least 2 to be listed"
                   for k in ("impact", "evidence") if scores[k] < 2]
    if item.get("slot") == "agents" or "scale_note" in item:
        errors += _text(item, "scale_note", 400)
    if "problem" in item:
        problem = item["problem"]
        if not isinstance(problem, dict) or problem.get("status") not in ("emerging", "open"):
            errors.append("problem: needs a statement and a status of emerging or open")
        else:
            errors += [f"problem {e}" for e in _text(problem, "statement", 300)]
            if problem["status"] == "emerging":
                errors += [f"problem {e}" for e in _text(problem, "solution", 300)]
    source_errors = check_sources(item.get("sources"), log)
    errors += source_errors
    if not source_errors:
        repeat = find_repeat(item, days)
        if repeat and (item.get("supersedes") != repeat or _text(item, "material_change", 300)):
            errors.append(f"repeat of {repeat}: set supersedes to that id and explain material_change, or drop it")
    return errors


def is_paper(item):
    """True when an item rests on research papers alone."""
    sources = item.get("sources") if isinstance(item, dict) else None
    urls = [s.get("url") for s in sources if isinstance(s, dict)] if isinstance(sources, list) else []
    return bool(urls) and all(is_https(u) and canonical_url(u).startswith("https://arxiv.org/") for u in urls)


def check_day(day, log, days):
    if not isinstance(day, dict):
        return ["day: must be an object"]
    errors = []
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(day.get("date"))):
        errors.append("date: must be YYYY-MM-DD")
    errors += _text(day, "headline", 240)
    lists = {k: day.get(k) for k in ("urgent", "items", "followups")}
    bad = [k for k, v in lists.items() if not isinstance(v, list)]
    if bad:
        return errors + [f"{k}: must be a list" for k in bad]
    if len(lists["items"]) > MAX_ITEMS:
        errors.append(f"items: at most {MAX_ITEMS}, found {len(lists['items'])}")
    papers = sum(is_paper(i) for i in lists["items"])
    if papers > MAX_PAPERS:
        errors.append(f"items: at most {MAX_PAPERS} may rest on papers alone, found {papers}")
    if len(lists["urgent"]) > 2:
        errors.append("urgent: at most 2")
    if len(lists["followups"]) > 1:
        errors.append("followups: at most 1 a day")
    ids, keys, urls = set(), set(), set()
    for number, item in enumerate(lists["items"], 1):
        found = check_item(item, log, days)
        errors += [f"item {number}: {e}" for e in found]
        if found:
            continue
        sources = source_ids(item)
        if item["id"] in ids or item["story_key"] in keys or urls & sources:
            errors.append(f"item {number}: the same id, story or source appears twice")
        ids.add(item["id"])
        keys.add(item["story_key"])
        urls |= sources
    for name, fields in (("urgent", {"text": 300}), ("followups", {"item_id": 40, "title": 110, "body": 2500})):
        for entry in lists[name]:
            if not isinstance(entry, dict):
                errors.append(f"{name}: entries must be objects")
                continue
            errors += [f"{name}: {e}" for f, n in fields.items() for e in _text(entry, f, n)]
            errors += [f"{name}: {e}" for e in check_sources(entry.get("sources"), log)]
    return errors


def keep_valid(day, log, days):
    """Drop items that fail on their own. Returns the day and what was dropped."""
    kept, dropped = [], []
    for item in day["items"]:
        errors = check_item(item, log, days)
        if errors:
            title = item.get("title", "untitled") if isinstance(item, dict) else "untitled"
            dropped.append(f"{title}: {'; '.join(errors)}")
        else:
            kept.append(item)
    return {**day, "items": kept}, dropped


def check_models(board, log):
    """The board is standing data, so sources must be https but not re-opened daily."""
    errors = []
    for group in board.get("groups", []):
        errors += _text(group, "name", 60)
        for entry in group.get("entries", []):
            for field, limit in (("model", 80), ("maker", 60), ("why", 300), ("changed", 10)):
                errors += [f"{entry.get('model')}: {e}" for e in _text(entry, field, limit)]
            if not is_https(entry.get("evidence_url")):
                errors.append(f"{entry.get('model')}: evidence_url must be https")
    return errors if board.get("groups") else ["groups: required"]


def check_weekly(weekly, log):
    errors = _text(weekly, "title", 110) + _text(weekly, "takeaway", 400)
    if weekly.get("stage") not in list(STAGES):
        errors.append("stage: unknown")
    body = weekly.get("sections")
    if not isinstance(body, list) or not 1 <= len(body) <= 6:
        errors.append("sections: 1 to 6 required")
    else:
        errors += [e for s in body for e in _text(s, "heading", 90) + _text(s, "text", 1500)]
    return errors + check_sources(weekly.get("sources"), log)

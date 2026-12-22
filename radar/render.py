"""Builds the static page from stored data."""
import json
from datetime import date, timedelta
from pathlib import Path

from .history import load_days
from .model import SLOTS, STAGES, VERDICTS

RECENT_DAYS = 60


def script_safe(value):
    """JSON that cannot close or alter the script element holding it."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    for char in "<>&\u2028\u2029":
        text = text.replace(char, f"\\u{ord(char):04x}")
    return text


def _read(path, default):
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def movements(days, upto):
    """Verdict changes in the seven days ending on upto."""
    start = (date.fromisoformat(upto) - timedelta(days=6)).isoformat()
    verdicts = {i["id"]: i["verdict"] for d in days for i in d["items"]}
    return [{"id": i["id"], "title": i["title"], "from": verdicts[i["supersedes"]], "to": i["verdict"]}
            for d in days if start <= d["date"] <= upto for i in d["items"]
            if verdicts.get(i.get("supersedes")) not in (None, i["verdict"])]


def render(root):
    root = Path(root)
    days = load_days(root)
    recent, older = days[-RECENT_DAYS:], days[:-RECENT_DAYS]
    months = {}
    for day in older:
        months.setdefault(day["date"][:7], []).append(day)
    archive = root / "docs/archive"
    archive.mkdir(parents=True, exist_ok=True)
    for month, content in months.items():
        (archive / f"{month}.json").write_text(json.dumps(content, ensure_ascii=False), "utf-8")
    weekly = [_read(p, {}) for p in sorted((root / "data/weekly").glob("*.json"), reverse=True)]
    payload = {
        "repo": "pkashyap-tai/clauderadar",
        "slots": SLOTS, "stages": STAGES, "verdicts": VERDICTS,
        "days": recent[::-1], "months": sorted(months, reverse=True),
        "models": _read(root / "data/models.json", {"groups": []}),
        "weekly": [{**w, "movements": movements(days, w["date"])} for w in weekly],
    }
    template = (Path(__file__).parent / "template.html").read_text("utf-8")
    (root / "docs/index.html").write_text(template.replace("__RADAR_DATA__", script_safe(payload)), "utf-8")
    (root / "docs/.nojekyll").touch()

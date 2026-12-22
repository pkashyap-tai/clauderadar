"""Command line used by the daily run. See RUNBOOK.md."""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import publish as pub
from .collect import collect, plain
from .fetch import fetch
from .history import load_days, seen_urls
from .render import render
from .validate import check_day, check_models, check_weekly, keep_valid

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
IST = timezone(timedelta(hours=5, minutes=30))


def today():
    return datetime.now(IST).date().isoformat()


def read(path, default=None):
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", "utf-8")


def past(date):
    return [d for d in load_days(ROOT) if d["date"] < date]


def is_done(date):
    return (read(ROOT / f"data/days/{date}.json") or {}).get("status") == "complete"


def cmd_status(args):
    print(f"{args.date}: {'done' if is_done(args.date) else 'todo'}")


def cmd_collect(args):
    for old in WORK.glob("*.json"):
        old.unlink()
    log = {}
    sources = read(ROOT / "config/sources.json")["sources"]
    result = collect(sources, log, seen_urls(past(args.date)), args.date, fetch, pause=1)
    result["sources_total"] = len(sources)
    write(WORK / "candidates.json", result)
    write(WORK / "log.json", log)
    for row in result["candidates"]:
        print(f"[{row['slot']}] {row['title']} | {row.get('signal', '')} | {row['url']}")
        if row["source"].endswith("-notes"):  # these feeds use the date as the title
            print(f"    {row['summary'][:400]}")
    print(f"\n{len(result['candidates'])} candidates, {len(sources)} sources, failed: {result['failures']}")


def cmd_open(args):
    log = read(WORK / "log.json", {})
    for url in args.urls:
        body = fetch(url, log)
        print(f"===== {url}")
        if body is None:
            print(f"NOT OPENED: {log[url]['error']}")
            continue
        text = body.decode("utf-8", "replace")
        for tag in ("script", "style", "svg", "nav"):
            while f"<{tag}" in text and f"</{tag}>" in text.split(f"<{tag}", 1)[1]:
                head, rest = text.split(f"<{tag}", 1)
                text = head + rest.split(f"</{tag}>", 1)[1]
        print(plain(text, args.chars))
    write(WORK / "log.json", log)


def problems(date):
    log, days, found = read(WORK / "log.json", {}), past(date), []
    day = read(WORK / "day.json")
    found += check_day(day, log, days) if day else ["work/day.json is missing"]
    if day and day.get("date") != date:
        found.append(f"date: must be {date}")
    if (WORK / "models.json").exists():
        found += [f"models: {e}" for e in check_models(read(WORK / "models.json"), log)]
    if (WORK / "weekly.json").exists():
        found += [f"weekly: {e}" for e in check_weekly(read(WORK / "weekly.json"), log)]
    return found


def cmd_check(args):
    found = problems(args.date)
    print("\n".join(found) or "all rules pass")
    return 1 if found else 0


def save(args, day):
    write(ROOT / f"data/days/{args.date}.json", day)
    write(ROOT / f"data/runs/{args.date}.json", read(WORK / "log.json", {}))
    render(ROOT)
    if args.no_push:
        print("rendered, not pushed")
    else:
        print("published" if pub.publish(ROOT, f"radar: {args.date}") else "nothing to publish")


def cmd_finish(args):
    if is_done(args.date):
        print(f"{args.date} is already complete; leaving it unchanged")
        return 0
    dropped = []
    if args.drop_invalid:
        day, dropped = keep_valid(read(WORK / "day.json"), read(WORK / "log.json", {}), past(args.date))
        write(WORK / "day.json", day)
    found = problems(args.date)
    if found:
        print("\n".join(found))
        return 1
    found_by = read(WORK / "candidates.json", {})
    day = {**read(WORK / "day.json"), "status": "complete", "dropped": len(dropped),
           "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "sources_total": found_by.get("sources_total", 0), "failures": found_by.get("failures", [])}
    if (WORK / "models.json").exists():
        write(ROOT / "data/models.json", read(WORK / "models.json"))
    if (WORK / "weekly.json").exists():
        write(ROOT / f"data/weekly/{args.date}.json", {**read(WORK / "weekly.json"), "date": args.date})
    save(args, day)
    return 0


def cmd_failed(args):
    if is_done(args.date):
        print(f"{args.date} is already complete; leaving it unchanged")
        return 0
    found_by = read(WORK / "candidates.json", {})
    save(args, {"date": args.date, "status": "failed", "headline": f"Run failed: {args.reason}"[:240],
                "urgent": [], "items": [], "followups": [], "sources_total": found_by.get("sources_total", 0),
                "failures": found_by.get("failures", []),
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return 0


def cmd_feedback(args):
    """Only the repo owner's issues count; anyone can open one on a public repo."""
    repo = args.repo
    since = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds").replace("+00:00", "Z")
    done = subprocess.run(["gh", "api", f"repos/{repo}/issues?state=all&per_page=100&since={since}"],
                          capture_output=True, text=True)
    if done.returncode:
        print(f"feedback unavailable: {done.stderr.strip()[:200]}")
        return 0
    answered = {f["item_id"] for d in load_days(ROOT) for f in d["followups"]}
    for issue in json.loads(done.stdout):
        words = issue["title"].split()
        if issue["user"]["login"] != repo.split("/")[0] or len(words) != 3 or words[0] != "radar:":
            continue
        if words[1] in ("useful", "noise") or (words[1] == "deeper" and words[2] not in answered):
            print(words[1], words[2])
    return 0


def cmd_render(args):
    render(ROOT)


def main():
    parser = argparse.ArgumentParser(prog="radar")
    parser.add_argument("--date", default=today())
    sub = parser.add_subparsers(required=True)
    for name, run in (("status", cmd_status), ("collect", cmd_collect), ("open", cmd_open), ("check", cmd_check),
                      ("finish", cmd_finish), ("failed", cmd_failed), ("feedback", cmd_feedback),
                      ("render", cmd_render)):
        command = sub.add_parser(name)
        command.set_defaults(run=run)
        if name == "open":
            command.add_argument("urls", nargs="+")
            command.add_argument("--chars", type=int, default=6000)
        if name in ("finish", "failed"):
            command.add_argument("--no-push", action="store_true")
        if name == "finish":
            command.add_argument("--drop-invalid", action="store_true")
        if name == "failed":
            command.add_argument("reason")
        if name == "feedback":
            command.add_argument("--repo", default="pkashyap-tai/clauderadar")
    args = parser.parse_args()
    return args.run(args) or 0


if __name__ == "__main__":
    sys.exit(main())

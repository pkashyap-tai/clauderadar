"""Turns configured sources into one list of candidate stories."""
import html
import json
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

from .model import canonical_url, is_https


def plain(text, limit=600):
    """Markup removed, whitespace collapsed."""
    text = html.unescape(re.sub(r"<[^>]*>", " ", html.unescape(text or "")))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _when(text):
    for read in (lambda t: datetime.fromisoformat(t.replace("Z", "+00:00")), parsedate_to_datetime):
        try:
            value = read((text or "").strip())
            return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()
        except (ValueError, TypeError):
            continue
    return ""


def _feed(body):
    if b"<!DOCTYPE" in body[:2000].upper() or b"<!ENTITY" in body.upper():
        raise ValueError("feed declares a DOCTYPE or entity")
    for node in ET.fromstring(body).iter():
        if node.tag.split("}")[-1] not in ("item", "entry"):
            continue
        found, link = {}, ""
        for child in node:
            name = child.tag.split("}")[-1]
            if name == "link" and child.get("rel", "alternate") == "alternate":
                link = link or child.get("href") or (child.text or "").strip()
            else:
                found.setdefault(name, child.text or "")
        yield {"title": plain(found.get("title"), 200), "url": link,
               "published": _when(found.get("pubDate") or found.get("published") or found.get("updated")),
               "summary": plain(found.get("description") or found.get("summary") or found.get("content"))}


def _hf_papers(body):
    for row in json.loads(body):
        paper = row["paper"]
        yield {"title": plain(paper["title"], 200), "url": f"https://huggingface.co/papers/{paper['id']}",
               "published": _when(row.get("publishedAt") or paper.get("publishedAt")),
               "summary": plain(paper.get("summary")), "signal": f"{paper.get('upvotes', 0)} upvotes"}


def _hf_models(body):
    for row in json.loads(body):
        yield {"title": row["id"], "url": f"https://huggingface.co/{row['id']}",
               "published": _when(row.get("createdAt")), "summary": row.get("pipeline_tag") or "",
               "signal": f"{row.get('likes', 0)} likes, {row.get('downloads', 0)} downloads"}


def _hn_items(body):
    for row in json.loads(body):
        if row and row.get("type") == "story" and row.get("url") and row.get("score", 0) >= 80:
            yield {"title": plain(row.get("title"), 200), "url": row["url"],
                   "published": datetime.fromtimestamp(row["time"], timezone.utc).isoformat(),
                   "summary": "", "signal": f"{row['score']} points, {row.get('descendants', 0)} comments"}


def expand_hn(body, fetch, count=120):
    """The Hacker News API lists ids; gather the stories behind them."""
    urls = [f"https://hacker-news.firebaseio.com/v0/item/{int(i)}.json" for i in json.loads(body)[:count]]
    with ThreadPoolExecutor(12) as pool:
        rows = [b for b in pool.map(lambda u: fetch(u, {}), urls) if b]
    return b"[" + b",".join(rows) + b"]"


PARSERS = {"feed": _feed, "hf_papers": _hf_papers, "hf_models": _hf_models, "hn": _hn_items}


def parse(kind, body, source):
    rows = [r for r in PARSERS[kind](body) if r["title"] and is_https(r["url"])]
    if "prefix" in source:
        rows = [{**r, "title": f"{source['prefix']} {r['title']}"} for r in rows]
    return [{**r, "slot": source["slot"], "source": source["id"]} for r in rows]


def within(published, date, days):
    """Undated stories are kept: the reader decides."""
    if not published:
        return True
    end = datetime.fromisoformat(date).replace(tzinfo=timezone.utc) + timedelta(days=1)
    return datetime.fromisoformat(published) >= end - timedelta(days=days + 1)


def _fetch_all(sources, log, fetch, pause):
    """Hosts in parallel, but one request at a time per host, with one retry."""
    hosts = {}
    for source in sources:
        hosts.setdefault(urlsplit(source["url"]).hostname, []).append(source["url"])

    def visit(urls):
        got = {}
        for number, url in enumerate(urls):
            if number:
                time.sleep(pause)
            got[url] = fetch(url, log)
            if got[url] is None:
                time.sleep(pause * 2)
                got[url] = fetch(url, log)
        return got

    bodies = {}
    with ThreadPoolExecutor(8) as pool:
        for got in pool.map(visit, hosts.values()):
            bodies.update(got)
    return [bodies[s["url"]] for s in sources]


def collect(sources, log, seen, date, fetch, pause=0):
    bodies = _fetch_all(sources, log, fetch, pause)
    candidates, failures, taken = [], [], set(seen)
    for source, body in zip(sources, bodies):
        if body is None:
            failures.append({"id": source["id"], "error": log.get(source["url"], {}).get("error", "no reply")})
            continue
        try:
            if source["kind"] == "hn":
                body = expand_hn(body, fetch)
            rows = parse(source["kind"], body, source)
        except (ValueError, KeyError, TypeError, ET.ParseError) as error:
            failures.append({"id": source["id"], "error": f"unreadable: {error}"[:200]})
            continue
        fresh = [r for r in rows if within(r["published"], date, source.get("days", 4))]
        for row in fresh[:source.get("limit", 15)]:
            key = canonical_url(row["url"])
            if key not in taken:
                taken.add(key)
                candidates.append(row)
    return {"date": date, "candidates": candidates, "failures": failures}

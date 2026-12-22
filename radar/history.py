"""Reads past days and recognises stories already covered."""
import json
from pathlib import Path

from .model import canonical_url, is_https


def load_days(root):
    """Every stored day, oldest first."""
    return [json.loads(p.read_text("utf-8")) for p in sorted((Path(root) / "data/days").glob("*.json"))]


def source_ids(item):
    return {canonical_url(s["url"]) for s in item.get("sources", [])
            if isinstance(s, dict) and is_https(s.get("url"))}


def find_repeat(item, days):
    """Id of the most recent past item with the same story or a shared source."""
    urls = source_ids(item)
    for day in reversed(days):
        for past in day.get("items", []):
            if past["story_key"] == item.get("story_key") or urls & source_ids(past):
                return past["id"]
    return None


def seen_urls(days):
    return {u for day in days for item in day.get("items", []) for u in source_ids(item)}

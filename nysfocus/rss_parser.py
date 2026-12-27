#!/usr/bin/env python3
"""
RSS Feed Parser for New York Focus
Saves stories to JSON files organized by year and publish date, and updates
stored stories when they change in the feed.
"""

import json
from datetime import datetime
from pathlib import Path

import feedparser
import requests

FEED_URL = "https://nysfocus.com/feed"
DATA_DIR = Path(__file__).parent / "data"


def fetch_feed(feed_url=FEED_URL):
    """Download and parse the feed. Raises if it yields no stories."""
    response = requests.get(feed_url, timeout=60)
    response.raise_for_status()
    feed = feedparser.parse(response.content)
    if not feed.entries:
        raise RuntimeError(f"No entries in {feed_url}: {feed.get('bozo_exception')}")
    return feed


def entry_to_dict(entry):
    """Convert a feedparser entry to the stored JSON schema (dates in UTC)."""
    published = datetime(*entry.published_parsed[:6])
    # The photo caption (media:description) is also listed in content, as plain text.
    body = next(
        (c.value for c in entry.get("content", []) if c.type == "text/html"), ""
    )
    return {
        "title": entry.get("title", ""),
        "link": entry.get("link", ""),
        "published": entry.get("published", ""),
        "published_parsed": published.isoformat(),
        "modified": entry.get("dc_modified", ""),
        "summary": entry.get("summary", ""),
        "content": body,
        "author": entry.get("author", ""),
        "id": entry.get("id") or entry.get("link", ""),
        "tags": [tag.get("term", "") for tag in entry.get("tags", [])],
    }


def save_entries(entries, base_dir=DATA_DIR):
    """Merge entries into the daily files. Returns (added, updated) counts."""
    base_dir = Path(base_dir)

    days = {}  # filepath -> stored entries
    locations = {}  # story id -> filepath
    for path in sorted(base_dir.glob("*/*/*.json")):
        days[path] = json.loads(path.read_text(encoding="utf-8"))["entries"]
        for stored in days[path]:
            locations[stored["id"]] = path

    added = updated = 0
    changed = set()
    for entry in entries:
        path = locations.get(entry["id"])
        if path is None:
            day = entry["published_parsed"][:10]
            path = base_dir / day[:4] / day / f"{day}.json"
            days.setdefault(path, []).append(entry)
            locations[entry["id"]] = path
            added += 1
        else:
            index = next(i for i, e in enumerate(days[path]) if e["id"] == entry["id"])
            if days[path][index] == entry:
                continue
            days[path][index] = entry
            updated += 1
        changed.add(path)

    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        daily_data = {
            "date": path.stem,
            "entry_count": len(days[path]),
            "entries": days[path],
            "last_updated": datetime.now().isoformat(),
        }
        path.write_text(
            json.dumps(daily_data, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    return added, updated


def main():
    feed = fetch_feed()
    added, updated = save_entries([entry_to_dict(e) for e in feed.entries])
    print(f"{len(feed.entries)} stories in feed: {added} new, {updated} updated")


if __name__ == "__main__":
    main()

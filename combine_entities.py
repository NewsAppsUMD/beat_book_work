"""Combine extracted entities into a single summary file.

Reads the per-story entities produced by entity_extraction.py and rolls them up
to one record per distinct entity, showing:
  - how many stories mention it
  - the date of the first mention
  - the date of the latest mention

Publication dates are not stored in the entities file, so they are joined in
from topics.json by matching each story's url to its `link` / `published_parsed`.

Usage:
    python combine_entities.py
"""

import json
import argparse
from collections import defaultdict

ENTITIES_FILE = "mountain_state/entities.json"
TOPICS_FILE = "mountain_state/topics.json"
OUTPUT_FILE = "mountain_state/entity_summary.json"

CATEGORIES = [
    "people",
    "places",
    "organizations",
    "infrastructure",
    "laws_and_programs",
    "events",
]


def build_date_map(topics_file):
    """Map each story link -> publication date (YYYY-MM-DD) from topics.json."""
    with open(topics_file) as f:
        topics = json.load(f)

    date_map = {}
    for topic in topics:
        for story in topic.get("stories", []):
            link = story.get("link")
            published = story.get("published_parsed")
            if link and published:
                # published_parsed looks like "2026-11-13T16:03:05"; keep the date.
                date_map[link] = str(published)[:10]
    return date_map


def combine_entities(entities_file, date_map):
    # key: (category, entity_name) -> aggregated info
    agg = defaultdict(lambda: {"story_count": 0, "dates": []})

    with open(entities_file) as f:
        records = json.load(f)

    for record in records:
        url = record.get("url", "")
        date = date_map.get(url)

        for category in CATEGORIES:
            # Deduplicate within a single story so one story counts once.
            for name in set(record.get(category, [])):
                info = agg[(category, name)]
                info["story_count"] += 1
                if date:
                    info["dates"].append(date)

    summary = []
    for (category, name), info in agg.items():
        dates = sorted(info["dates"])
        summary.append({
            "entity": name,
            "category": category,
            "story_count": info["story_count"],
            "first_mention": dates[0] if dates else None,
            "last_mention": dates[-1] if dates else None,
        })

    # Most-mentioned first, then alphabetical.
    summary.sort(key=lambda e: (-e["story_count"], e["category"], e["entity"].lower()))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entities", default=ENTITIES_FILE)
    parser.add_argument("--topics", default=TOPICS_FILE)
    parser.add_argument("--output", default=OUTPUT_FILE)
    args = parser.parse_args()

    date_map = build_date_map(args.topics)
    summary = combine_entities(args.entities, date_map)

    with open(args.output, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Wrote {len(summary)} distinct entities to {args.output}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Distill annapolis_stories.json into recent, in-depth stories.

  python distill_annapolis.py shortlist   recent + long -> cns/annapolis_shortlist.json
  python distill_annapolis.py select      shortlist + scores -> cns/annapolis_distilled.json

Between the two steps each shortlisted story is read and scored against the
rubric below, and the results saved to cns/annapolis_scores.json as a list of
objects with id, topic, relevance, reason and the DEPTH fields, plus an
optional caution about errors in the story.

Depth fields, each 0-3:
  explains    explains how a policy, system or institution works, or why
  evidence    uses data, documents or records rather than statements alone
  sourcing    varied, independent voices, including people affected
  durability  still useful to a reporter new to the beat a year later
relevance, 0-3: how central Maryland state government or Annapolis is.

The export has no dates. `estimated_date` is the median image-upload month of
posts with neighboring IDs, which only works for posts made after the 2016
bulk import of the older archive.
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from statistics import median_low

DATA = Path("cns")
FIRST_LIVE_ID = 50000  # lower IDs belong to the 2016 bulk import
NEIGHBORS = 10  # dated posts to consult on each side
DEPTH = {"explains": 1.5, "evidence": 1.0, "sourcing": 1.0, "durability": 1.5}
NOT_A_STORY = re.compile(
    r"^\W*(?:live\b|photos?:|test\b|test/)|live updates|podcast|newscast", re.I
)

# Found on reading; the filters can't catch these.
EXCLUDE = {132286: "undated student essay with 2017 sources, not a 2026 news story"}


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def save(name, data):
    path = DATA / name
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(data)} stories to {path}")


def date_estimator(all_posts):
    """Return a function mapping a post ID to an estimated (year, month)."""
    dated = []
    for post in all_posts:
        m = re.search(r"/uploads/(\d{4})/(\d\d)/", post["image_url"])
        if m and post["id"] >= FIRST_LIVE_ID:
            dated.append((post["id"], int(m[1]) * 12 + int(m[2]) - 1))
    dated.sort()

    def estimate(post_id):
        if post_id < FIRST_LIVE_ID:
            return None
        before = [d for i, d in dated if i <= post_id][-NEIGHBORS:]
        after = [d for i, d in dated if i > post_id][:NEIGHBORS]
        months = median_low(before + after)
        return months // 12, months % 12 + 1

    return estimate


def count_words(text):
    """Count words once per distinct paragraph; some posts repeat their body."""
    return sum(len(line.split()) for line in set(text.split("\n\n")))


def prose_words(text):
    """Words in full paragraphs, ignoring chart labels and widget text."""
    return sum(n for line in set(text.split("\n\n")) if (n := len(line.split())) >= 8)


def shingles(text, n=5):
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def drop_near_duplicates(stories, threshold=0.5):
    """Of stories sharing most of their wording, keep the fullest with a title."""
    kept, dropped = [], []
    for story in sorted(
        stories, key=lambda s: (not s["title"], -prose_words(s["content"]), -s["id"])
    ):
        mine = shingles(story["content"])
        twin = next(
            (k for k, theirs in kept if len(mine & theirs) > threshold * len(mine)), None
        )
        if twin:
            dropped.append((story["id"], twin["id"], story["title"]))
        else:
            kept.append((story, mine))
    return sorted((k for k, _ in kept), key=lambda s: s["id"]), dropped


def shortlist(args):
    estimate = date_estimator(load("cns_stories.json"))
    picked, not_stories = [], []
    for story in load("annapolis_stories.json"):
        when = estimate(story["id"])
        words = count_words(story["content"])
        if not when or when[0] < args.since or words < args.min_words:
            continue
        if story["id"] in EXCLUDE:
            not_stories.append(f"{story['title']} ({EXCLUDE[story['id']]})")
            continue
        if NOT_A_STORY.search(story["title"]):
            not_stories.append(story["title"])
            continue
        picked.append({**story, "estimated_date": "%d-%02d" % when, "words": words})
    picked, dropped = drop_near_duplicates(picked)
    print("Skipped as not stories:", *not_stories, sep="\n  ")
    print("Skipped as near-duplicates:", *dropped, sep="\n  ")
    save("annapolis_shortlist.json", picked)
    print("By year:", dict(sorted(Counter(s["estimated_date"][:4] for s in picked).items())))


def select(args):
    stories = load("annapolis_shortlist.json")
    scores = {s["id"]: s for s in load("annapolis_scores.json")}
    missing = [s["id"] for s in stories if s["id"] not in scores]
    if missing:
        raise SystemExit(f"{len(missing)} shortlisted stories have no score: {missing}")

    months = {
        s["id"]: int(s["estimated_date"][:4]) * 12 + int(s["estimated_date"][5:]) for s in stories
    }
    oldest, newest = min(months.values()), max(months.values())
    candidates = []
    for story in stories:
        score = scores[story["id"]]
        depth = sum(score[k] * w for k, w in DEPTH.items()) / (3 * sum(DEPTH.values()))
        recency = (months[story["id"]] - oldest) / max(1, newest - oldest)
        if score["relevance"] < args.min_relevance or depth < args.min_depth:
            continue
        candidates.append(
            {
                "id": story["id"],
                "title": story["title"],
                "estimated_date": story["estimated_date"],
                "topic": score["topic"],
                "reason": score["reason"],
                "caution": score.get("caution"),
                "score": round((1 - args.recency_weight) * depth + args.recency_weight * recency, 3),
                "depth": round(depth, 3),
                "relevance": score["relevance"],
                **{k: score[k] for k in DEPTH},
                "words": story["words"],
                "dateline": story["dateline"],
                "content": story["content"],
                "captions": story["captions"],
                "image_url": story["image_url"],
            }
        )
    candidates.sort(key=lambda s: (-s["score"], -s["id"]))

    chosen, per_topic, capped = [], Counter(), []
    for story in candidates:
        if len(chosen) == args.limit:
            break
        if per_topic[story["topic"]] >= args.topic_cap:
            capped.append(story)
            continue
        per_topic[story["topic"]] += 1
        chosen.append(story)
    save("annapolis_distilled.json", chosen)
    print(f"{len(candidates)} of {len(stories)} cleared the relevance and depth minimums")
    print("By year:", dict(sorted(Counter(s["estimated_date"][:4] for s in chosen).items())))
    print("By topic:", dict(per_topic.most_common()))
    print("Left out by the topic cap:", *(f"{s['id']} {s['title']}" for s in capped), sep="\n  ")


def main():
    parser = argparse.ArgumentParser(description="Distill Annapolis coverage")
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("shortlist", help="Filter by estimated date and length")
    p.add_argument("--since", type=int, default=2022, help="First year (default 2022)")
    p.add_argument("--min-words", type=int, default=800)
    p.set_defaults(run=shortlist)
    p = sub.add_parser("select", help="Rank scored stories")
    p.add_argument("--limit", type=int, default=90, help="Maximum stories to keep")
    p.add_argument("--topic-cap", type=int, default=12, help="Maximum per topic")
    p.add_argument("--min-relevance", type=int, default=2)
    p.add_argument("--min-depth", type=float, default=0.5)
    p.add_argument("--recency-weight", type=float, default=0.25)
    p.set_defaults(run=select)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()

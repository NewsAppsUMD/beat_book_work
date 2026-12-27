#!/usr/bin/env python3
"""
Parse the Capital News Service WordPress export and isolate Annapolis coverage.

Writes two JSON files next to the export:
  cns_stories.json        every post, cleaned
  annapolis_stories.json  posts with at least one Annapolis match

Each Annapolis story has an `annapolis_match` list saying why it was included:
  dateline    ANNAPOLIS dateline near the top of the story
  mention     "Annapolis" in the title, text or photo captions
              (street names such as Annapolis Road are ignored)
  statehouse  refers to the General Assembly, State House, House of Delegates
              or state Senate (other states' and the U.N.'s are ignored)

Usage:
    python parse_cns.py cns/Posts-Export-2026-November-13-0234.xml
"""

import argparse
import html
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

# Bylines, credits and correction notes can precede the dateline.
LEAD_CHARS = 400

# Characters that are illegal in XML 1.0 but turn up in the export.
ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")

# Elements and shortcodes whose contents are not story text.
DROP_BLOCKS = re.compile(
    r"<!--.*?-->"
    r"|<(script|style|noscript|iframe|svg|object)\b[^>]*>.*?</\1\s*>"
    r"|\[(caption|vc_raw_html|vc_raw_js|embed|audio|video)\b[^\]]*\].*?\[/\2\]",
    re.I | re.S,
)
CAPTION = re.compile(r"\[caption\b[^\]]*\](.*?)\[/caption\]", re.I | re.S)
# Only known shortcodes: reporters use [brackets] inside quotes.
SHORTCODE = re.compile(
    r"\[/?(?:vc_\w+|caption|embed|audio|video|gallery|smartslider3|contact-\w+)\b[^\]]*\]",
    re.I,
)
BLOCK_TAG = re.compile(
    r"</?(?:p|div|br|h[1-6]|li|ul|ol|blockquote|tr|table|hr|section|figure|figcaption)\b[^>]*>",
    re.I,
)
TAG = re.compile(r"</?[a-z][^>]*>", re.I)

CITY = r"[A-Z][A-Z.'’]+(?: [A-Z][A-Z.'’]+){0,3}"
STATE = r"(?:, ?[A-Z][\w.]+(?: [A-Z][\w.]+)?)?"
DATELINE = re.compile(
    # "ANNAPOLIS, Md. --", "COLLEGE PARK – "
    # (not the "MD" in "Hyattsville, MD --")
    rf"(?<![\w-])(?<!, )(?P<spaced>{CITY}{STATE})(?: ?(?:--+|[–—])| - ?| -(?=\w))"
    # "ANNAPOLIS-A group", "COLLEGE PARK- When"; line start only, so that
    # terms like COVID-19 or CNS-TV are not taken for places
    rf"|^\W*(?P<tight>{CITY}{STATE})-(?=\s|[\"“‘']?[A-Z][a-z]|A )"
    # "Annapolis -- ", "College Park, MD - "
    r"|^(?P<mixed>Annapolis|(?:[A-Z][a-z]+ ?){1,3}, ?(?:MD|Md\.?|Maryland)) ?(?:--+|[–—]|-)"
    # Dash missing altogether; limited to the CNS bureaus
    r"|(?<![\w-])(?P<bare>ANNAPOLIS|WASHINGTON|BALTIMORE|COLLEGE PARK)\b",
    re.M,
)
NOT_PLACES = {"CNS", "UPDATE", "UPDATED", "CORRECTION", "VIDEO", "PHOTOS", "MORE"}

STATEHOUSE = re.compile(
    r"\b(?:General Assembly|State House|[Ss]tatehouse|House of Delegates|[Ss]tate [Ss]enate)\b"
)
# Same phrases belonging to somebody else, judged by the words just before.
OTHER_BODY = re.compile(
    r"(?:\bU\.? ?N\.?|United Nations|Virginia|Pennsylvania|Delaware|North Carolina"
    r"|Georgia|Ohio|Illinois|Indiana|Kentucky|Tennessee|Connecticut|New York"
    r"|New Jersey|Colorado|Missouri|Texas|California|Florida|Massachusetts"
    r"|South Carolina|Wisconsin|Michigan|Rhode Island|Vermont|Iowa)(?:['’]s?)?\s+$"
)


def clean_text(markup):
    """Strip HTML and shortcodes, keeping paragraph breaks."""
    text = DROP_BLOCKS.sub("\n", markup)
    text = SHORTCODE.sub("\n", text)
    text = BLOCK_TAG.sub("\n", text)
    text = TAG.sub("", text)
    text = html.unescape(text).replace("\u200b", "")
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return "\n\n".join(line for line in lines if line)


def find_captions(markup):
    return [text for text in map(clean_text, CAPTION.findall(markup)) if text]


def find_dateline(text):
    """Return the first dateline near the top of the story, or None."""
    for match in DATELINE.finditer(text[:LEAD_CHARS]):
        place = match[match.lastgroup]
        # A correction note or byline in capitals can run into the city.
        if re.search(r"\bANNAPOLIS\b", place):
            place = place[place.index("ANNAPOLIS"):]
        if place not in NOT_PLACES:
            return place
    return None


def annapolis_matches(title, text, dateline, captions=()):
    reasons = []
    if dateline and dateline.upper().startswith("ANNAPOLIS"):
        reasons.append("dateline")
    full = "\n".join([title, text, *captions])
    # The dateline itself should not count as a mention.
    body = full.replace(dateline, "", 1) if reasons else full
    if re.search(r"\bannapolis\b(?! (?:road|rd)\b)", body, re.I):
        reasons.append("mention")
    if any(
        not OTHER_BODY.search(full[max(0, m.start() - 30):m.start()])
        for m in STATEHOUSE.finditer(full)
    ):
        reasons.append("statehouse")
    return reasons


def parse_posts(path):
    raw = Path(path).read_text(encoding="utf-8")
    root = ET.fromstring(ILLEGAL_XML.sub("", raw).encode("utf-8"))
    first_seen = {}
    stories = []
    for post in root.iter("post"):
        def field(tag):
            return (post.findtext(tag) or "").strip()

        post_id = int(field("ID"))
        title = html.unescape(field("Title"))
        content = clean_text(field("Content"))
        dateline = find_dateline(content)
        captions = find_captions(field("Content"))
        # Posts repeating an earlier post's text point back to it.
        original = first_seen.setdefault(content, post_id) if content else post_id
        stories.append(
            {
                "id": post_id,
                "title": title,
                "dateline": dateline,
                "content": content,
                "captions": captions,
                "image_url": field("ImageURL"),
                "image_caption": clean_text(field("ImageCaption")),
                "duplicate_of": original if original != post_id else None,
                "annapolis_match": annapolis_matches(
                    title, content, dateline, captions
                ),
            }
        )
    return stories


def write_json(path, stories):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(stories, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(stories):,} stories to {path}")


def main():
    parser = argparse.ArgumentParser(
        description="Parse a CNS XML export and isolate Annapolis coverage"
    )
    parser.add_argument("export", type=Path, help="Path to the XML export")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Where to write the JSON files (default: same directory as the export)",
    )
    parser.add_argument(
        "--dateline-only",
        action="store_true",
        help="Limit annapolis_stories.json to stories with an ANNAPOLIS dateline",
    )
    args = parser.parse_args()
    out = args.output_dir or args.export.parent
    out.mkdir(parents=True, exist_ok=True)

    stories = parse_posts(args.export)
    annapolis = [
        s
        for s in stories
        if ("dateline" in s["annapolis_match"] if args.dateline_only else s["annapolis_match"])
    ]
    write_json(out / "cns_stories.json", stories)
    write_json(out / "annapolis_stories.json", annapolis)

    print("Annapolis stories by match:")
    for reasons, count in Counter(" + ".join(s["annapolis_match"]) for s in annapolis).most_common():
        print(f"  {count:>6,}  {reasons}")
    print(f"Duplicates among them: {sum(s['duplicate_of'] is not None for s in annapolis):,}")


if __name__ == "__main__":
    main()

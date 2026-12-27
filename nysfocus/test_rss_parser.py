import json
import tempfile
import unittest
from pathlib import Path

import feedparser

from rss_parser import entry_to_dict, save_entries


def entry(**overrides):
    base = {
        "title": "A story",
        "link": "https://nysfocus.com/2026/12/23/a-story",
        "published": "Wed, 23 Dec 2026 05:00:00 -0500",
        "published_parsed": "2026-12-23T10:00:00",
        "modified": "",
        "summary": "Summary",
        "content": "<p>Body</p>",
        "author": "Reporter",
        "id": "1",
        "tags": ["New York State"],
    }
    return {**base, **overrides}


class SaveEntriesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.day = self.base / "2026" / "2026-12-23" / "2026-12-23.json"

    def read(self):
        return json.loads(self.day.read_text(encoding="utf-8"))

    def test_new_story_is_saved_by_publish_date(self):
        self.assertEqual(save_entries([entry()], self.base), (1, 0))
        self.assertEqual(self.read()["entry_count"], 1)

    def test_unchanged_story_leaves_file_untouched(self):
        save_entries([entry()], self.base)
        before = self.day.read_text(encoding="utf-8")
        self.assertEqual(save_entries([entry()], self.base), (0, 0))
        self.assertEqual(self.day.read_text(encoding="utf-8"), before)

    def test_edited_story_is_replaced(self):
        save_entries([entry()], self.base)
        self.assertEqual(save_entries([entry(title="Corrected")], self.base), (0, 1))
        self.assertEqual([e["title"] for e in self.read()["entries"]], ["Corrected"])

    def test_redated_story_stays_in_its_original_file(self):
        save_entries([entry()], self.base)
        redated = entry(published_parsed="2026-12-24T10:00:00")
        self.assertEqual(save_entries([redated], self.base), (0, 1))
        self.assertEqual(len(list(self.base.glob("*/*/*.json"))), 1)
        self.assertEqual(self.read()["entry_count"], 1)


class EntryToDictTest(unittest.TestCase):
    def test_reads_feed_fields(self):
        feed = feedparser.parse(
            '<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:media="http://search.yahoo.com/mrss/" '
            'xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item>'
            "<title>T</title><link>https://nysfocus.com/x</link><guid>7</guid>"
            "<pubDate>Wed, 23 Dec 2026 23:00:00 -0500</pubDate>"
            "<dc:modified>Thu, 24 Dec 2026 16:12:16 -0500</dc:modified>"
            "<dc:creator>Reporter</dc:creator><category>Courts</category>"
            "<description>Summary</description>"
            "<media:description>Photo caption</media:description>"
            "<content:encoded><![CDATA[<p>Body</p>]]></content:encoded>"
            "</item></channel></rss>"
        )
        result = entry_to_dict(feed.entries[0])
        self.assertEqual(result["id"], "7")
        self.assertEqual(result["published_parsed"], "2026-12-24T04:00:00")
        self.assertEqual(result["modified"], "Thu, 24 Dec 2026 16:12:16 -0500")
        self.assertEqual(result["author"], "Reporter")
        self.assertEqual(result["content"], "<p>Body</p>")
        self.assertEqual(result["tags"], ["Courts"])


if __name__ == "__main__":
    unittest.main()

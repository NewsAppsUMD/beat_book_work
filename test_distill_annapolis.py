import unittest

from distill_annapolis import (
    NOT_A_STORY, count_words, date_estimator, drop_near_duplicates
)


def post(post_id, month):
    return {"id": post_id, "image_url": f"https://x.org/uploads/{month}/a.jpg"}


class DistillTest(unittest.TestCase):
    def test_date_ignores_reused_old_image(self):
        posts = [post(60000 + i, "2023/04") for i in range(20)] + [post(60020, "2016/09")]
        estimate = date_estimator(posts)
        self.assertEqual(estimate(60020), (2023, 4))
        self.assertIsNone(estimate(45000))  # bulk import

    def test_near_duplicates_keep_titled_copy(self):
        text = " ".join(f"word{i}" for i in range(100))
        a = {"id": 1, "title": "", "content": text + " extra words", "words": 102}
        b = {"id": 2, "title": "Bill", "content": text, "words": 100}
        c = {"id": 3, "title": "Other", "content": "entirely different text in this one", "words": 6}
        kept, dropped = drop_near_duplicates([a, b, c])
        self.assertEqual([s["id"] for s in kept], [2, 3])
        self.assertEqual(dropped[0][:2], (1, 2))

    def test_repeated_body_counted_once(self):
        self.assertEqual(count_words("one two three\n\none two three"), 3)

    def test_not_a_story(self):
        for title in ("Live updates from Sine Die", "TEST Dinner", "PHOTOS: Boat shows"):
            self.assertTrue(NOT_A_STORY.search(title), title)
        for title in ("Legislation requiring fentanyl tests could save lives", "Living shorelines"):
            self.assertFalse(NOT_A_STORY.search(title), title)


if __name__ == "__main__":
    unittest.main()

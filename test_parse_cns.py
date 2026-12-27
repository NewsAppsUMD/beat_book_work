import unittest

from parse_cns import annapolis_matches, clean_text, find_dateline


class DatelineTest(unittest.TestCase):
    def test_variants(self):
        cases = {
            "ANNAPOLIS - Gov. X": "ANNAPOLIS",
            "ANNAPOLIS -A bill": "ANNAPOLIS",
            "ANNAPOLIS-A group of": "ANNAPOLIS",
            "ANNAPOLIS--Mary": "ANNAPOLIS",
            "ANNAPOLIS Southern Maryland lawmakers": "ANNAPOLIS",
            "ANNAPOLIS, Md. — A bill": "ANNAPOLIS, Md.",
            "*CORRECTION APPENDED ANNAPOLIS, Maryland – Maryland": "ANNAPOLIS, Maryland",
            "By Jon Banister\n\nCapital News Service\n\nANNAPOLIS -- Maryland": "ANNAPOLIS",
            "Video by Caroline Woodall/CNS-TV ANNAPOLIS - Gov.": "ANNAPOLIS",
            "COLLEGE PARK- When Emily": "COLLEGE PARK",
            "WASHINGTON - Lawmakers in Annapolis": "WASHINGTON",
            "Annapolis -- On the sixth day": "Annapolis",
            "Annapolis, MD- The league": "Annapolis, MD",
            "College Park, MD -- Combat Paper": "College Park, MD",
            "COVID-19 cases rose in Annapolis.": None,
            "A story with no dateline.": None,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(find_dateline(text), expected)


class MatchTest(unittest.TestCase):
    def test_reasons(self):
        m = lambda text: annapolis_matches("", text, find_dateline(text))
        self.assertEqual(m("ANNAPOLIS - A bill"), ["dateline"])
        self.assertEqual(m("BALTIMORE - He drove to Annapolis"), ["mention"])
        self.assertEqual(m("Annapolis, MD - A bill"), ["dateline"])
        self.assertEqual(m("BOWIE - A crash on Annapolis Road"), [])
        self.assertEqual(annapolis_matches("", "", None, ["Boats in Annapolis"]), ["mention"])
        self.assertEqual(m("BALTIMORE - The General Assembly voted"), ["statehouse"])
        self.assertEqual(m("WASHINGTON - The U.N. General Assembly met"), [])
        self.assertEqual(m("WASHINGTON - The Virginia House of Delegates met"), [])


class CleanTest(unittest.TestCase):
    def test_markup(self):
        self.assertEqual(
            clean_text('[caption id="1"]<img src="x"/> Cap[/caption]<p>One&nbsp;<b>two</b></p><p>[They] ran</p>'),
            "One two\n\n[They] ran",
        )


if __name__ == "__main__":
    unittest.main()

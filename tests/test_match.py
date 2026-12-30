"""On-screen pictures and text have to match what is being said (Kieron, 30 Dec 2026)."""
import unittest

from finshorts.check import _spoken_figure, check_match


def script(**kw):
    sc = {"format": "newsglobe", "script": "Erdogan met Putin. Shares rose seventy-five percent in Havana.",
          "intro": {"face": "Recep Tayyip Erdoğan"},
          "beats": [{"cam": [30, 40, 2]}, {"at": "Shares", "cam": [-82, 23, 4], "pins": [{"ll": [-82.4, 23.1], "label": "Havana"}]}]}
    sc.update(kw)
    return sc


class Match(unittest.TestCase):
    def run_check(self, sc):
        return check_match(sc, sc["script"].lower())

    def test_matching_script_is_clean(self):
        self.assertEqual(self.run_check(script(yt_title="Up 75%")), ([], []))

    def test_wrong_face_and_swapped_coordinates_are_errors(self):
        self.assertIn("never names", self.run_check(script(intro={"face": "Elon Musk"}))[0][0])
        sc = script()
        sc["beats"][1]["pins"][0]["ll"] = [23.1, -82.4]
        self.assertIn("off screen", self.run_check(sc)[0][0])

    def test_different_number_is_flagged(self):
        self.assertIn("57", self.run_check(script(yt_title="Up 57%"))[1][0])

    def test_spoken_figures(self):
        for fig, said in (("0.6", "zero point six percent"), ("2014", "in twenty fourteen"), ("4,500", "four thousand five hundred"),
                          ("150", "a hundred and fifty"), ("2027.", "by twenty twenty-seven."), ("4.00", "four percent"), ("12", "12 ships.")):
            self.assertTrue(_spoken_figure(fig, said), fig)
        self.assertFalse(_spoken_figure("57", "seventy five"))


if __name__ == "__main__":
    unittest.main()

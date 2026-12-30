import unittest

from finshorts.check import check_payout

FILLER = "The factory makes drone parts. " * 20


def script(**kw):
    sc = {"script": "Vladimir Putin did it. " + FILLER + "The bill stays.", "shape": "clues", "ending": "verdict",
          "url": "https://a.example/1", "figures_source": ["https://b.example/2 (dates)"],
          "beats": [{}, {"view": "A", "view_label": "THE CATCH"}, {"view": "B", "view_label": "THE VERDICT"}]}
    return {**sc, **kw}


def run(sc, last2=()):
    return check_payout(sc, sc["script"].lower(), list(last2))


class Payout(unittest.TestCase):
    def errs(self, want, sc, last2=()):
        self.assertTrue(any(want in e for e in run(sc, last2)[0]), run(sc, last2)[0])

    def test_clean(self):
        self.assertEqual(run(script(), [script(shape="timeline", ending="flip")]), ([], []))

    def test_rotation(self):
        self.errs("shape `clues` was used", script(), [script(ending="flip")])
        self.errs("ending `verdict` was used", script(), [script(shape="timeline")])

    def test_old_scripts_count_as_question_endings(self):
        q = script(ending="question", script=FILLER + "Who pays?", beats=[{}, {"question": "Who pays?"}])
        self.assertEqual(run(q)[0], [])
        self.errs("ending `question` was used", q, [{"script": "Old one. Who pays?"}])

    def test_ending_matches_script_and_beats(self):
        self.errs("don't close on a question", script(script=FILLER + "Who pays?"))
        self.errs("no \"question\" beat", script(beats=[{}, {"question": "Who?"}]))
        self.errs("doesn't end on one", script(ending="question"))

    def test_habit_lines(self):
        a = script(script=FILLER + "If it stops, I'm wrong.")
        self.assertEqual(run(a)[0], [])
        self.errs("I'm wrong if", a, [script(shape="timeline", ending="flip", script="I called it badly.")])

    def test_persona_and_advice(self):
        self.errs("real person or expert", script(script="As an analyst, " + FILLER))
        self.errs("real person or expert", script(description="This one hits my mortgage"))
        self.errs("is advice", script(script=FILLER + "You should sell."))
        self.assertEqual(run(script(script="Your pension owns it. " + FILLER))[0], [])

    def test_labels_and_sources(self):
        self.errs("same label", script(beats=[{"view": "A"}, {"view": "B"}]))
        self.assertTrue(run(script(figures_source=None))[1])


if __name__ == "__main__":
    unittest.main()

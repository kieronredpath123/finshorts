import os
import unittest
from datetime import datetime
from unittest import mock

from finshorts import schedule
from finshorts.ownvoice import align, shift


def say(text, start=0.0):
    return [{"w": w, "s": start + i, "e": start + i + 0.8} for i, w in enumerate(text.split())]


class Align(unittest.TestCase):
    def test_exact(self):
        words, keep, share = align("Putin did it. Now what?", say("Putin did it now what"))
        self.assertEqual([w["w"] for w in words], ["Putin", "did", "it.", "Now", "what?"])
        self.assertEqual((len(keep), share), (1, 1.0))

    def test_retake_is_cut(self):
        words, keep, _ = align("They found it hidden near a factory", say("They found it hid They found it hidden near a factory"))
        out = shift(words, keep)
        self.assertLess(out[-1]["e"], 7.5)
        self.assertTrue(all(a["e"] <= b["s"] + 0.01 for a, b in zip(out, out[1:])), out)

    def test_last_take_wins(self):
        words, keep, _ = align("Buffett died at ninety-six. Berkshire said so",
                               say("Buffett died at Buffett died at 96 Berkshire said so"))
        self.assertEqual(keep[0][0], 2.95)

    def test_number_spelled_differently(self):
        words, keep, share = align("In twenty twenty-four a warehouse burned", say("In 2024 a warehouse burned"))
        self.assertEqual(len(keep), 1)
        self.assertTrue(1 > share > 0.5)
        self.assertTrue(words[0]["e"] <= words[1]["s"] <= words[2]["s"] < words[3]["s"])

    def test_wrong_recording(self):
        self.assertLess(align("Putin did it", say("totally different words here"))[2], 0.5)


class Slots(unittest.TestCase):
    def test_early_push_keeps_its_own_slot(self):
        now = datetime(2026, 12, 31, 17, 40, tzinfo=schedule.LONDON)
        sc = {"slot_date": "2026-12-31", "slot": 20}
        with mock.patch.object(schedule, "read_json", lambda p, d=None: sc), mock.patch.dict(os.environ, clear=True):
            self.assertEqual(schedule.own_slot("finance", "x", now), 20)
            self.assertIsNone(schedule.own_slot("finance", "x", now.replace(hour=21)))
            self.assertIsNone(schedule.own_slot("finance", "x", now.replace(day=30)))


if __name__ == "__main__":
    unittest.main()

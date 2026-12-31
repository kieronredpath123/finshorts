"""Every video needs background sound all the way through (Kieron, 30 Dec 2026)."""
import unittest

import numpy as np

from finshorts import ambience, sound
from finshorts.sound import SR


def db(x):
    return 20 * np.log10(float(np.sqrt(np.mean(x ** 2))) + 1e-9)


class Background(unittest.TestCase):
    def test_scene_follows_the_story(self):
        self.assertEqual(ambience.pick("Three tankers were hit in the Strait of Hormuz"), "sea")
        self.assertEqual(ambience.pick("Russian missiles struck Kyiv in the biggest attack of the war"), "war")
        self.assertEqual(ambience.pick("Shares soared and investors piled in"), "trading")
        self.assertIsNone(ambience.pick("Honestly? I doubt it."))

    def test_scenes_cover_the_whole_video(self):
        got = ambience.plan([(0, "Honestly?"), (5, "missiles"), (6, "tankers"), (20, "what?"), (30, "tankers")], 40)
        self.assertEqual(got, [("newsroom", 0.0, 5.0), ("war", 5.0, 30.0), ("sea", 30.0, 40)])

    def test_every_scene_is_continuous(self):
        for name, make in ambience.MAKERS.items():
            x = ambience.phone_band(ambience.track("t", [(name, 0, 8)], 8))
            quiet = min(db(x[i:i + SR]) for i in range(0, 7 * SR, SR // 2))
            self.assertGreater(quiet, -12, name)     # 0 dB is the scene's own average
            self.assertTrue(np.isfinite(x).all(), name)

    def test_bed_is_audible_on_a_phone_but_under_the_voice(self):
        dur = 12
        t = np.arange(dur * SR) / SR
        voice = (0.2 * np.sin(2 * np.pi * 700 * t) * ((t % 4) < 3)).astype(np.float32)     # talks 3s, pauses 1s
        bed = ambience.phone_band(sound.background("t", voice, dur, [("crowd", 0, 6), ("sea", 6, dur)]))
        said = db(0.2 * np.sin(2 * np.pi * 700 * t))
        talk, gap = bed[int(4.8 * SR):int(6.8 * SR)], bed[int(7.4 * SR):int(7.95 * SR)]
        self.assertTrue(-21 < db(talk) - said < -10, db(talk) - said)
        self.assertGreater(db(gap), db(talk))
        for i in range(0, (dur - 1) * SR, SR // 2):
            self.assertGreater(db(bed[i:i + SR // 2]) - said, -27)


if __name__ == "__main__":
    unittest.main()

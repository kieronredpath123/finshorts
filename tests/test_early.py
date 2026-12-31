"""Morning runs make the 15:00, 18:00 and 20:00 videos (Kieron, 31 Dec 2026)."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from finshorts import check, post, recheck, schedule
from finshorts.config import channel

L = schedule.LONDON


class FakeClock(datetime):
    at = None

    @classmethod
    def now(cls, tz=None):
        return cls.at.astimezone(tz) if tz else cls.at.replace(tzinfo=None)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.scripts = self.dir / "scripts"
        self.scripts.mkdir()
        for mod in (schedule, post, recheck, check):
            for name, value in (("state_dir", lambda ch: self.dir), ("scripts_dir", lambda ch: self.scripts)):
                if hasattr(mod, name):
                    self.patch(mod, name, value)
        env = mock.patch.dict(os.environ, {"UPLOAD_POST_API_KEY": "k", "POST_VISIBILITY": "public"}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def patch(self, mod, name, value):
        p = mock.patch.object(mod, name, value)
        p.start()
        self.addCleanup(p.stop)

    def script(self, vid, slot, day="2027-01-01", **kw):
        (self.scripts / f"{vid}.json").write_text(json.dumps({"id": vid, "slot_date": day, "slot": slot, **kw}))

    def posted(self):
        return json.loads((self.dir / "posted.json").read_text())


class Plan(Base):
    def plan(self, h, m=17):
        p = schedule.plan("finance", datetime(2027, 1, 1, h, m, tzinfo=L))
        return p["slot"], p["platforms"], bool(p["filled_by"])

    def test_a_whole_day(self):
        self.assertEqual(self.plan(7), (8.5, ["youtube"], False))
        for n, (h, slot, plats) in enumerate([(8, 15, ["youtube"]), (9, 18, ["youtube"]), (10, 20, ["youtube", "tiktok"])]):
            self.assertEqual(self.plan(h), (slot, plats, False))
            self.script(f"s{n}", slot)
        self.assertEqual(self.plan(10, 40), (20, ["youtube", "tiktok"], True))
        self.assertEqual(self.plan(11), (12, ["youtube", "tiktok"], False))
        self.assertEqual(self.plan(16), (17, ["tiktok"], False))
        self.assertEqual(self.plan(19), (20, ["youtube", "tiktok"], True))
        self.assertEqual(self.plan(22), (23, ["tiktok"], False))

    def test_a_missed_morning_run_leaves_only_the_last_slot_for_the_evening(self):
        self.script("a", self.plan(9)[0])
        self.script("b", self.plan(10)[0])
        self.assertEqual(self.plan(19), (20, ["youtube", "tiktok"], False))

    def test_check_wants_the_slot(self):
        now = datetime(2027, 1, 1, 8, 25, tzinfo=L)
        self.assertIn('"slot": 15', check.check_slot({"id": "x"}, "finance", "", now)[0][0])
        ok = {"id": "x", "slot_date": "2027-01-01", "slot": 15}
        self.assertEqual(check.check_slot(ok, "finance", "all fine", now), ([], []))
        self.assertTrue(check.check_slot(ok, "finance", "oil jumped this morning", now)[1])
        self.assertEqual(check.check_slot({"id": "x"}, "finance", "", now.replace(hour=11)), ([], []))

    def test_no_trump_next_to_trump_on_the_day(self):
        self.script("a", 15, title_card="Trump did it")
        now = datetime(2027, 1, 1, 11, 25, tzinfo=L)
        self.assertTrue(check._trump_next_door({"id": "n"}, "finance", now))
        self.assertFalse(check._trump_next_door({"id": "n"}, "finance", now.replace(hour=16)))


class Post(Base):
    def setUp(self):
        super().setUp()
        self.patch(post, "OUT", self.dir)
        self.patch(recheck, "OUT", self.dir)
        self.patch(post, "datetime", FakeClock)
        FakeClock.at = FakeClock(2027, 1, 1, 10, 35, tzinfo=timezone.utc)
        self.patch(schedule, "datetime", FakeClock)
        self.sent, self.fail = [], set()
        self.patch(post.requests, "post", self.fake_upload)
        self.patch(post, "wait", lambda rid: {"status": "completed", "results": [
            {"platform": "youtube", "success": True, "post_url": "https://youtu.be/x"}]})
        (self.dir / "v.mp4").write_bytes(b"x")
        (self.dir / "v.json").write_text(json.dumps({"caption_full": "c", "youtube_title": "t", "caption": "c"}))

    def fake_upload(self, url, headers, data, files, timeout):
        plats = [v for k, v in data if k == "platform[]"]
        self.sent.append((plats, dict(data), headers))
        r = mock.Mock(status_code=500 if set(plats) & self.fail else 200, headers={"content-type": "application/json"})
        r.json.return_value = {"request_id": "+".join(plats)}
        return r

    def near(self, text, hour):
        got = datetime.fromisoformat(text.replace("Z", "+00:00"))
        self.assertLessEqual(abs(got - datetime(2027, 1, 1, hour, tzinfo=timezone.utc)), timedelta(minutes=25))

    def test_shared_slot_goes_to_youtube_now_and_tiktok_at_eight(self):
        self.script("v", 20)
        post.post("v", "finance")
        (yt, yd, yh), (tt, td, th) = self.sent
        self.assertEqual((yt, tt), (["youtube"], ["tiktok"]))
        self.near(yd["youtube_publish_at"], 20)
        self.assertNotIn("scheduled_date", yd)
        self.assertEqual(td["scheduled_date"], yd["youtube_publish_at"])
        self.assertNotIn("youtube_publish_at", td)
        self.assertNotEqual(yh["Idempotency-Key"], th["Idempotency-Key"])
        rec = self.posted()["v"]
        self.assertEqual((rec["status"], rec["also"]["status"], rec["also"]["request_id"]), ("completed", "scheduled", "tiktok"))

    def test_youtube_only_slot(self):
        self.script("v", 15)
        post.post("v", "finance")
        self.assertEqual([s[0] for s in self.sent], [["youtube"]])
        self.near(self.sent[0][1]["youtube_publish_at"], 15)

    def test_normal_run_is_unchanged(self):
        FakeClock.at = FakeClock(2027, 1, 1, 11, 30, tzinfo=timezone.utc)
        post.post("v", "finance")
        self.assertEqual([s[0] for s in self.sent], [["youtube", "tiktok"]])
        self.assertNotIn("youtube_publish_at", self.sent[0][1])

    def test_never_uploads_early_before_the_reset(self):
        london = datetime(2027, 1, 1, 7, 40, tzinfo=L)
        self.assertFalse(post._goes_early(london.replace(hour=15), london))
        self.assertTrue(post._goes_early(london.replace(hour=15), london.replace(hour=8)))

    def test_lost_tiktok_upload_is_sent_again_on_its_own(self):
        self.script("v", 20)
        self.fail = {"tiktok"}
        post.post("v", "finance")
        old = self.posted()["v"]
        self.assertTrue(old["also"]["unsent"])
        self.patch(recheck, "_status", lambda rid: (404, {}))
        now = datetime(2027, 1, 1, 11, 50, tzinfo=timezone.utc)
        self.assertEqual(recheck.check("finance", now), [("v", ["tiktok"])])
        part = recheck.retry_part(old, ["tiktok"])
        self.fail = set()
        later = recheck._when(part["send_at"])
        with mock.patch.dict(os.environ, {"POST_JITTER": "false"}):
            post.post("v", "finance", "public", ["tiktok"], request_id=recheck.retry_id("finance", "v", part), send_at=later)
        recheck.mark_retry("finance", "v", old, ["tiktok"])
        rec = self.posted()["v"]
        self.assertEqual((rec["platforms"], rec["also"]["platforms"], rec["also"]["retries"]), (["youtube"], ["tiktok"], 1))
        self.near(self.sent[-1][1]["scheduled_date"], 20)
        self.assertEqual(self.sent[-1][2]["X-Request-Id"], "finance-v-tiktok-retry1")

    def test_youtube_retry_keeps_the_tiktok_upload(self):
        self.script("v", 20)
        post.post("v", "finance")
        old = self.posted()["v"]
        post.post("v", "finance", "public", ["youtube"], publish_at=datetime(2027, 1, 2, 10, 15, tzinfo=timezone.utc))
        recheck.mark_retry("finance", "v", old, ["youtube"])
        rec = self.posted()["v"]
        self.assertEqual((rec["retries"], rec["also"]["request_id"]), (1, "tiktok"))

    def test_blocked_morning_upload_gets_a_new_time_after_the_reset(self):
        moved = []
        self.patch(recheck, "_job_id", lambda ch, vid: "job")
        self.patch(recheck, "_set_publish_time", lambda job, when: moved.append(when) or True)
        rec = {"publish_at": "2027-01-01T20:05:00+00:00"}
        now = datetime(2027, 1, 1, 10, 50, tzinfo=timezone.utc)
        recheck._space_out("finance", "v", rec, {"v": rec}, datetime(2027, 1, 2, 8, 11, tzinfo=timezone.utc), now)
        self.assertEqual(moved[0].date().isoformat(), "2027-01-02")


if __name__ == "__main__":
    unittest.main()

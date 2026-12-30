import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from finshorts import recheck, schedule

LIMIT = "youtube_project_daily_upload_limit"
AFTER_RESET = datetime(2026, 12, 23, 8, 50, tzinfo=timezone.utc)
BEFORE_RESET = datetime(2026, 12, 23, 7, 50, tzinfo=timezone.utc)


class Recheck(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "v1.json").write_text(json.dumps({"youtube_title": "Trump's library & the Red Cross"}))
        self.patched = []
        self.titles = ["something else 5 views play short"]
        self.failed = {"platform": "youtube", "success": False, "error_code": LIMIT, "error_message": "limit reached",
                       "upload_timestamp": "2026-12-22T17:46:02Z"}
        self.replies = {"req1": (200, {"status": "failed", "results": [self.failed]})}
        for name, value in {"state_dir": lambda ch: self.dir, "OUT": self.dir,
                            "channel": lambda ch: {"youtube_handle": "x", "platform_schedule": {
                                "youtube": {"slots": [8.5, 12, 15, 18, 20, 22]}}},
                            "_job_id": lambda ch, vid: "job-" + vid,
                            "_set_publish_time": lambda job, when: self.patched.append((job, when)) or True,
                            "live_titles": lambda handle: self.titles,
                            "_status": lambda rid: self.replies.get(rid, (404, {}))}.items():
            p = mock.patch.object(recheck, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.save(status="scheduled", results=[])

    def save(self, **kw):
        rec = {"at": "2026-12-22T17:38:51+00:00", "visibility": "public", "request_id": "req1", **kw}
        (self.dir / "posted.json").write_text(json.dumps({"v1": rec}))

    def record(self):
        return json.loads((self.dir / "posted.json").read_text())["v1"]

    def run_check(self, now=AFTER_RESET):
        return recheck.check("finance", now)

    def test_retries_shared_limit_only_after_reset(self):
        self.assertEqual(self.run_check(BEFORE_RESET), [])
        self.assertEqual(self.run_check(), [("v1", ["youtube"])])

    def test_only_the_failed_platform_is_retried(self):
        ok = {"platform": "tiktok", "success": True}
        self.replies["req1"] = (200, {"status": "completed", "results": [ok, self.failed]})
        self.assertEqual(self.run_check(), [("v1", ["youtube"])])

    def test_leaves_upload_posts_own_reschedule_alone(self):
        for extra in ({"retry_at": "2026-12-23T08:30:00Z"}, {"retried_in": "req2"}):
            self.replies["req1"] = (200, {"status": "failed", "results": [{**self.failed, **extra}]})
            self.assertEqual(self.run_check(), [])

    def test_stored_failure_that_has_since_gone_up(self):
        self.save(status="failed", results=[recheck.outcome(self.failed)])
        self.replies["req1"] = (200, {"status": "completed", "results": [{"platform": "youtube", "success": True}]})
        self.assertEqual(self.run_check(), [])
        self.assertEqual(self.record()["status"], "completed")

    def test_not_retried_when_already_on_the_channel(self):
        self.titles = [recheck._plain("Trump's library & the Red Cross, 12 views - play Short")]
        self.assertEqual(self.run_check(), [])
        self.assertTrue(self.record()["retried_ok"])

    def test_not_retried_when_the_channel_cannot_be_read(self):
        self.titles = None
        self.assertEqual(self.run_check(), [])

    def test_lost_retry_is_followed_not_sent_again(self):
        self.replies["finance-v1-retry1"] = (200, {"status": "processing"})
        self.assertEqual(self.run_check(), [])
        self.assertEqual((self.record()["request_id"], self.record()["retries"]), ("finance-v1-retry1", 1))
        self.assertEqual(self.run_check(), [])

    def test_not_retried_when_the_status_lookup_fails(self):
        self.replies["finance-v1-retry1"] = (500, {})
        self.assertEqual(self.run_check(), [])
        self.replies["req1"] = (500, {})
        self.assertEqual(self.run_check(), [])

    def test_gives_up_after_two_retries(self):
        self.save(status="scheduled", results=[], retries=2)
        self.assertEqual(self.run_check(), [])

    def test_delayed_videos_are_spread_between_the_slots(self):
        now = datetime(2026, 12, 28, 22, 30, tzinfo=timezone.utc)
        recs = {}
        for i in range(3):
            recs[f"v{i}"] = {"at": "2026-12-28T21:00:00+00:00", "visibility": "public", "request_id": f"r{i}",
                             "status": "scheduled", "results": []}
            self.replies[f"r{i}"] = (200, {"status": "retryable", "results": [
                {**self.failed, "retry_at": "2026-12-29T08:11:37.785028+00:00"}]})
        (self.dir / "posted.json").write_text(json.dumps(recs))
        self.assertEqual(self.run_check(now), [])
        self.assertEqual(self.run_check(now), [])   # a second look must not move them again
        self.assertEqual([j for j, _ in self.patched], ["job-v0", "job-v1", "job-v2"])
        for (_, got), (h, m) in zip(self.patched, [(10, 15), (13, 30), (16, 30)]):
            self.assertLessEqual(abs(got - datetime(2026, 12, 29, h, m, tzinfo=timezone.utc)), timedelta(minutes=7))

    def test_spacing_skips_past_and_taken_times(self):
        now = datetime(2026, 12, 29, 10, 30, tzinfo=timezone.utc)
        taken = {"a": {"results": [{"platform": "youtube", "success": True, "upload_at": "2026-12-29T13:40:00Z"}]}}
        got = recheck.spaced_time("finance", taken, now)
        self.assertLessEqual(abs(got - datetime(2026, 12, 29, 16, 30, tzinfo=timezone.utc)), timedelta(minutes=7))
        late = recheck.spaced_time("finance", {}, datetime(2026, 12, 29, 21, 30, tzinfo=timezone.utc))
        self.assertEqual(late.date().isoformat(), "2026-12-30")

    def test_spacing_uses_london_time_in_summer(self):
        got = recheck.spaced_time("finance", {}, datetime(2026, 7, 1, 7, 30, tzinfo=timezone.utc))
        self.assertLessEqual(abs(got - datetime(2026, 7, 1, 9, 15, tzinfo=timezone.utc)), timedelta(minutes=7))

    def test_a_refused_change_leaves_upload_posts_own_time(self):
        self.replies["req1"] = (200, {"status": "retryable", "results": [
            {**self.failed, "retry_at": "2026-12-23T08:55:00Z"}]})
        with mock.patch.object(recheck, "_set_publish_time", lambda job, when: False):
            self.assertEqual(self.run_check(BEFORE_RESET), [])
        self.assertNotIn("publish_at", self.record())

    def test_the_link_is_kept_from_a_scheduled_on_youtube_message(self):
        for said in ("Scheduled on YouTube for 2026-12-30T10:17:00Z (private until then): https://www.youtube.com/watch?v=abc",
                     "https://www.youtube.com/watch?v=abc"):
            self.assertEqual(recheck.outcome({"post_url": said})["post_url"], "https://www.youtube.com/watch?v=abc")
        self.assertIsNone(recheck.outcome({})["post_url"])

    def test_a_late_repost_does_not_fill_todays_slot(self):
        now = datetime(2026, 12, 24, 11, 17, tzinfo=schedule.LONDON)
        with mock.patch.multiple(schedule, state_dir=lambda ch: self.dir, scripts_dir=lambda ch: self.dir / "none",
                                 channel=lambda ch: {"slots": [12]}):
            self.save(at="2026-12-24T10:45:00+00:00")
            self.assertEqual(schedule.filled_by("finance", now), "v1")
            self.save(at="2026-12-24T10:45:00+00:00", retries=1)
            self.assertIsNone(schedule.filled_by("finance", now))


if __name__ == "__main__":
    unittest.main()

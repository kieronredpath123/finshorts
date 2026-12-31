import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from finshorts import analytics


def ago(hours):
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")


class Reposts(unittest.TestCase):
    """A video whose YouTube upload failed and was re-posted later, after its TikTok went up first time."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.first, self.later = ago(48), ago(10)
        self.record = {
            "at": self.later, "visibility": "public", "platforms": ["youtube"], "request_id": "retry",
            "results": [{"platform": "youtube", "success": True}],
            "previous": [{"at": self.first, "request_id": "first", "results": [
                {"platform": "tiktok", "success": True}, {"platform": "youtube", "success": False}]}]}
        self.replies = {
            "first": {"post": {"upload_timestamp": self.first}, "platforms": {
                "tiktok": {"success": True, "platform_post_id": "t1", "post_metrics": {"views": 232}},
                "youtube": {"success": False}}},
            "retry": {"post": {"upload_timestamp": self.later}, "platforms": {
                "youtube": {"success": True, "platform_post_id": "y1", "post_metrics": {"views": 50}}}}}
        self.asked = []
        for name, value in {"state_dir": lambda ch: self.dir, "_get": self.get, "PACE": 0,
                            "channel": lambda ch: {"upload_post_user": "u", "platforms": ["youtube", "tiktok"]}}.items():
            p = mock.patch.object(analytics, name, value)
            p.start()
            self.addCleanup(p.stop)

    def get(self, path, params=None):
        rid = path.rsplit("/", 1)[-1]
        if "post-analytics" not in path:
            return {}
        self.asked.append(rid)
        if isinstance(self.replies[rid], Exception):
            raise self.replies[rid]
        return self.replies[rid]

    def collect(self):
        (self.dir / "posted.json").write_text(json.dumps({"v1": self.record}))
        analytics.collect("finance")
        return json.loads((self.dir / "analytics" / "posts.json").read_text())["v1"]

    def test_both_platforms_keep_updating(self):
        got = self.collect()
        self.assertEqual(self.asked, ["first", "retry"])
        self.assertEqual(got["platforms"]["tiktok"]["metrics"]["views"], 232)
        self.assertEqual(got["platforms"]["youtube"]["metrics"]["views"], 50)

    def test_each_platform_keeps_its_own_posting_time(self):
        got = self.collect()
        self.assertEqual(got["posted_at"], self.first)
        self.assertNotIn("posted_at", got["platforms"]["tiktok"])
        self.assertEqual(got["platforms"]["youtube"]["posted_at"], self.later)

    def test_one_lookup_failing_keeps_the_other(self):
        self.replies["first"] = RuntimeError("503")
        self.assertEqual(self.collect()["platforms"]["youtube"]["metrics"]["views"], 50)

    def test_an_upload_that_failed_everywhere_is_not_looked_up(self):
        self.record["previous"][0]["results"] = [{"platform": "youtube", "success": False}]
        self.assertEqual(self.collect()["posted_at"], self.later)
        self.assertEqual(self.asked, ["retry"])

    def test_a_normal_post_is_unchanged(self):
        self.record = {"at": self.first, "visibility": "public", "request_id": "first"}
        self.collect()
        self.assertEqual(self.asked, ["first"])


if __name__ == "__main__":
    unittest.main()

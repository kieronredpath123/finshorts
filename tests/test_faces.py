import json
import unittest
from unittest import mock

from PIL import Image

from finshorts import faces, newsglobe, visuals, whiteboard


class Reply:
    def __init__(self, status=200, error=None, body=None):
        self.status_code, self._body = status, body or {}
        self.headers = {"mediawiki-api-error": error} if error else {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return self._body


BUSY = Reply(error="cirrussearch-too-busy-error")


class Faces(unittest.TestCase):
    def test_every_stored_portrait_opens_and_is_credited(self):
        index = json.loads(faces.INDEX.read_text(encoding="utf-8"))
        self.assertEqual({p.stem for p in faces.DIR.glob("*.jpg")}, set(index))
        for slug, e in index.items():
            self.assertEqual(faces.key(e["name"]), slug)
            self.assertTrue(e["credit"] and e["url"])
            self.assertGreaterEqual(min(faces.lookup(e["name"])[0].size), 250)

    def test_spellings(self):
        for a, b in [("Volodymyr Zelensky", "Volodymyr Zelenskyy"), ("Kim Jong-un", "Kim Jong Un"),
                     ("Recep Tayyip Erdogan", "Recep Tayyip Erdoğan"), ("Nicolas Maduro", "Nicolás Maduro")]:
            self.assertEqual(faces.lookup(a)[1], faces.lookup(b)[1])
        self.assertIsNone(faces.lookup("Nobody Realperson"))

    def test_regular_name_needs_no_network(self):
        with mock.patch.object(visuals.requests, "get", side_effect=AssertionError("network used")):
            photos, credits = newsglobe.fetch_photos({"intro": {"face": "Vladimir Putin"}})
        self.assertIn("p:Vladimir Putin", photos)
        self.assertEqual(len(credits), 2)

    def test_busy_reply_is_retried_then_raised(self):
        ok = Reply(body={"query": {}})
        with mock.patch.object(visuals.time, "sleep"):
            with mock.patch.object(visuals.requests, "get", side_effect=[BUSY, BUSY, ok]):
                self.assertIs(visuals._get("https://x"), ok)
            with mock.patch.object(visuals.requests, "get", return_value=BUSY) as g:
                with self.assertRaises(RuntimeError):
                    visuals._get("https://x")
                self.assertEqual(g.call_count, 4)

    def test_unknown_name_uses_wikipedia_then_search(self):
        im = Image.new("RGB", (800, 900))
        with mock.patch.object(visuals, "_wikipedia_portrait", return_value=(im, "u", "c")):
            self.assertEqual(whiteboard._fetch_photo("Some Body", "person", set()), (im, "c"))
        with mock.patch.object(visuals, "_wikipedia_portrait", side_effect=RuntimeError("down")), \
                mock.patch.object(visuals, "_usgov", return_value=[("u", None)]), \
                mock.patch.object(visuals, "_download", return_value=im):
            self.assertEqual(whiteboard._fetch_photo("Some Body", "person", set()), (im, None))

    def test_missing_face_still_renders(self):
        with mock.patch.object(whiteboard, "_fetch_photo", return_value=(None, None)):
            photos, _ = newsglobe.fetch_photos({"id": "x", "intro": {"face": "Some Body"}})
        self.assertEqual(photos, {})


if __name__ == "__main__":
    unittest.main()

import functools
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import fb_post, gen_images, pipeline, prepare_assets
from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.scraper import Product


class PoolOrderTest(unittest.TestCase):
    def test_newer_batch_wins_with_real_repo_without_scraped_at(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"

            def mk(sales):
                return Product(name="X", shop_name="s", affiliate_link="https://s.shopee.co.th/a", image_urls=[],
                               category="c", item_id="99900000001", sales_count=sales, price_range="200", scraped_at="")

            r = SQLiteProductRepository(db)
            r.save_batch([mk(111)], "old")
            r.save_batch([mk(222)], "new")
            r.close()
            with mock.patch("scripts.db.sqlite_repo.SQLiteProductRepository",
                            functools.partial(SQLiteProductRepository, db)):
                pool = pipeline._load_pool()
            self.assertEqual([p.sales_count for p in pool], [222])


class _Resp:
    def __init__(self, code, body):
        self.status_code, self._b, self.content = code, body, b"x"

    def json(self):
        return self._b


class _Session:
    def __init__(self):
        self.feeds = 0

    def post(self, url, data=None, files=None, timeout=0, **kw):
        if "is_ai_generated" in (data or {}):
            return _Resp(500, {"error": {"message": "ai fail"}})
        if url.endswith("/feed"):
            self.feeds += 1
            return _Resp(200, {"id": "POST_1"})
        return _Resp(200, {"id": "PHOTO"})


class AiLabelFailureTest(unittest.TestCase):
    def test_post_id_kept_when_ai_label_fails(self):
        with tempfile.TemporaryDirectory() as d:
            img = Path(d) / "a.jpg"
            img.write_bytes(b"x")
            plan = {"uploads": [{"file": str(img), "url": "https://g/v/P/photos", "data": {}}],
                    "feed": {"url": "https://g/v/P/feed", "data": {}}}
            res = fb_post.run_photos(plan, "tok", _Session())
            self.assertEqual(res["post"]["id"], "POST_1")
            self.assertFalse(res["ai_label"])
            self.assertIn("ai fail", res["ai_label_error"])

    def test_already_scheduled_blocks_retry(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d)
            self.assertIsNone(fb_post.already_scheduled(pkg, "photos"))
            (pkg / "post.json").write_text("{}", encoding="utf-8")
            fb_post.record_scheduled(pkg, "photos", "1_9")
            self.assertEqual(fb_post.already_scheduled(pkg, "photos"), "1_9")


if __name__ == "__main__":
    unittest.main()

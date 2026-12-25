"""offer_snippet: CFG ถูกฝังใน template และ force spec แปลงเป็น Sub ID ถูกต้อง"""
import json
import re
import unittest
from datetime import date
from unittest import mock

from scripts import offer_snippet


class OfferSnippetTests(unittest.TestCase):
    def test_parse_force(self):
        with mock.patch("scripts.ab_variant.assign_variant", return_value="B"):
            self.assertEqual(offer_snippet.parse_force("123:77:knife_sharpener:2026-12-16"),
                             ["123", "77", "KnifeSharpener", "FB20261216", "B"])
        # variant จาก product.json มาก่อน
        self.assertEqual(offer_snippet.parse_force("123:77:x:2026-12-16", "A")[4], "A")

    def test_build_snippet_embeds_config(self):
        cfg = offer_snippet.build_config(date(2026, 12, 16), [["1", "2", "X", "FB20261215"]],
                                         [["กรรไกร", "Scissors"]], [["9", "q"]], {"5"}, 4)
        js = offer_snippet.build_snippet(cfg)
        m = re.search(r"/\*CFG\*/(.*?)/\*CFG\*/", js, re.DOTALL)
        got = json.loads(m.group(1))
        self.assertEqual(got["link"]["sub4"], "FB20261216")
        self.assertEqual(got["link"]["top_n"], 4)
        self.assertEqual(got["exclude_ids"], ["5"])
        self.assertEqual(got["force"][0][3], "FB20261215")
        self.assertNotIn("csrftoken=", json.dumps(got))

    def test_force_only_makes_no_candidate_links(self):
        cfg = offer_snippet.build_config(None, [["1", "2", "X", "FB20261215"]], [], [], set(), 6)
        self.assertEqual(cfg["link"]["top_n"], 0)


if __name__ == "__main__":
    unittest.main()


def test_parse_force_accepts_explicit_variant():
    from scripts.offer_snippet import parse_force
    assert parse_force("111:222:gps_tracker:2026-12-14:b")[4] == "B"
    assert parse_force("111:222:gps_tracker:2026-12-14", "A")[4] == "A"

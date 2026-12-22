import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))
from build_compare_tables import check  # noqa: E402

ENTRY = {"kind": "1년형", "term": ["1년", "보험기간:1년"], "pay": ["한 번에", "일시납"], "refund": None, "who": None,
         "prices": [{"v": "100원", "q": "보험료:100원"}, {"v": "200원", "q": "보험료:200원"}],
         "cells": {"fire": ["기본", "가입금액까지", "화재손해"], "quake": ["특약", "", "지진위험"]}}


class CompareTables(unittest.TestCase):
    def test_only_quoted_values_survive(self):
        out, bad = check(ENTRY, "보험 기간 : 1년\n보험료 : 100원\n화재 손해")
        self.assertEqual([p["v"] for p in out["prices"]], ["100원"])
        self.assertEqual(out["cells"], {"fire": ["기본", "가입금액까지"]})
        self.assertEqual(out["term"], "1년")
        self.assertNotIn("pay", out)
        self.assertEqual(sorted(bad), ["200원", "pay", "quake"])
        self.assertNotIn("q", out["prices"][0])

    def test_source_is_complete(self):
        t = json.loads((ROOT / "data" / "insu" / "compare_tables" / "home_fire.json").read_text(encoding="utf-8"))
        ids = {r["id"] for r in t["rows"]}
        for k, p in t["products"].items():
            self.assertTrue(p["prices"], k)
            self.assertLessEqual(set(p["cells"]), ids, k)
            for c in p["cells"].values():
                self.assertIn(c[0], ("기본", "특약"))
                self.assertTrue(c[2], k)


if __name__ == "__main__":
    unittest.main()

import json
import pathlib
import re
import tempfile
import unittest

import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))

import build_ledger  # noqa: E402
import fill_gap_queue  # noqa: E402


class TestLedgerContract(unittest.TestCase):
    def test_normalize_and_shard_contract(self):
        # lets-entity.js v1 exact algorithm: NFKC -> lower -> collapse whitespace -> (h*31 + cp) % 256
        self.assertEqual(build_ledger.normalize_name("  Ｓａｍｓｕｎｇ   화재  "), "samsung 화재")
        for sample in ["삼성화재", "상법", "백내장 다초점", "2023다250746", "(무)5세대급여실손의료비보장보험"]:
            s = build_ledger.normalize_name(sample)
            h = 0
            for ch in s:
                h = (h * 31 + ord(ch)) % 256
            self.assertEqual(build_ledger.shard_of(sample), f"{h:02x}")

    def test_ledger_index_and_shards_consistent(self):
        idx_path = ROOT / "ledger" / "index.json"
        self.assertTrue(idx_path.exists(), "ledger/index.json must exist")
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
        self.assertEqual(idx["schema"], "lets.ledger_index.v1")
        self.assertEqual(idx["owner"], "insu")

        expected_kinds = {
            "insu_product": ("product", re.compile(r"^[0-9a-f]{14}$")),
            "insu_insurer": ("insurer", None),
            "insu_scene": ("scene", re.compile(r"^[a-z0-9_]+$")),
        }
        self.assertEqual(set(idx["kinds"].keys()), set(expected_kinds.keys()))

        for kind, (subdir, id_re) in expected_kinds.items():
            meta = idx["kinds"][kind]
            self.assertEqual(meta["buckets"], 256)
            self.assertEqual(meta["shard_template"], f"ledger/name-shards/{subdir}/{{shard}}.json")

            shard_dir = ROOT / "ledger" / "name-shards" / subdir
            files = sorted(shard_dir.glob("*.json"))
            self.assertEqual(len(files), 256, f"{kind} must publish all 256 shard files")

            seen_ids = set()
            for f in files:
                sh = f.stem
                table = json.loads(f.read_text(encoding="utf-8"))
                for key, entries in table.items():
                    self.assertEqual(key, build_ledger.normalize_name(key))
                    self.assertEqual(
                        build_ledger.shard_of(key),
                        sh,
                        f"{kind} key {key!r} placed in wrong bucket {sh}",
                    )
                    self.assertIsInstance(entries, list)
                    self.assertGreater(len(entries), 0)
                    for e in entries:
                        eid = e["id"]
                        if id_re is not None:
                            self.assertRegex(eid, id_re)
                        seen_ids.add(eid)

            self.assertEqual(len(seen_ids), meta["count"], f"{kind} index count mismatch")

    def test_insurer_entity_map_covers_all_30_meta_insurers(self):
        meta = json.loads((ROOT / "data" / "site" / "meta.json").read_text(encoding="utf-8"))
        meta_ids = {row["id"] for row in meta["insurers"]}
        self.assertEqual(len(meta_ids), 30)

        emap = json.loads((ROOT / "data" / "insurer_entity_map.json").read_text(encoding="utf-8"))
        self.assertEqual(emap["schema"], "insu.insurer_entity_map.v1")
        by_id = {row["insurer_id"]: row for row in emap["insurers"]}

        # Every one of the 30 insurers in meta.json must be mapped 1:1
        self.assertTrue(meta_ids.issubset(by_id.keys()), f"Missing insurers: {meta_ids - set(by_id.keys())}")

        for row in emap["insurers"]:
            self.assertRegex(row["dart_corp_code"], r"^\d{8}$")
            if row["stock_code"] is not None:
                self.assertRegex(row["stock_code"], r"^\d{6}$")
                self.assertRegex(row["asset_symbol"], r"^\d{6}\.(KS|KQ)$")
                self.assertEqual(row["stock_status"], "listed")
            else:
                self.assertIsNone(row["asset_symbol"])
                self.assertTrue(row.get("stock_note"), f"Missing stock_note for {row['name']}")
            if row["people_org_id"] is not None:
                self.assertRegex(row["people_org_id"], r"^org-[0-9a-f]{12}$")
            else:
                self.assertTrue(row.get("people_note"), f"Missing people_note for {row['name']}")

    def test_gap_queue_missing_file_skips_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            res = fill_gap_queue.process_gap_queue(
                root=ROOT,
                queue_url=None,
                queue_file=pathlib.Path(td) / "nonexistent.json",
                collect=False,
            )
            self.assertTrue(res["skipped"])

    def test_gap_queue_resolves_known_and_tracks_pending(self):
        with tempfile.TemporaryDirectory() as td:
            troot = pathlib.Path(td)
            # Symlink ledger dir to test read-only lookup while writing status to temp dir
            (troot / "ledger").symlink_to(ROOT / "ledger")
            qfile = troot / "insu.json"
            qfile.write_text(json.dumps({
                "schema": "lets.missing_queue.v1",
                "items": [
                    {"name": "삼성화재", "entity_kind": "insu_insurer", "owner": "insu", "source_service": "law", "count": 12},
                    {"name": "백내장 다초점", "entity_kind": "insu_scene", "owner": "insu", "source_service": "law", "count": 8},
                    {"name": "존재하지않는가상보험상품XYZ", "entity_kind": "insu_product", "owner": "insu", "source_service": "law", "count": 3},
                ],
            }, ensure_ascii=False), encoding="utf-8")

            res = fill_gap_queue.process_gap_queue(
                root=troot,
                queue_url=None,
                queue_file=qfile,
                collect=False,
            )
            self.assertFalse(res["skipped"])
            counts = res["report"]["counts"]
            self.assertEqual(counts["total_in_queue"], 3)
            self.assertEqual(counts["already_resolved"], 2)
            self.assertEqual(counts["pending"], 1)
            self.assertTrue((troot / "data" / "gap_fill_status.json").exists())


if __name__ == "__main__":
    unittest.main()

import copy
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))
import validate_missing_queue as validator  # noqa: E402


class MissingQueueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(validator.QUEUE.read_text(encoding="utf-8"))

    def test_committed_queue_conforms_to_contract(self):
        self.assertEqual(validator.validate(self.doc), [])

    def test_insurers_have_verified_dart_codes(self):
        expected = {
            "AIA생명": "01295517",
            "캐롯손해보험": "01393934",
            "악사손해보험": "00383198",
        }
        by_name = {item["name"]: item for item in self.doc["items"]}
        for name, code in expected.items():
            with self.subTest(name=name):
                item = by_name[name]
                self.assertEqual(item["entity_kind"], "org")
                self.assertEqual(item["owner"], "people")
                self.assertEqual(item["source_service"], "insu")
                self.assertEqual(item["ext"]["dart_corp_code"], code)
                self.assertEqual(item["id"], validator.item_id("insu", "org", name))

    def test_id_uses_normalized_name(self):
        self.assertEqual(
            validator.item_id("insu", "org", "  ＡＩＡ   생명  "),
            validator.item_id("insu", "org", "aia 생명"),
        )
        self.assertEqual(validator.item_id("music", "person", "홍난파"), "21fe4f4f7392")

    def test_invalid_and_duplicate_entries_are_rejected(self):
        doc = copy.deepcopy(self.doc)
        doc["items"].append(copy.deepcopy(doc["items"][0]))
        self.assertTrue(any("중복" in e for e in validator.validate(doc)))

        for change in (
            {"id": "000000000000"},
            {"status": "pending"},
            {"reason": "unknown"},
            {"source_service": "law"},
            {"count": 0},
            {"dart_corp_code": "01295517"},
            {"ext": {"dart_corp_code": "123"}},
            {"reason": "ambiguous", "status": "ambiguous"},
        ):
            with self.subTest(change=change):
                doc = copy.deepcopy(self.doc)
                doc["items"][0].update(change)
                self.assertTrue(validator.validate(doc))


if __name__ == "__main__":
    unittest.main()

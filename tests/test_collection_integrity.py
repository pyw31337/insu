import sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("scripts/insu", "scripts/insu/terms", "scripts"):
    sys.path.insert(0, str(ROOT / p))

import build_site_v3 as site
import fetch_docs
from daily_policy_collector import build_payload
from doc_row_check import row_problem
from index_repair import repair
from reextract_truncated import is_improved, targets
from robots_block import UA, is_blocked
from text_quality import is_truncated, text_problem


class RobotsTest(unittest.TestCase):
    def test_db_insurance_and_association_blocked(self):
        for u in ("https://www.idbins.com/cYakgwanDown.do?FilePath=a", "https://pub.insure.or.kr/FileDown.do?fileNo=1"):
            self.assertTrue(is_blocked(u))
        self.assertFalse(is_blocked("https://www.samsungfire.com/publication/pdf/a.pdf"))

    def test_collectors_do_not_pose_as_browser(self):
        self.assertNotIn("Mozilla", UA)
        self.assertEqual(fetch_docs.UA, UA)

    def test_candidates_have_no_blocked_host(self):
        rows = fetch_docs.build_candidates({}, "insurer-003")
        self.assertEqual([r for r in rows if "idbins.com" in r["url"]], [])


class QualityTest(unittest.TestCase):
    def test_truncated(self):
        self.assertTrue(is_truncated(150_000))
        self.assertFalse(is_truncated(150_001))
        self.assertGreater(fetch_docs.MAX_TEXT, 1_000_000)

    def test_problem(self):
        self.assertEqual(text_problem(" \n"), "empty")
        self.assertEqual(text_problem("\x00\x01ࣚ೧ܳੑ" * 100), "garbled")
        self.assertIsNone(text_problem("보험금을 지급하지 않는 사유 " * 30))
        self.assertIsNone(text_problem("The Company shall indemnify the Insured. " * 30))
        self.assertIsNone(text_problem("10,000 20,000 30.5% " * 30))

    def test_repair_insurer_and_flags(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "b.txt").write_text("", encoding="utf-8")
            rows = [{"sha256": "a", "source_url": "u1", "insurer_id": "x", "insurer": "X", "text_chars": 150_000},
                    {"sha256": "b", "source_url": "u2", "insurer_id": "y", "insurer": "Y", "text_chars": 150_000}]
            owners = {"u1": ("z", "Z")}
            repair(rows, owners, Path(t))
            self.assertEqual((rows[0]["insurer"], rows[0]["truncated"]), ("Z", True))
            self.assertEqual((rows[1]["text_quality"], rows[1]["low_value"], rows[1]["text_chars"]), ("empty", True, 0))
            self.assertIsNone(row_problem(rows[1]))
            self.assertFalse(repair(rows, owners, Path(t)))  # 멱등

    def test_truncated_flag_lifecycle(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "a.txt").write_text("보험금 지급 사유 " * 16_000, encoding="utf-8")
            row = {"sha256": "a", "text_chars": 150_000}
            repair([row], {}, Path(t)); repair([row], {}, Path(t))
            self.assertTrue(row["truncated"])            # 글자 수가 달라져도 유지
            row.update(reextracted_at="2026-12-23", text_chars=150_000, truncated=False)
            repair([row], {}, Path(t))
            self.assertFalse(row["truncated"])           # 재추출 뒤에는 되돌리지 않음

    def test_reextract_only_when_better(self):
        old = {"text_chars": 150_000}
        self.assertTrue(is_improved(old, "약관 " * 60_000))
        self.assertFalse(is_improved(old, "약관 " * 10))
        self.assertFalse(is_improved({"text_chars": 0, "text_quality": "empty"}, ""))
        rows = [{"format": "pdf", "truncated": True, "version_status": s, "doc_kind": "policy_terms"} for s in ("판매중지", "판매중")]
        self.assertEqual(targets(rows)[0]["version_status"], "판매중")


class SiteLinkTest(unittest.TestCase):
    def test_link_key(self):
        self.assertEqual(site.link_key("(무)엔젤안심보험(상해보장형,표준형)", "동양생명"), site.link_key("무배당엔젤안심보험", "동양생명"))
        self.assertEqual(site.link_key("생명 e연금보험 무배당", "한화생명"), site.link_key("한화생명 e연금보험 무배당", "한화생명"))

    def test_incompatible_types_not_linked(self):
        self.assertFalse(site.compatible("e암보험(비갱신형)", "e암보험(갱신형)"))
        self.assertFalse(site.compatible("건강보험(간편심사형)", "건강보험(일반심사형)"))
        self.assertTrue(site.compatible("e암보험(비갱신형)", "e암보험"))

    def test_other_edition_not_linked(self):
        self.assertNotEqual(site.link_key("(무)교보암보험(갱신형)Ⅱ"), site.link_key("(무)교보암보험(갱신형)Ⅲ"))
        self.assertFalse(site.compatible("여성건강종신보험 [2409](무배당)", "여성건강종신보험 [2405](무배당)"))
        self.assertFalse(site.compatible("교보암보험 [D2408](무배당)", "(무)교보암보험"))
        self.assertTrue(site.compatible("간편건강보험(26.05)", "간편건강보험(2605)"))

    def test_post_documents_are_distinct(self):
        self.assertNotEqual(site.doc_id({"u": "a", "f": {"id": 1}}), site.doc_id({"u": "a", "f": {"id": 2}}))


class CuratedTest(unittest.TestCase):
    def test_curated_is_labelled_and_stable(self):
        a, b = build_payload(10), build_payload(10)
        self.assertEqual(a, b)
        self.assertEqual(a["status"], "CURATED")
        self.assertNotIn("서울중앙지법 2021나55432", str(a))


if __name__ == "__main__":
    unittest.main()

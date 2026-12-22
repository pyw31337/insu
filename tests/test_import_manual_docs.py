import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "insu"))
from import_manual_docs import find_product, kind_of  # noqa: E402

P = [{"n": n} for n in ("주택화재보험", "훼밀리주택화재보험", "국내여행보험", "국내여행보험Ⅱ",
                        "무배당 메리츠 암보험(세만기형)2610(일반심사형)", "무배당 메리츠 암보험(세만기형)2610(맞춤간편심사형)")]


def name(file, text):
    p, _ = find_product(file, text, P)
    return p and p["n"]


class ImportManual(unittest.TestCase):
    def test_file_name(self):
        self.assertEqual(name("주택화재보험요약서 (1).pdf", "메리츠화재 주택화재보험 상품요약서"), "주택화재보험")
        mac = unicodedata.normalize("NFD", "국내여행보험Ⅱ요약서.pdf")
        self.assertEqual(name(mac, "메리츠화재 국내여행보험Ⅱ 상품요약서"), "국내여행보험Ⅱ")
        self.assertEqual(kind_of(mac, ""), "product_summary")

    def test_wrong_file_name_is_refused(self):
        self.assertIsNone(name("주택화재보험요약서.pdf", "메리츠화재 운전자보험 상품요약서"))

    def test_variants(self):
        t = "무배당 메리츠 암보험(세만기형)2610 상품요약서"
        self.assertEqual(name("무배당 메리츠 암보험(세만기형)2610(일반심사형)요약서.pdf", t), P[4]["n"])
        self.assertIsNone(name("download.pdf", t))

    def test_body(self):
        self.assertEqual(name("download.pdf", "훼밀리주택화재보험 상품요약서"), "훼밀리주택화재보험")
        self.assertIsNone(name("download.pdf", "국내여행보험 안내 자동차"[:3]))


if __name__ == "__main__":
    unittest.main()

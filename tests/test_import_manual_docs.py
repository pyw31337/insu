import sys
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "insu"))
import import_manual_docs as mod  # noqa: E402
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

    def test_company_name_missing(self):
        """회사명이 없는 요약서는 같은 상품 약관이 그 회사 것으로 확인됐을 때만 받는다"""
        ps = [{"n": "주택화재보험", "k": "a", "i": "insurer-005", "in": "메리츠화재"}]
        with mock.patch.object(mod, "extract_pdf_text", return_value=("주택화재보험 상품요약서 보험\x01금 " + "보험금을 지급합니다. " * 60, "t")):
            got = lambda v: mod.read("주택화재보험요약서.pdf", b"%PDF-1", "메리츠화재", ps, frozenset(v))  # noqa: E731
            self.assertIsNone(got([])[0])
            self.assertIsNone(got(["b"])[0])
            row, text, _ = got(["a"])
            self.assertEqual(row["product_name"], "주택화재보험")
            self.assertNotIn("\x01", text)


if __name__ == "__main__":
    unittest.main()

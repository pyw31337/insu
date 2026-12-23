import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))

import fire_topics  # noqa: E402
import product_summary as ps  # noqa: E402


class TestSummaryExtractionFixes(unittest.TestCase):
    def test_elig_demotes_footnote_and_does_not_split_on_boda(self):
        doc = {
            "kind": "상품요약서",
            "blocks": [
                {"t": "h", "text": "가. 가입자격제한"},
                {
                    "t": "p",
                    "text": (
                        "주) 공인기관의 구조해석 결과 강도가 규격온실과 같거나 규격온실보다 "
                        "큰 것으로 인증된 온실은 제외하지 않음."
                    ),
                },
                {
                    "t": "p",
                    "text": (
                        "A) 주택이라 하여도 건축물관리대장에 등재되지 않거나 빈집은 제외되며, "
                        "비규격 온실은 풍수해·지진재해보험 가입 대상이 아닙니다."
                    ),
                },
            ],
        }
        res = ps.summarize(doc)
        self.assertTrue(res["elig"])
        self.assertFalse(res["elig"][0].startswith("주)"))
        self.assertTrue(any("풍수해·지진재해보험" in x for x in res["elig"]))

    def test_benefits_skip_bare_article_headings(self):
        doc = {
            "kind": "상품요약서",
            "blocks": [
                {"t": "h", "text": "2. 보험금 지급사유, 지급금액 및 지급제한사항"},
                {"t": "h", "text": "나. 지급보험금 산정방식"},
                {"t": "h", "text": "제3조(보험금 등의 지급한도)"},
                {"t": "h", "text": "제1조(지급보험금의 계산)"},
            ],
        }
        res = ps.summarize(doc)
        self.assertEqual(res["benefits"], [])

    def test_fire_topics_scan_snaps_to_sentence_boundaries(self):
        sample = (
            "1) 이 상품의 보험기간은 통상 1년이며 소멸성 순수보장형 보험이므로 만기 시 환급금이 없습니다. "
            "2) 행정안전부 및 지방자치단체가 보험료의 일부를 지원합니다. "
            "2. 보험금 지급사유, 지급금액 및 지급제한사항 가. 보장의 종류 및 보험금 지급 사유"
        )
        got = fire_topics.scan(sample, fire_topics.FACTS)
        self.assertIn("gov", got)
        self.assertFalse(got["gov"].startswith("습니다"))
        self.assertIn("행정안전부 및 지방자치단체가 보험료의 일부를 지원합니다.", got["gov"])
        self.assertNotIn("가. 보장의 종류", got["gov"])
        self.assertEqual(
            got["norefund"],
            "1) 이 상품의 보험기간은 통상 1년이며 소멸성 순수보장형 보험이므로 만기 시 환급금이 없습니다.",
        )


if __name__ == "__main__":
    unittest.main()

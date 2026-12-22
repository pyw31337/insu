"""상품 특징·비교 — 면책 조항과 안내 문장을 보장으로 읽지 않는지"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))
from build_product_compare import base_name, coverage_names, fire_kind, other_kind  # noqa: E402
from fire_topics import FACTS, scan  # noqa: E402
from product_summary import RENEW_RE  # noqa: E402


class FireTopics(unittest.TestCase):
    def test_exclusion_is_not_coverage(self):
        t = ("※ 보상하지 않는 손해\n풍수해 또는 지진재해로 생긴 화재, 폭발 손해. 단, 지진재해로 인해 발생\n한 화재손해는 보상\n"
             "풍수해가 발생했을 때 생긴 도난 또는 분실로 생긴 손해\n빈집(의식주에 필요한 가재도구와 각종 집기 등이 없는 상태)")
        self.assertEqual(set(scan(t)) & {"fire", "theft", "goods"}, set())

    def test_coverage_with_quote(self):
        t = "화재(벼락포함), 폭발, 파열로 인한 손해\n급배수설비누출손해 특별약관\n강도, 절도로 인한 도난, 훼손"
        hit = scan(t)
        self.assertTrue({"fire", "leak", "theft"} <= set(hit))
        for q in hit.values():
            self.assertIn(re.sub(r"\s", "", q), re.sub(r"\s", "", t))

    def test_facts(self):
        self.assertIn("gov", scan("행정안전부 및 지방자치단체가 보험료의 일부를 지원합니다.", FACTS))
        self.assertNotIn("gov", scan("농작물재해보험에 가입한 대상물에 대하여는 정부가 지원하지 아니합니다.", FACTS))


class CoverageNames(unittest.TestCase):
    def test_names(self):
        hit = coverage_names("뇌혈관질환진단비\n가족 일상생활중 배상책임Ⅲ\n암진단비(유사암제외)")
        self.assertTrue({"brain_dx", "liability_daily", "cancer_general"} <= set(hit))

    def test_sentences_are_skipped(self):
        t = ("타인의 사망보장시 피보험자의 서면동의관련 사항\n사망보험금은 누가 수령할 수 있습니까?\n"
             "법률상의 배상책임\n실손형 담보는 2개이상의 계약")
        self.assertEqual(coverage_names(t), {})


class Names(unittest.TestCase):
    def test_same_policy(self):
        a = base_name("주택∙온실 풍수해·지진재해보험(Ⅰ)")
        self.assertEqual(a, base_name("주택ㆍ온실 풍수해·지진재해보험（I）(구 주택ㆍ온실 풍수해보험（I）)"))
        self.assertEqual(a, base_name("주택·온실 풍수해·지진재해보험(Ⅰ)(舊 주택·온실 풍수해보험(Ⅰ))"))
        self.assertNotEqual(a, base_name("실손·비례보상 주택 풍수해·지진재해보험(Ⅲ)"))

    def test_kinds_have_guides(self):
        g = json.loads((ROOT / "data/insu/product_guides.json").read_text(encoding="utf-8"))["guides"]
        for n in ("도난보험", "전기차화재안심보험", "주택화재보험", "무배당 재물보험", "주택 풍수해보험"):
            self.assertIn(fire_kind(n), g)
        self.assertEqual(other_kind({"n": "하나 휴대폰보험(Ⅰ)"}), "device")

    def test_not_auto_renewed(self):
        self.assertIsNone(RENEW_RE.search("보험기간이 경과한 후 자동갱신되지 않으므로"))
        self.assertIsNotNone(RENEW_RE.search("보험기간 종료 시 자동갱신"))


if __name__ == "__main__":
    unittest.main()

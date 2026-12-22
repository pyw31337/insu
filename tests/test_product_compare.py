"""상품 특징·비교 — 면책 조항과 안내 문장을 보장으로 읽지 않는지"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))
from build_product_compare import base_name, coverage_names, fire_kind, other_kind  # noqa: E402
import price_facts  # noqa: E402
from build_product_compare import amounts  # noqa: E402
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


HEAD = "2. 해약환급금 예시\n(기준 : 주계약 가입금액 1억원, 40세, 20년납, 월납, 단위 : 원)\n경과기간\n남자 여자\n납입보험료 해약환급금 환급률 납입보험료 해약환급금 환급률\n"


class Price(unittest.TestCase):
    def test_monthly_premium(self):
        t = HEAD + ("3개월 837,000 0 0.0% 780,000 0 0.0%\n6개월 1,674,000 0 0.0% 1,560,000 0 0.0%\n"
                    "1년 3,348,000 0 0.0% 3,120,000 0 0.0%\n10년 33,480,000 100 78.0% 31,200,000 10 77.0%\n")
        p = price_facts.read(t, "종신보험")["prem"]
        self.assertEqual((p["m"], p["f"], p["r10"]), (279000, 260000, 78.0))
        self.assertIn("가입금액 1억원", p["basis"])

    def test_other_type_is_not_borrowed(self):
        rows = "3개월 1,458,000 0 0.0% 1,092,000 0 0.0%\n6개월 2,916,000 0 0.0% 2,184,000 0 0.0%\n1년 5,832,000 0 0.0% 4,368,000 0 0.0%\n"
        t = HEAD.replace("경과기간\n", "■ 1종(간편심사형)\n경과기간\n") + rows
        self.assertIn("prem", price_facts.read(t, "종신보험(간편심사형)"))
        self.assertNotIn("prem", price_facts.read(t, "종신보험[일반심사형]"))
        self.assertNotIn("prem", price_facts.read(t, "종신보험 2종"))

    def test_unit(self):
        t = HEAD.replace("단위 : 원", "단위 : 천원") + "3개월 366 0 0.0% 300 0 0.0%\n6개월 732 0 0.0% 600 0 0.0%\n1년 1,464 0 0.0% 1,200 0 0.0%\n"
        self.assertEqual(price_facts.read(t, "종신보험")["prem"]["m"], 122000)

    def test_single_payment_is_not_monthly(self):
        t = HEAD + "3개월 50,000,000 49,484,141 98.9%\n6개월 50,000,000 49,897,711 99.7%\n1년 50,000,000 50,738,328 101.4%\n"
        self.assertNotIn("prem", price_facts.read(t, "연금보험"))

    def test_price_index(self):
        t = ("보험가격지수란?\n참조순보험료 총액과 평균사업비 총액으로 나눈 비율 반영하여 계산(역산)한 값\n(기준 : 40세)\n남자 여자\n"
             "1종(간편심사형) 종신 20년 178.7% 191.6% 10,000\n2종(일반심사형) 종신 20년 113.8% 115.6% 10,000\n계약자 배당에 관한 사항")
        self.assertEqual(price_facts.read(t, "종신보험(일반심사형)")["idx"], {"m": [113.8, 113.8], "f": [115.6, 115.6]})
        self.assertEqual(price_facts.read(t, "종신보험")["idx"]["m"], [113.8, 178.7])
        only_easy = t.replace("2종(일반심사형) 종신 20년 113.8% 115.6% 10,000\n", "")
        self.assertNotIn("idx", price_facts.read(only_easy, "종신보험(일반심사형)"))

    def test_package_needs_checksum_and_amounts(self):
        ok = "가입기준 : 남자 40세, 20년만기, 월납 14,327원 납입시\n기본계약 : 상해 후유장해 10,000만원\n경과기간\n1년도 171,924원 0원 0.0%"
        self.assertEqual(price_facts.read(ok, "상해보험")["prem"]["m"], 14327)
        self.assertNotIn("prem", price_facts.read(ok.replace("171,924", "171,925"), "상해보험"))

    def test_same_basis(self):
        k = price_facts.basis_key
        self.assertEqual(k("가입금액 1억원, 40세, 20년납, 월납"), k("주계약 보험가입금액 10,000만원, 40 세 가입, 20 년납, 월납"))
        self.assertIsNone(k("주계약 1억원, 추가보장특약 8,000만원, 40세, 20년납"))

    def test_amount_is_single(self):
        v = {"won": 10000000, "unit": "total", "name": "뇌출혈 진단보험금"}
        self.assertEqual(amounts({"c": "x", "cov": {"brain_dx": v | {"raw": "1 000만원"}}}), {"brain_dx": ["1,000만원", "뇌출혈 진단보험금"]})
        self.assertEqual(amounts({"c": "x", "cov": {"brain_dx": v | {"raw": "100만원 10만원"}}}), {})
        self.assertEqual(amounts({"c": "x", "cov": {"death_injury": {"won": 5000000, "raw": "500만원", "name": "무배당 재해사망특약"}}}), {})


if __name__ == "__main__":
    unittest.main()

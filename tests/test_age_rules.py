import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts/insu"), str(ROOT / "scripts/qa")]
from age_rules import NOTE_PENSION, main_age  # noqa: E402
from extract_specs import renew_from_name  # noqa: E402
from measure_accuracy import judge_age  # noqa: E402


class AgeRules(unittest.TestCase):
    def age(self, text, name=""):
        return main_age(text, name)[0]

    def test_renewal_rows_are_ignored(self):
        t = "가입나이 보험기간 가입나이 최초계약 10년만기 만15세 ~ 65세 갱신계약 10년만기 25세 ~ 90세 100세만기 91세 ~ 99세 라. 가입한도"
        self.assertEqual(self.age(t), [15, 65])

    def test_pension_start_age_is_not_entry_age(self):
        t = "피보험자 가입나이 0세~(A-보험료 납입기간-최소거치기간)세 피보험자 연금개시나이(A) 45세~85세 보험료 납입주기"
        self.assertEqual(main_age(t)[:2], ([0, 0], NOTE_PENSION))

    def test_underwriting_type_from_name(self):
        t = "가입나이 1형 (일반심사형) 10년납 만15세 ~ 65세 만15세 ~ 70세 2형 (간편심사형) 10년납 30세 ~ 60세 30세 ~ 65세 다. 가입한도"
        self.assertEqual(self.age(t, "종신보험_일반심사형"), [15, 70])
        self.assertEqual(self.age(t, "종신보험(간편심사형)"), [30, 65])

    def test_lowest_highest_wording(self):
        t = "가입나이 - 가입최저나이 : 만15세 - 가입최고나이 : 구분 남자 여자 5년납 80세 80세 20년납 76세 80세 마. 가입한도"
        self.assertEqual(self.age(t), [15, 80])

    def test_driver_age_rider_is_not_entry_age(self):
        self.assertIsNone(self.age("특약의 종류 운전자연령 만 21세 이상 한정운전 특별약관 운전자연령 만 26세 이상 한정운전 특별약관"))

    def test_renew_from_name(self):
        self.assertEqual(renew_from_name("암보험(비갱신형)"), "비갱신형")
        self.assertEqual(renew_from_name("암보험(갱신형)"), "갱신형")
        self.assertEqual(renew_from_name("암보험(갱신형,비갱신형)"), "")

    def test_judge(self):
        g = {"age": "range", "accept": [[15, 70]]}
        self.assertEqual([judge_age(g, a, "") for a in ([15, 70], [15, 60], [])], ["맞음", "틀림", "빈칸"])


class PolicyClauses(unittest.TestCase):
    """약관 인용은 링크가 있는 문서를 가리켜야 하고, 원문이 있으면 글자 그대로여야 한다."""

    def test_quotes(self):
        d = json.loads((ROOT / "data/site/policy_clauses.json").read_text())
        norm = lambda s: "".join(s.split()).replace("\x00", "")
        index = {x["sha256"][:10]: x["sha256"] for x in json.loads((ROOT / "data/insu_document_index.json").read_text())["documents"] if x.get("sha256")}
        cache, checked = {}, 0
        for gens in d["rules"].values():
            for ins in gens.values():
                for rows in ins.values():
                    for r in rows:
                        self.assertIn(r["d"], d["docs"])
                        self.assertTrue(d["docs"][r["d"]]["u"].startswith("http"))
                        f = ROOT / "data/insu/document_text" / f"{index.get(r['d'], '')}.txt"
                        if f.is_file():
                            if f not in cache:
                                cache[f] = norm(f.read_text(errors="ignore"))
                            self.assertIn(norm(r["q"]).strip("…"), cache[f])
                            checked += 1
        if not checked:
            self.skipTest("원문 텍스트가 없는 환경")


if __name__ == "__main__":
    unittest.main()

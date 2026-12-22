import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "insu"))
import evidence  # noqa: E402
from price_facts import age_tables  # noqa: E402
from pros_cons import points  # noqa: E402

TABLE = """기준 : 종신보장, 20년납, 월납, 가입금액 1억원
(단위 : 원)
나이 남자 여자
30세 100,000 90,000
40세 130,000 110,000
50세 180,000 150,000
"""


def peer(k, m, idx=None, age=None):
    return {"k": k, "in": k, "n": "종신보험", "price": {"prem": {"m": m}, **({"idx": {"m": idx}} if idx else {})}, "age": age}


class AgeTables(unittest.TestCase):
    def test_reads_rows(self):
        t = age_tables(TABLE, "종신보험")
        self.assertEqual(t[0]["rows"], [[30, 100000, 90000], [40, 130000, 110000], [50, 180000, 150000]])
        self.assertIn("20년납", t[0]["basis"])

    def test_falling_price_is_refused(self):
        self.assertEqual(age_tables(TABLE.replace("180,000", "80,000"), "종신보험"), [])

    def test_no_basis_is_refused(self):
        self.assertEqual(age_tables(TABLE.split("\n", 1)[1], "종신보험"), [])


class Points(unittest.TestCase):
    def test_no_data_no_claim(self):
        self.assertEqual(points({"n": "보험", "in": "A"}, [], [], {}, [], [], []), ([], []))

    def test_price_needs_same_basis(self):
        me = peer("A", 100)
        self.assertEqual(points(me, [peer("B", 200)], [], {}, [], [], []), ([], []))
        good, bad = points(me, [peer("B", 200)], [], {}, [], [], ["B"])
        self.assertEqual((good[0][0], bad), ("같은 조건에서 보험료가 가장 쌈", []))

    def test_easy_product_not_called_expensive(self):
        me = {**peer("A", 0, [130, 140]), "n": "간편종신보험"}
        self.assertEqual(points(me, [], ["간편심사"], {}, [], [], [])[1][0][0], "일반심사형보다 비쌈")

    def test_extreme_needs_two_peers(self):
        me = {**peer("A", 0), "age": [15, 80]}
        self.assertEqual(points(me, [peer("B", 0, age=[15, 70])], [], {}, [], [], [])[0], [])
        self.assertTrue(points(me, [peer("B", 0, age=[15, 70]), peer("C", 0, age=[15, 65])], [], {}, [], [], [])[0])


class Evidence(unittest.TestCase):
    def test_quote_must_exist(self):
        s = evidence.squeeze("보험금\x01 800 만원")
        self.assertTrue(evidence.quoted("보험금 800만원", s))
        self.assertFalse(evidence.quoted("보험금 900만원", s))
        self.assertFalse(evidence.quoted("", s))
        self.assertFalse(evidence.quoted("약관:보험금 800만원", s))       # 약관이 없으면 요약서로 대신하지 않는다


class BrandRule(unittest.TestCase):
    """보험사명은 언제나 심볼과 함께 — 화면 코드가 이름만 따로 찍으면 실패한다."""

    def test_insurer_name_goes_through_brand(self):
        bare = re.compile(r">\s*\$\{esc\((?:\w+\.)*(?:insurer|insurer_name|in)\)\}")
        pages = [*(ROOT / "js").glob("*.js"), *ROOT.glob("*.html")]
        for f in pages:
            t = f.read_text(encoding="utf-8")
            near = lambda i: "\n".join(t[:i].split("\n")[-7:])  # noqa: E731  바로 앞에 로고를 그렸으면 통과
            found = [m.group(0) for m in bare.finditer(t) if not re.search(r"logoHTML|logoHtml|<option|\blogo\b", near(m.start()))]
            self.assertEqual(found, [], f)


if __name__ == "__main__":
    unittest.main()

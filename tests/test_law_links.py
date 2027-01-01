"""렛츠인슈 → 렛츠로(law) 판례·법안 딥링크 회귀 테스트.

- data/law_entity_links.json(검증 지도)은 렛츠인슈가 가진 법제처 precSeq·의안번호 중
  렛츠로 원장에 실제로 있는 것만 담는다.
- 교차 링크(law_crosslinks)의 판례·법안 목록은 최신 40건 창이라 지도를 만든 뒤에도 새 항목이 들어오며
  옛 항목이 창 밖으로 밀려난다. 그래서 지도 무결성 검사는 현재 창과 지도 생성 시점의 스냅샷
  (tests/fixtures/law_links_source_snapshot.json)의 합집합을 본다.
- data.js 의 law_url 은 지도에 있는 항목에만 붙고, 공식 원문 링크(law.go.kr / likms)는 그대로 남는다.
"""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "insu"))
from law_links import (  # noqa: E402
    LAW_BASE, SCHEMA, LawLinks, bill_url, load_map, norm_case_no, precedent_url, seq_from_official_url,
)

LAW_PREC_RE = re.compile(r"^https://pyw31337\.github\.io/law/cases\.html\?t=prec&id=\d+&y=\d{4}$")
LAW_BILL_RE = re.compile(r"^https://pyw31337\.github\.io/law/bills\.html\?no=\d+$")


def load_json(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


def load_insu_data():
    with open(os.path.join(ROOT, "data.js"), encoding="utf-8") as f:
        s = f.read()
    head = "window.INSU = "
    mid = ";\nwindow.INSU.v3 = "
    a = s.index(head) + len(head)
    b = s.index(mid)
    base = json.loads(s[a:b])
    v3 = json.loads(s[b + len(mid):].rstrip().rstrip(";"))
    return base, v3


def walk_law_urls(obj):
    if isinstance(obj, dict):
        if "law_url" in obj:
            yield obj["law_url"]
        for v in obj.values():
            yield from walk_law_urls(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_law_urls(v)


class TestLawLinkMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.map = load_map(ROOT)
        cls.links = LawLinks(cls.map)
        cls.base, cls.v3 = load_insu_data()

    def test_schema_and_counts(self):
        self.assertEqual(self.map.get("schema"), SCHEMA)
        c = self.map["counts"]
        self.assertEqual(c["precedents_linked"], len(self.map["precedents"]))
        self.assertEqual(c["bills_linked"], len(self.map["bills"]))
        self.assertGreater(c["precedents_linked"], 0)
        self.assertEqual(self.map["url_templates"]["precedent"], LAW_BASE + "cases.html?t=prec&id={id}&y={y}")
        self.assertEqual(self.map["url_templates"]["bill"], LAW_BASE + "bills.html?no={id}")

    def test_map_entries_exist_in_insu_sources(self):
        live = load_json("data", "insu_live_intel.json")
        lc = live["law_crosslinks"]
        snapshot = load_json("tests", "fixtures", "law_links_source_snapshot.json")
        seqs = {str(p["source_id"]) for p in lc["precedents"]}
        seqs |= {seq_from_official_url(p.get("url")) for p in load_json("data", "vendor", "insurance_disputes_db.json")["cases"]
                 if p.get("source") == "court"}
        seqs |= {seq_from_official_url(p.get("url")) for s in load_json("data", "claim_examination_matrix.json")["claim_scenarios"]
                 for p in s.get("evidence", {}).get("precedents", [])}
        # 최신 40건 창에서 밀려난 항목은 지도 생성 시점 스냅샷으로 확인한다
        seqs |= set(snapshot["precedents"])
        bill_nos = {str(b["bill_no"]) for b in lc["bills"]} | set(snapshot["bills"])
        current_prec_cases = {str(p["source_id"]): p.get("case_number") for p in lc["precedents"]}
        current_bills = {str(b["bill_no"]): b.get("bill_name") for b in lc["bills"]}
        for seq, rec in self.map["precedents"].items():
            self.assertIn(seq, seqs)
            self.assertRegex(rec["y"], r"^\d{4}$")
            self.assertTrue(rec["case_no"])
            if seq in current_prec_cases:
                self.assertEqual(norm_case_no(rec["case_no"]), norm_case_no(current_prec_cases[seq]))
            if seq in snapshot["precedents"]:
                self.assertEqual(norm_case_no(rec["case_no"]), norm_case_no(snapshot["precedents"][seq]))
        for no, rec in self.map["bills"].items():
            self.assertIn(no, bill_nos)
            self.assertTrue(rec["name"])
            if no in current_bills:
                self.assertEqual(rec["name"], current_bills[no])
            if no in snapshot["bills"]:
                self.assertEqual(rec["name"], snapshot["bills"][no])

    def test_precedent_lookup_and_guards(self):
        url = self.links.precedent_url(seq="605061")
        self.assertEqual(url, "https://pyw31337.github.io/law/cases.html?t=prec&id=605061&y=2025")
        # 합병 사건번호("2021다201085, 201092")는 첫 사건번호로 찾는다
        self.assertEqual(
            self.links.precedent_url(case_no="2021다201085, 201092"),
            "https://pyw31337.github.io/law/cases.html?t=prec&id=227257&y=2022",
        )
        # 공식 원문 URL 에서도 seq 를 읽는다
        self.assertEqual(
            self.links.precedent_url(url="https://www.law.go.kr/LSW/precInfoP.do?precSeq=609435"),
            precedent_url("609435", self.map["precedents"]["609435"]["y"]),
        )
        # 사건번호가 다른데 seq 로 잘못 찾아오는 일은 없다
        self.assertIsNone(self.links.precedent_url(seq="605061", case_no="2099다999999"))
        # 지도에 없는 판례는 링크를 만들지 않는다
        self.assertIsNone(self.links.precedent_url(seq="999999999", case_no="2099다999999"))
        self.assertEqual(norm_case_no(" 2021다201085 , 201092 "), "2021다201085")

    def test_bill_lookup_and_guards(self):
        rec = next(iter(self.map["bills"].items()))
        no, meta = rec
        self.assertEqual(self.links.bill_url(no, meta["name"]), bill_url(no))
        self.assertIsNone(self.links.bill_url(no, meta["name"] + " (다른 이름)"))
        self.assertIsNone(self.links.bill_url("9999999"))  # 렛츠로 원장에 없는 의안번호
        self.assertRegex(bill_url(no), LAW_BILL_RE)

    def test_data_js_law_urls(self):
        precs = self.base["live"]["precs"]
        bills = self.base["live"]["billsList"]
        self.assertEqual(len(precs), self.base["live"]["precedents"])
        self.assertEqual(len(bills), self.base["live"]["bills"])
        expected_prec = {str(p["seq"]) for p in precs if str(p["seq"]) in self.map["precedents"]}
        linked_prec = {str(p["seq"]) for p in precs if p.get("law_url")}
        self.assertEqual(linked_prec, expected_prec)
        for p in precs:
            # 공식 원문(법제처) 링크는 언제나 유지
            self.assertTrue(p["url"].startswith("https://www.law.go.kr/"))
            if p.get("law_url"):
                self.assertEqual(p["law_url"], precedent_url(p["seq"], self.map["precedents"][str(p["seq"])]["y"]))
        expected_bills = {str(b["bill_no"]) for b in bills if str(b["bill_no"]) in self.map["bills"]}
        linked_bills = {str(b["bill_no"]) for b in bills if b.get("law_url")}
        self.assertEqual(linked_bills, expected_bills)
        for b in bills:
            self.assertTrue(b["link"].startswith("https://likms.assembly.go.kr/"))
            if b.get("law_url"):
                self.assertEqual(b["law_url"], bill_url(b["bill_no"]))

    def test_stories_highlights_scenarios_and_product_cases(self):
        stories = self.base["disputes"]["stories"]
        self.assertTrue(stories)
        for s in stories:
            self.assertIn("law_url", s)
            self.assertTrue(s.get("url", "").startswith("https://www.law.go.kr/"))
        for h in self.base["disputes"]["courtHighlights"]:
            self.assertRegex(h.get("law_url", ""), LAW_PREC_RE)
        scen = [p for sc in self.base["scenarios"] for p in sc.get("precedents") or []]
        self.assertTrue(scen)
        for p in scen:
            self.assertRegex(p.get("law_url", ""), LAW_PREC_RE)
        court_refs = [c for d in self.v3["details"].values() for c in d.get("cases", []) if c.get("kind") == "판례"]
        self.assertTrue(court_refs)
        for c in court_refs:
            self.assertRegex(c.get("law_url", ""), LAW_PREC_RE)

    def test_every_law_url_is_canonical(self):
        urls = list(walk_law_urls(self.base)) + list(walk_law_urls(self.v3))
        self.assertTrue(urls)
        for u in urls:
            self.assertTrue(LAW_PREC_RE.match(u) or LAW_BILL_RE.match(u), u)


if __name__ == "__main__":
    unittest.main()

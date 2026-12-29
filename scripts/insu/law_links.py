#!/usr/bin/env python3
"""렛츠인슈 → 렛츠로(law) 판례·법안 내부 딥링크 규칙.

캐노니컬 URL 템플릿(렛츠 공용 엔티티 레지스트리와 동일):
  판례  https://pyw31337.github.io/law/cases.html?t=prec&id=<precSeq>&y=<결정연도>
  법안  https://pyw31337.github.io/law/bills.html?no=<의안번호>

어떤 판례·법안에 내부 링크를 붙일지는 data/law_entity_links.json(검증 지도)이 정한다.
지도는 scripts/insu/build_law_links.py 가 렛츠로 원장(archive/type/prec, data/laws)과
사건번호·의안번호까지 대조해 만든다 — 렛츠로에 없는 항목은 외부 원문 링크만 남긴다.
"""
import json
import os
import re

LAW_BASE = "https://pyw31337.github.io/law/"
MAP_REL = os.path.join("data", "law_entity_links.json")
SCHEMA = "insu.law_entity_links.v1"


def norm_case_no(case_no):
    """'2021다201085, 201092' → '2021다201085' (합병 사건번호의 첫 사건번호, 공백 제거)."""
    return re.sub(r"\s+", "", str(case_no or "").split(",")[0])


def seq_from_official_url(url):
    m = re.search(r"precSeq=(\d+)", str(url or ""))
    return m.group(1) if m else None


def precedent_url(seq, year):
    return "%scases.html?t=prec&id=%s&y=%s" % (LAW_BASE, seq, year)


def bill_url(bill_no):
    return "%sbills.html?no=%s" % (LAW_BASE, bill_no)


def load_map(root):
    path = os.path.join(root, MAP_REL)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class LawLinks:
    """검증 지도에서 캐노니컬 렛츠로 URL 을 만든다. 지도에 없으면 None."""

    def __init__(self, mapping=None):
        mapping = mapping or {}
        self.precedents = mapping.get("precedents") or {}
        self.bills = mapping.get("bills") or {}
        self.by_case = {}
        for seq, rec in self.precedents.items():
            key = norm_case_no(rec.get("case_no"))
            if key:
                self.by_case.setdefault(key, (str(seq), rec))

    @classmethod
    def load(cls, root):
        return cls(load_map(root))

    def precedent_url(self, seq=None, case_no=None, url=None):
        """판례 딥링크. seq(법제처 precSeq)·공식 URL·사건번호 중 아는 것으로 찾는다.
        seq 와 case_no 가 둘 다 있으면 사건번호가 같을 때만 링크한다(다른 판례에 붙지 않게)."""
        seq = str(seq) if seq not in (None, "") else seq_from_official_url(url)
        rec = self.precedents.get(seq) if seq else None
        if rec and case_no and norm_case_no(case_no) != norm_case_no(rec.get("case_no")):
            rec = None
        if rec is None and case_no:
            hit = self.by_case.get(norm_case_no(case_no))
            if hit:
                seq, rec = hit
        if not rec or not rec.get("y"):
            return None
        return precedent_url(seq, rec["y"])

    def bill_url(self, bill_no, name=None):
        """법안 딥링크. 의안번호가 지도에 있고 이름이 같을 때만."""
        rec = self.bills.get(str(bill_no))
        if not rec:
            return None
        if name and rec.get("name") and rec["name"] != name:
            return None
        return bill_url(bill_no)

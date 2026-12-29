#!/usr/bin/env python3
"""data/law_entity_links.json — 렛츠인슈 판례·법안 ↔ 렛츠로 원장 검증 지도 생성.

렛츠인슈가 들고 있는 공식 원문 링크(law.go.kr precSeq, 의안번호)가 렛츠로(law) 원장에
실제로 있는지 사건번호·의안번호까지 대조한 뒤, 있는 것만 캐노니컬 렛츠로 링크용 지도로
남긴다. 렛츠로 원장에 아직 없는 항목은 지도에 넣지 않는다(= 외부 원문 링크만 유지).

기본은 렛츠로 라이브(GitHub Pages) 원장을 읽는다(배포되는 원장 그대로). 로컬 체크아웃으로
검증하려면 --law-dir ../law 를 준다.

원자료:
  data/insu_live_intel.json              대법원 판례·국회 법안 교차 링크(외부 원문)
  data/vendor/insurance_disputes_db.json  판례·분쟁 403건(법원 판례 244건에 precSeq)
  data/claim_examination_matrix.json     청구 시나리오 16건의 근거 판례
  <law>/data/archive/type/prec/<연도>.json  렛츠로 판례 아카이브(seq→연도·사건번호)
  <law>/data/laws/p<대수>.json             렛츠로 법안 원장(bills.html 이 여는 행)

사용:
  python3 scripts/insu/build_law_links.py
  python3 scripts/insu/build_law_links.py --law-dir ../law
  python3 scripts/insu/build_law_links.py --check   # 기존 지도와 같은지만 확인
"""
import argparse
import datetime
import glob
import json
import os
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_links import (  # noqa: E402
    LAW_BASE, MAP_REL, SCHEMA, norm_case_no, seq_from_official_url,
)

KST = datetime.timezone(datetime.timedelta(hours=9))
LAW_LIVE = "https://pyw31337.github.io/law/"


def rj(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "letsinsu-law-links/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


class LawSource:
    """렛츠로 원장 읽기 — 라이브 URL(--law-base) 또는 로컬 체크아웃(--law-dir)."""

    def __init__(self, law_base=None, law_dir=None):
        self.base = (law_base or LAW_LIVE).rstrip("/") + "/"
        self.dir = os.path.abspath(law_dir) if law_dir else None
        self.files = []

    def _get(self, rel):
        if self.dir:
            path = os.path.join(self.dir, rel)
            if not os.path.exists(path):
                raise FileNotFoundError(path)
            return rj(path)
        return fetch_json(self.base + rel)

    def prec_year(self, year):
        self.files.append("data/archive/type/prec/%s.json" % year)
        return self._get("data/archive/type/prec/%s.json" % year)

    def bill_age(self, age):
        self.files.append("data/laws/p%s.json" % age)
        return self._get("data/laws/p%s.json" % age)

    def meta(self):
        try:
            if self.dir:
                sha = subprocess.check_output(["git", "-C", self.dir, "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
                date = subprocess.check_output(["git", "-C", self.dir, "log", "-1", "--format=%cs"], stderr=subprocess.DEVNULL).decode().strip()
                return {"source": os.path.relpath(self.dir, ROOT), "git_head": sha, "git_date": date}
            m = self._get("data/archive/manifest.json")
            return {"source": self.base, "manifest_generated_at": m.get("generated_at"), "archive_totals": m.get("totals")}
        except Exception:  # noqa: BLE001
            return {"source": self.dir or self.base}


def candidate_year(date_str):
    """'2026.10.30' · '2026-10-30' → '2026'."""
    s = str(date_str or "").strip()
    return s[:4] if len(s) >= 4 and s[:4].isdigit() else None


def collect_candidates(root):
    """렛츠인슈 쪽 후보: {precSeq: (사건번호, 연도힌트)}, {의안번호: 법안명}."""
    live = rj(os.path.join(root, "data", "insu_live_intel.json"))
    lc = live.get("law_crosslinks") or {}
    precs, bills = {}, {}
    for p in lc.get("precedents") or []:
        seq = str(p.get("source_id") or seq_from_official_url(p.get("official_url")) or "")
        if seq:
            precs.setdefault(seq, (p.get("case_number") or "", candidate_year(p.get("judgment_date"))))
    for p in lc.get("bills") or []:
        if p.get("bill_no"):
            bills.setdefault(str(p["bill_no"]), p.get("bill_name") or "")
    disp = rj(os.path.join(root, "data", "vendor", "insurance_disputes_db.json"))
    for c in disp.get("cases") or []:
        if c.get("source") != "court":
            continue
        seq = seq_from_official_url(c.get("url"))
        if seq:
            precs.setdefault(seq, (c.get("case_no") or "", candidate_year(c.get("date"))))
    mat = rj(os.path.join(root, "data", "claim_examination_matrix.json"))
    for s in mat.get("claim_scenarios") or []:
        for p in (s.get("evidence") or {}).get("precedents") or []:
            seq = seq_from_official_url(p.get("url"))
            if seq:
                precs.setdefault(seq, (p.get("case_no") or "", candidate_year(p.get("decided"))))
    return precs, bills


def load_prec_index(src, precs):
    """후보가 가진 연도 힌트만 아카이브에서 읽는다. 힌트 없는 후보가 남으면 그 해도 못 찾는다."""
    years = sorted({y for _, y in precs.values() if y})
    idx = {}
    for y in years:
        try:
            recs = src.prec_year(y)
        except Exception:  # noqa: BLE001
            continue
        for r in recs:
            if r:
                idx[str(r[0])] = {"y": y, "case_no": str(r[2]), "title": str(r[1]), "date": str(r[3])}
    return idx


def load_bill_index(src, bills):
    """후보 의안번호의 대수(앞 2자리) 원장을 읽는다. bills.html 이 여는 행: [no, name, propose_dt, proc_result, ...]."""
    idx = {}
    for age in sorted({no[:2] for no in bills if no[:2].isdigit()}):
        try:
            rows = src.bill_age(age).get("rows") or []
        except Exception:  # noqa: BLE001
            continue
        for r in rows:
            if not r:
                continue
            no = str(r[0])
            if no not in idx:
                idx[no] = {"name": str(r[1] or ""), "propose_dt": str(r[2] or ""), "proc_result": str(r[3] or "")}
    return idx


def build(root, src):
    precs, bills = collect_candidates(root)
    law_prec = load_prec_index(src, precs)
    law_bill = load_bill_index(src, bills)

    out_prec, skipped_prec = {}, []
    for seq, (case_no, _) in sorted(precs.items(), key=lambda kv: int(kv[0])):
        rec = law_prec.get(seq)
        if rec and norm_case_no(rec["case_no"]) == norm_case_no(case_no):
            out_prec[seq] = rec
        else:
            skipped_prec.append({"seq": seq, "case_no": case_no,
                                 "reason": "not_in_law_archive" if not rec else "case_no_mismatch"})

    out_bill, skipped_bill = {}, []
    for no, name in sorted(bills.items(), key=lambda kv: int(kv[0])):
        rec = law_bill.get(no)
        if rec and (not name or rec["name"] == name):
            out_bill[no] = rec
        else:
            skipped_bill.append({"bill_no": no, "name": name,
                                 "reason": "not_in_law_ledger" if not rec else "name_mismatch"})

    mapping = {
        "schema": SCHEMA,
        "generated_at": datetime.datetime.now(KST).isoformat(timespec="seconds"),
        "law_source": dict(src.meta(), files_checked=sorted(set(src.files))),
        "url_templates": {
            "precedent": LAW_BASE + "cases.html?t=prec&id={id}&y={y}",
            "bill": LAW_BASE + "bills.html?no={id}",
        },
        "counts": {
            "precedents_checked": len(precs), "precedents_linked": len(out_prec),
            "bills_checked": len(bills), "bills_linked": len(out_bill),
        },
        "precedents": out_prec,
        "bills": out_bill,
        "skipped": {"precedents": skipped_prec, "bills": skipped_bill},
    }
    return mapping


def comparable(mapping):
    """실행 시각·원장 메타를 뺀 비교용 사본."""
    out = dict(mapping)
    out.pop("generated_at", None)
    out.pop("law_source", None)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--law-base", default=LAW_LIVE, help="렛츠로 라이브 주소")
    ap.add_argument("--law-dir", default=None, help="렛츠로 로컬 체크아웃(주면 라이브 대신 이걸 읽는다)")
    ap.add_argument("--out", default=os.path.join(ROOT, MAP_REL))
    ap.add_argument("--check", action="store_true", help="쓰지 않고 기존 지도와 같은지만 확인")
    args = ap.parse_args()

    src = LawSource(law_base=args.law_base, law_dir=args.law_dir)
    try:
        mapping = build(ROOT, src)
    except Exception as e:  # noqa: BLE001
        print("렛츠로 원장을 읽지 못했습니다: %s" % e, file=sys.stderr)
        return 2
    c = mapping["counts"]
    print("판례 %d/%d건 · 법안 %d/%d건 → 렛츠로 딥링크 (원장: %s)" % (
        c["precedents_linked"], c["precedents_checked"], c["bills_linked"], c["bills_checked"],
        mapping["law_source"].get("source")))

    if args.check:
        cur = rj(args.out) if os.path.exists(args.out) else {}
        if comparable(cur) != comparable(mapping):
            print("검증 지도가 현재 렛츠로 원장과 다릅니다 — --check 없이 다시 실행하세요.", file=sys.stderr)
            return 1
        print("검증 지도 최신 상태 OK")
        return 0

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote", os.path.relpath(args.out, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())

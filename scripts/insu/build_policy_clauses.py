"""청구 쟁점별 약관 원문 조항을 문서에서 그대로 찾아 인용·위치·링크를 만든다.

- 인용문은 원문에서 잘라 낸 그대로이며 (start,end) 로 원문 위치를 다시 확인할 수 있다. 만들어 쓰는 문장은 없다.
- 실손 쟁점은 세대별(판매개시일 기준)로, 나머지는 보험사별 최신 약관에서 찾는다.
- 찾지 못한 조합은 비워 둔다(화면은 '원문에서 찾지 못함'으로 표시).

실행: python3 scripts/insu/build_policy_clauses.py   (원문 필요 — pull_archive.py 이후)
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "data" / "insu_document_index.json"
TEXT = ROOT / "data" / "insu" / "document_text"
OUT = ROOT / "data" / "site" / "policy_clauses.json"

GENS = (("1", "2009-10-01"), ("2", "2017-04-01"), ("3", "2021-07-01"), ("4", "2026-05-06"), ("5", "9999"))
# 노후·유병력자·여행·단체 실손은 표준 개인 실손과 조건이 다르다
NOT_STD = re.compile(r"노후|유병력|유병자|간편|여행|장기체류|단체|유학")
# 쪽 머리말이 끼어든 인용은 버린다
NOISE = re.compile(r"목\s*차\s*가\s*입|[·.…]{5,}|\bwww\.|제\d+관")


def lit(s: str) -> str:
    """글자 사이 줄바꿈·공백을 허용하는 정규식 조각"""
    return r"\s*".join(re.escape(c) for c in s if not c.isspace())


def span(start: str, end: str, gap: int = 260, must: str = "") -> re.Pattern:
    mid = rf"(?=[\s\S]{{0,{gap}}}?{lit(must)})" if must else ""
    return re.compile(rf"{lit(start)}{mid}[\s\S]{{0,{gap}}}?{lit(end)}")


def define(term: str, gap: int = 420) -> re.Pattern:
    """'○○'(이)라 함은 … 말합니다"""
    return re.compile(lit(term) + r"[”\"'’」』]?\s*(?:\([^)]{0,40}\))?\s*(?:이?란|이?라\s*함은|이?라고\s*함은)[\s\S]{0," + str(gap) + r"}?" + lit("말합니다"))


SURGERY = ("수술의 정의", "보상 기준", span("절단(切斷", "말합니다", 420), "")
SURGERY2 = ("수술에 포함되는 신의료기술", "보상 기준", span("신의료기술평가위원회", "포함", 260, "수술"), "")
ADMIT = ("입원의 뜻(6시간 이상)", "다툼 지점", span("의사가", "받는 것", 260, "6시간 이상"), "")
NEWTECH = ("신의료기술 관련 기준", "면책 조항", span("신의료기술이 관련 법령", "경우", 160), "")

# rule_id → [(이름, 성격, 패턴, 상품명 조건)]
RULES: dict[str, list] = {
    "indemnity_cataract_multifocal": [
        ("시력교정술 제외", "면책 조항", re.compile(lit("안경") + r"[\s,]*" + r"콘[택텍텐]\s*[트즈]?[\s\S]{0,40}?" + lit("시력교정술") + r"(?:\s*\([\s\S]{0,110}?\))?"), "실손"), ADMIT],
    "indemnity_chiro_10th_audit": [
        ("횟수와 효과 확인", "지급 조건", span("도수치료", "보상합니다", 330, "10회 단위로"), "실손"),
        ("근골격계 이학요법 제외", "면책 조항", span("근골격계 이학요법치료", "일체의 의료비", 60), "실손"),
        ("도수치료 공제금액", "지급 조건", re.compile(lit("도수치료") + r"[\s\S]{0,260}?(" + lit("1회당") + r"\s*\d\s*만\s*원\s*[과와][\s\S]{0,30}?" + lit("큰 금액") + ")"), "실손")],
    "indemnity_mammotome_breast": [ADMIT, NEWTECH],
    "indemnity_rhinitis_septoplasty": [("미용 목적 성형 제외", "면책 조항", span("쌍꺼풀", "후유증", 260, "융비술"), "실손")],
    "indemnity_knee_cartistem": [
        ("첨단재생의료 기준", "면책 조항", span("첨단재생의료 및 첨단바이오의약품", "소요된 비용", 160), "실손"),
        ("첨단재생의료 기준", "면책 조항", span("첨단재생의료 및 첨단바이오의약품", "첨단재생의료 치료", 160, "적합 통보"), "실손"),
        NEWTECH],
    "cancer_c77_metastasis_primary": [("원발부위 기준 분류", "다툼 지점", span("일차성 악성신생물", "기준으로 분류합니다", 160), "")],
    "cancer_d37_neuroendocrine": [("경계성종양의 정의", "다툼 지점", define("경계성종양", 260), "")],
    "brain_i63_lacunar_infarction": [("뇌졸중 진단확정", "지급 조건", span("진단은 병력", "하여야 합니다", 320, "신경학적"), "")],
    "heart_i21_unspecified_infarction": [("급성심근경색증 진단확정", "지급 조건", span("진단은 병력", "하여야 합니다", 260, "심전도"), "")],
    "surgery_hifu_uterine_fibroid": [("고강도초음파집속술 보장", "보상 기준", span("고강도초음파집속술", "말합니다", 320, "자궁"), ""), SURGERY, SURGERY2],
    "liability_water_leak_preservation": [
        ("손해방지비용 보상", "보상 기준", span("손해의 방지 또는 경감", "비용", 90, "유익"), ""),
        ("누수 자기부담금", "지급 조건", re.compile(lit("누수") + r"[\s가-힣]{0,8}:?\s*50\s*만\s*원[\s\S]{0,10}?누\s*수\s*외[\s가-힣]{0,8}:?\s*\d+\s*만\s*원"), "")],
    "dental_implant_bone_graft": [("치조골이식술의 정의", "보상 기준", define("치조골이식술 치료", 520), "")],
    "dementia_caregiver_cdr2": [("CDR 기준", "지급 조건", span("CDR", "말합니다", 320, "점 이상"), ""), ("CDR 기준", "지급 조건", span("치매관련 전문의가 실시한", "말합니다", 320, "CDR"), "")],
    "cancer_targeted_drug_offlabel": [("표적항암약물허가치료의 정의", "지급 조건", define("표적항암약물허가치료"), "")],
    "surgery_colon_polypectomy_grade": [("용종 수술 기준", "지급 조건", span("절제된 용종", "지급합니다", 200), ""), SURGERY],
    "traffic_victim_fault_ratio_680": [("변호사 선임비용", "지급 조건", span("변호사선임비용", "지급합니다", 130), "")],
}


def gen_of(d: str) -> str:
    return next(g for g, lim in GENS if (d or "") < lim)


def readable(q: str) -> bool:
    """글자마다 띄어진 추출문은 읽을 수 없어 쓰지 않는다"""
    words = re.findall(r"[가-힣]+", q)
    return bool(words) and sum(len(w) == 1 for w in words) / len(words) < 0.34


def scan(doc: dict) -> list:
    f = TEXT / f"{doc['sha256']}.txt"
    try:
        text = f.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    name = doc.get("product_name") or doc.get("title") or ""
    out = []
    for rid, pats in RULES.items():
        silson = rid.startswith("indemnity_")
        if silson and (NOT_STD.search(name) or ("실손" not in name and (gen_of(doc["sale_start"]) >= "4" or "실손의료" not in text))):
            continue
        done = set()
        for label, kind, pat, _need in pats:
            if label in done:
                continue
            for m in list(pat.finditer(text))[:6]:
                q = re.sub(r"\s+", " ", m.group(pat.groups)).strip()
                if NOISE.search(q) or len(q) < 14 or "�" in q or not readable(q):
                    continue
                out.append((rid, label, kind, q, m.start(pat.groups), m.end(pat.groups)))
                done.add(label)
                break
    return out


def main() -> int:
    docs = json.loads(INDEX.read_text(encoding="utf-8"))["documents"]
    pool = [d for d in docs if d.get("insurer_id") and d.get("sale_start")
            and (d.get("doc_kind") == "policy_terms" or ("실손" in (d.get("product_name") or "") and d["sale_start"] < "2021-07-01"))
            and not d.get("low_value")]
    pool.sort(key=lambda d: (d["doc_kind"] == "policy_terms", d["sale_start"], d["sha256"]), reverse=True)
    if sum((TEXT / f"{d['sha256']}.txt").exists() for d in pool) < len(pool) * 0.9:
        print("원문 텍스트가 부족해 직전 결과를 유지합니다(pull_archive.py 먼저 실행).")
        return 0
    with ProcessPoolExecutor() as ex:
        found = list(ex.map(scan, pool, chunksize=24))
    rules: dict = {}
    used: set[str] = set()
    for d, hits in zip(pool, found):          # pool 은 최신순 — 처음 나온 것이 그 보험사의 최신 약관
        for rid, label, kind, q, a, b in hits:
            g = gen_of(d["sale_start"]) if rid.startswith("indemnity_") else "all"
            slot = rules.setdefault(rid, {}).setdefault(g, {}).setdefault(d["insurer_id"], [])
            if any(x["l"] == label for x in slot):
                continue
            slot.append({"l": label, "k": kind, "q": q, "d": d["sha256"][:10], "a": a, "b": b})
            used.add(d["sha256"])
    # 계산 규칙(js/silson.js)과 전환 안내(silson.html)가 근거로 드는 문서도 링크를 함께 싣는다
    cited = set()
    for f in ("js/silson.js", "silson.html"):
        p = ROOT / f
        if p.exists():
            cited |= set(re.findall(r'(?:sha: "|data-doc-sha=")([0-9a-f]{10})', p.read_text(encoding="utf-8")))
    meta = {}
    for d in docs:
        if d["sha256"] in used or d["sha256"][:10] in cited:
            meta[d["sha256"][:10]] = {k: v for k, v in {
                "i": d.get("insurer"), "n": d.get("product_name") or d.get("title"), "s": d.get("sale_start"),
                "u": d.get("source_url"), "f": d.get("source_form"), "t": d.get("text_url")}.items() if v}
    missing = sorted(cited - set(meta))
    if missing:
        print("근거 문서가 색인에 없습니다:", missing)
        return 1
    OUT.write_text(json.dumps({"schema": "letsinsu.policy_clauses.v1", "rules": rules, "docs": meta},
                              ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    for rid in RULES:
        c = Counter({g: len(v) for g, v in rules.get(rid, {}).items()})
        print(f"{rid}: {dict(sorted(c.items()))}")
    print(f"문서 {len(meta)}건 · {OUT.stat().st_size // 1024}KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

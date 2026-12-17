#!/usr/bin/env python3
"""렛츠인슈 상품 상세 — 담보 보장표(요약서 표)를 상품별 JSON 한 장으로 만든다.

왜 필요한가
    상품 상세(product/*.html)는 `data/site/product/<k>.json` 한 장만 읽어 화면을 그린다.
    그 파일의 `cov` 는 표준 축 24~36개로 접은 **비교용** 값이라, 요약서에 적힌 담보 전체
    (담보명·지급사유·지급금액)는 들어 있지 않다. 원본 표는 `data/insu/document_coverages.json`
    (수십 MB)에만 있어 브라우저가 직접 받을 수 없다.
    그래서 상품마다 딱 한 문서(최신 요약서)의 표만 뽑아 `data/site/covdetail/<k>.json` 으로 둔다.

무엇을 담나
    {k, n(담보 수), a(금액 기재 행 수), u(요약서 URL), g[{h:구획명, rows:[[담보명, 지급사유,
    지급금액, 페이지, 금액여부]]}]}
    - 구획(h)은 표준 담보 축(coverage_taxonomy.json)의 9개 계열로 묶는다. 요약서의 열 제목(k)은
      PDF 추출이 흔들려('가입금액'·'3급'·'×' 같은 값) 구획으로 쓸 수 없다.
    - 지급금액은 원문 표기를 그대로 두되, 원 단위 금액/지급률이면 화면이 읽기 좋게 다듬는다.

사용
    python3 scripts/insu/build_coverage_tables.py [--check] [--only <k>]
    (build_site_v3.py → build_coverage_tables.py → build_product_pages.py 순서)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
COV_SRC = DATA / "insu" / "document_coverages.json"
PRODUCT = DATA / "site" / "product"
OUT = DATA / "site" / "covdetail"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coverage_normalize import (  # noqa: E402
    Taxonomy,
    money_won,
    parse_pct,
    split_amount_note,
)
from coverage_normalize import NAME_LEAK  # noqa: E402

# 요약서 표에서 담보로 볼 수 없는 행을 거르는 규칙 — coverage_normalize.collect_detail 과 같은 기준.
# (금액 칸 문장 여부 검사는 여기서는 쓰지 않는다. 화면에는 '입원 1일당 가입금액' 같은 표기가
#  정상 행으로 보여야 하므로, 통계용 엄격 필터 대신 이름 위주로만 거른다.)
NAME_JUNK = re.compile(r"\d{4,}|본인부담금|자기부담금|자부담")
NAME_PARTICLE = re.compile(
    r"(하여|으로|에서|부터|까지|대한|위한|따라|경우|때문|하며|하고|되는|하는|있는|마다|등|을|를|사고당|계약당)$"
)
SUFFIX_TOKEN = re.compile(
    r"보험금|급여금|진단비|진단자금|수술비|치료비|입원일당|통원비|일당|지원비|보장금|자금|입원비|배상책임|후유장해"
)

# 표준 축에 걸리지 않은 담보명을 계열로 보내는 보조 키워드(요약서 표기는 보험사마다 다르다)
FAMILY_HINT = [
    ("cancer", ("암", "종양", "용종", "항암")),
    ("brain_heart", ("뇌", "심장", "심근", "혈관", "뇌졸중", "뇌출혈")),
    ("surgery", ("수술",)),
    ("hospital", ("입원", "통원", "처방", "외래", "응급실", "중환자실")),
    ("disability_death", ("사망", "후유장해", "장해", "납입면제")),
    ("living", ("골절", "화상", "배상", "책임", "렌즈", "치료비", "진단비", "진단자금", "법률", "소송", "변호사", "벌금", "합의", "피싱", "손해")),
    ("dental", ("치아", "치과", "보철", "임플란트", "교정")),
    ("care", ("간병", "치매", "요양", "장기요양")),
    ("indemnity", ("실손", "급여", "비급여", "자기부담")),
]

# 낱글자로 끊겨도 단어 중간이 아닌 토큰 (앞말에 붙이면 뜻이 망가진다)
STANDALONE = set("및 등 와 과 또 다 더 안 못 왜 꼭 잘 좀 덜 시 분 초 개 원 명 건 곳 때 중 내 상 하 말 일 월 년 주 차 회 기 전 후 약".split())

MONEY_UNIT = {"daily": "/일", "case": "/회", "total": ""}


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def tidy(text: str, limit: int = 0) -> str:
    """PDF 추출 잔재 정리 — 자간 벌어진 글자('제 외'), 괄호 안쪽 공백, 자리표시자 밑줄."""
    s = re.sub(r"\s+", " ", (text or "")).strip()
    if not s:
        return ""
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"\s+\)", ")", s)
    s = re.sub(r"\s*_\s*", "_", s)
    s = re.sub(r"\s*-\s*(?=\d)", "-", s)          # (1일 -20일) → (1일-20일)
    s = re.sub(r"(?<=\d)\s+(?=일|회|년|개월|만원|원|%)", "", s)  # 180 일 → 180일
    s = re.sub(r"(?<=[가-힣])\s+(?=[~∼])", "", s)
    tokens = s.split(" ")
    if len(tokens) >= 4 and sum(1 for t in tokens if len(t) == 1) / len(tokens) >= 0.6:
        s = s.replace(" ", "")
        tokens = [s]
    # '소액암 및 유사암제 외' — 낱글자 토큰을 앞말에 붙인다(단독으로 쓰는 말은 빼고)
    out: list[str] = []
    for tok in tokens:
        bare = tok.strip("()[],·")
        if (
            out
            and len(bare) == 1
            and re.match(r"[가-힣]", bare)
            and bare not in STANDALONE
            and re.search(r"[가-힣]$", out[-1])
        ):
            out[-1] = out[-1] + tok
        else:
            out.append(tok)
    s = " ".join(out)
    s = re.sub(r"(되어|입고|받고|하고|되며|이며|확정되어|진단받고)그", r"\1 그", s)
    s = re.sub(r"(금액을|금액)지급", r"\1 지급", s)
    if limit and len(s) > limit:
        cut = s[:limit]
        for mark in (". ", "다. ", "경우 ", ", ", " "):
            idx = cut.rfind(mark)
            if idx > limit * 0.55:
                cut = cut[:idx + len(mark)].rstrip(" ,")
                break
        s = cut.rstrip() + "…"
    return s


def repair_swapped(reason: str, amount: str) -> tuple[str, str]:
    r, a = (reason or "").strip(), (amount or "").strip()
    sentence = len(a) >= 40 and any(k in a for k in ("경우", "보험기간", "피보험자", "진단확정", "지급"))
    if sentence and len(r) <= 40 and not any(k in r for k in ("경우", "보험기간", "피보험자")):
        return a, ("가입금액" if "가입금액" in a else "금액 지급" if "금액 지급" in a or "금액을 지급" in a else "—")
    return r, a


def fmt_won(won: int) -> str:
    """30000000 → 3,000만원 · 100000000 → 1억원 · 2500000 → 250만원."""
    if won >= 100_000_000:
        eok, rest = divmod(won, 100_000_000)
        man, _ = divmod(rest, 10_000)
        return f"{eok:,}억" + (f" {man:,}만원" if man else "원")
    if won >= 10_000:
        man, rest = divmod(won, 10_000)
        return f"{man:,}만" + (f" {rest:,}원" if rest else "원")
    return f"{won:,}원"


def amount_display(raw: str) -> tuple[str, int]:
    """금액 칸 → (화면 표기, 금액 기재 여부 0/1).

    '가입금액'만 적힌 행(설계 시 결정)과 '1,000만원'·'가입금액의 100%'처럼 금액이 적힌 행을 가른다.
    금액이 여러 개(등급별·부위별)면 임의로 하나를 고르지 않고 원문을 그대로 둔다.
    """
    s = tidy(raw, 140)
    if not s:
        return "—", 0
    head, tail = split_amount_note(s)
    head = head.strip(" :·-")
    head_vals = money_won(head)
    if head.count("원") <= 1 and head_vals:
        unit = "daily" if re.search(r"일당|1\s*일", head) else ("case" if "회당" in head else "total")
        note = tidy(tail, 24)
        return fmt_won(head_vals) + MONEY_UNIT.get(unit, "") + (f" ({note})" if note else ""), 1
    pct, _ = parse_pct(head or s)
    if pct is not None and not head_vals:
        unit = "daily" if re.search(r"일당|1\s*일", s) else ("case" if "회당" in s else "total")
        extra = " × 지급률" if re.search(r"장해지급률|지급률", s) else ""
        return f"가입금액의 {pct}%{MONEY_UNIT.get(unit, '')}{extra}", 1
    return s, 0


def family_of(taxo: Taxonomy, name: str) -> str:
    t = taxo.canonical(name)
    if t:
        return t.get("family") or "etc"
    squeezed = name.replace(" ", "")
    for fam, words in FAMILY_HINT:
        if any(w in squeezed for w in words):
            return fam
    return "etc"


def pick_doc(covs: dict, detail: dict) -> tuple[str, dict] | tuple[None, None]:
    """이 상품의 보장표로 쓸 문서 — 목록 순서(최신 요약서 우선)에서 표가 있는 첫 문서."""
    fallback = (None, None)
    for sha in detail.get("cov_docs") or []:
        doc = covs.get(sha)
        if not doc or not doc.get("items"):
            continue
        pname = doc.get("product_name") or ""
        if "특별약관" in pname or "제도성" in pname:
            continue
        if fallback[0] is None:
            fallback = (sha, doc)
        return sha, doc
    return fallback


def rows_of(items: list[dict]) -> list[tuple[str, str, str, int, int]]:
    """(담보명, 지급사유, 지급금액 표기, 페이지, 금액 기재 여부)"""
    out: list[tuple[str, str, str, int, int]] = []
    seen: set[tuple[str, str]] = set()
    for it in items or []:
        name = tidy(it.get("n") or "")
        if not name or len(name) > 46:
            continue
        if NAME_LEAK.search(name) or NAME_JUNK.search(name.replace(" ", "")):
            continue
        if name.count("(") != name.count(")"):
            continue
        if NAME_PARTICLE.search(name.replace(" ", "")):
            continue
        if len(SUFFIX_TOKEN.findall(name)) >= 3:
            continue
        reason, amount_raw = repair_swapped(it.get("r") or "", it.get("a") or ""); reason = tidy(reason, 280)
        amount, flag = amount_display(amount_raw)
        key = (name, reason[:24])
        if key in seen:
            continue
        seen.add(key)
        out.append((name, reason, amount, int(it.get("p") or 0), flag))
    return out


def summary_rows(summary: dict | None) -> list[list]:
    """상품 요약(요약서 구조화)에서 읽은 핵심 담보 행 — 표준 축에 없는 담보를 살린다.

    2026-12-18: 자동차보험 대인배상·대물배상처럼 표준 축 24개에 없는 담보가 '사망 1건'만
    남던 문제를 막는다. 요약서가 지급사유·지급금액을 적어 둔 행만 담는다.
    """
    if not summary:
        return []
    out: list[list] = []
    for b in summary.get("benefits") or []:
        name = tidy(b.get("n") or "", 40)
        if not name or len(name) < 2:
            continue
        reason = tidy(b.get("d") or "", 220)
        amount = tidy(b.get("a") or "", 60)
        if not reason and not amount:
            continue
        out.append([name, reason, amount or "—", 0, 1 if amount else 0])
    return out[:14]


def build_one(taxo: Taxonomy, covs: dict, detail: dict, fam_order: dict,
              summary: dict | None = None) -> dict | None:
    sha, doc = pick_doc(covs, detail)
    rows = rows_of((doc or {}).get("items") or [])
    srows = summary_rows(summary)
    if not rows and not srows:
        return None
    groups: dict[str, list[list]] = {}
    amt = 0
    for name, reason, amount, page, flag in rows:
        fam = family_of(taxo, name)
        amt += flag
        groups.setdefault(fam, []).append([name, reason, amount, page, flag])
    # 요약서에서 읽은 담보를 앞에 붙인다(이름이 같은 행은 기존 표를 그대로 둔다)
    have = {re.sub(r"\s+", "", r[0]) for r in rows}
    extra = [r for r in srows if re.sub(r"\s+", "", r[0]) not in have]
    payload_groups = []
    if extra:
        amt += sum(r[4] for r in extra)
        payload_groups.append({"h": "요약서 담보", "f": "summary", "rows": extra})
    for fam in sorted(groups, key=lambda f: (fam_order.get(f, 99), f)):
        label = FAMILY_LABEL.get(fam, "기타")
        payload_groups.append({"h": label, "f": fam, "rows": groups[fam]})
    if not payload_groups:
        return None
    return {
        "k": detail["k"],
        "n": len(rows) + len(extra),
        "a": amt,
        "u": (doc or {}).get("source_url") or (summary or {}).get("src", {}).get("url") or "",
        "s": (doc or {}).get("sale_start") or (summary or {}).get("src", {}).get("sale") or "",
        "g": payload_groups,
    }


FAMILY_LABEL = {
    "cancer": "암",
    "brain_heart": "뇌·심장",
    "surgery": "수술",
    "hospital": "입원·통원",
    "disability_death": "장해·사망",
    "living": "생활·배상",
    "dental": "치아",
    "care": "간병·치매",
    "indemnity": "실손",
    "etc": "기타",
}


def main() -> None:
    check = "--check" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
    taxo = Taxonomy()
    covs = load(COV_SRC, {}).get("documents") or {}
    fam_order = {k: (v or {}).get("order", 99) for k, v in (taxo.families or {}).items()}
    OUT.mkdir(parents=True, exist_ok=True)
    made = 0
    skipped = 0
    dropped = 0
    total_rows = 0
    total_bytes = 0
    keep: set[str] = set()
    for path in sorted(PRODUCT.glob("*.json")):
        detail = load(path, {})
        if not detail:
            skipped += 1
            continue
        if only and detail.get("k") != only:
            continue
        summary = load(OUT.parent / "summary" / f"{detail.get('k')}.json", {})
        if not detail.get("cov_docs") and not summary:
            skipped += 1
            continue
        payload = build_one(taxo, covs, detail, fam_order, summary)
        if not payload:
            skipped += 1
            continue
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        total_rows += payload["n"]
        total_bytes += len(body.encode("utf-8"))
        keep.add(detail["k"])
        out_path = OUT / f"{detail['k']}.json"
        if check:
            if not out_path.exists() or out_path.read_text(encoding="utf-8") != body:
                made += 1
        else:
            out_path.write_text(body, encoding="utf-8")
            made += 1
    if not check:
        for stale in OUT.glob("*.json"):
            if stale.stem not in keep:
                stale.unlink()
                dropped += 1
    print(
        json.dumps(
            {
                "written": made,
                "skipped_products": skipped,
                "stale_removed": dropped,
                "coverage_rows": total_rows,
                "bytes": total_bytes,
                "mode": "check" if check else "write",
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()

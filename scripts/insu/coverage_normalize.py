#!/usr/bin/env python3
"""표준 담보 정규화 — document_coverages.json 의 담보 행을 coverage_taxonomy.json 의 축으로 모은다.

- 담보명 표기는 보험사마다 다르다('암진단급여금'·'암 진단자금'·'일반암진단비'). 같은 축으로 묶어야
  "동종 대비 얼마"를 말할 수 있다.
- 금액은 원 단위 정수로만 만든다. '보험가입금액'처럼 변수면 숫자를 만들지 않고 지급률(가입금액의 N%)만 남긴다.
- 감액(1년 미만 50% 등)이 붙은 행은 표준 금액에서 빼고, 감액 사실만 note 로 남긴다.
- 원문 이름이 표준 축에 걸리지 않는 행도 버리지 않고 unmapped 로 돌려준다(다음 개선의 근거).

2026-12-09 고친 것(비교표 채움률):
- 금액 칸 뒤에 "(단, 2년 미만 50% 지급)" 같은 조건 문장이 붙으면 금액 칸 전체를 문장으로 보고
  행을 버리던 버그 — 이제 금액 머리만 읽고 조건은 note 로 옮긴다(라이나 암보험 13행 전멸 원인).
- '보험가입금액의 100%' 처럼 금액이 변수인 행을 pct 로 남긴다(비교표는 '가입금액의 100%'로 표시).
- '1,000만원 ~ 최고 2억원' 범위 표기는 최소·최대와 원문 표기를 함께 남긴다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TAXO_PATH = ROOT / "data" / "insu" / "coverage_taxonomy.json"

MONEY_RE = re.compile(r"(\d[\d,\s]*(?:\.\d+)?)\s*(억|만|천)?\s*원")
REDUCE_RE = re.compile(r"(1|2|3)\s*년\s*미만")
DAILY_RE = re.compile(r"일당|1\s*일당|입원\s*1\s*일|1일")
# 담보명 자리에 지급사유가 섮혀 들어온 행(열 밀림) — 비교에 쓰면 안 된다
NAME_LEAK = re.compile(r"피보험자|보험기간|경우|지급사유|확정되었을|받았을|진단이|다만|습니다|진단확정|이후에|위해|통해")
# 금액 칸에서 조건 문장이 시작하는 자리
NOTE_CUT = re.compile(r"\(\s*단|※|단,|주\)|비고|\(단\b|\(\s*다만")
RANGE_RE = re.compile(r"(\d[\d,\s]*(?:\.\d+)?)\s*(억|만|천)?\s*원\s*[~∼\-]\s*(?:최고|최대)?\s*(\d[\d,\s]*(?:\.\d+)?)\s*(억|만|천)?\s*원")
PCT_RE = re.compile(r"(?:보험)?가입\s*금액(?:의|을|를)?\s*(?:전액\s*)?(\d{1,3})\s*%")
PCT_ANY = re.compile(r"(?<![\d.])(\d{1,3})\s*%")
FULL_PAY_RE = re.compile(r"보험\s*가입\s*금액(?:의\s*100%|(?:을|를)?\s*(?:전액|전부)?\s*지급|지급)")
# '보험가입금액(지급대상금액) 지급' 처럼 괄호가 끼어도 전액 지급으로 본다
FULL_PAY_LOOSE = re.compile(r"보험가입금액(?:\([^)]*\))?지급")
# "보험가입금액을 최초 1회에 한해 지급" 처럼 사이에 말이 끼어도 전액 지급
FULL_PAY_LOOSE2 = re.compile(r"보험가입금액(?:을|를)?[^%]{0,20}?지급")


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def squeeze(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


class Taxonomy:
    def __init__(self, path: Path = TAXO_PATH):
        data = load(path, {})
        self.families = data.get("families") or {}
        self.items = data.get("items") or []
        for it in self.items:
            it["_match"] = [squeeze(k) for k in it.get("match") or []]
            it["_require"] = [squeeze(k) for k in it.get("require") or []]
            it["_exclude"] = [squeeze(k) for k in it.get("exclude") or []]

    def canonical(self, raw_name: str) -> dict | None:
        n = squeeze(raw_name)
        if not n:
            return None
        # '(유사암제외)'·'소액암 제외'·'기타피부암 및 갑상선암 제외'는 담보 이름이 아니라
        # **보장에서 빼는 대상**을 괄호로 밝힌 것이다. 이 말을 그대로 두면 '암진단비(유사암제외)'가
        # 소액암 축으로 가거나 어느 축에도 안 걸린다(2026-12-10).
        n = re.sub(r"\(?\s*(?:유사암|소액암)\s*제외\s*\)?", "", n)
        n = re.sub(r"\(?\s*기타피부암[·,\s]*(?:및\s*)?갑상선암\s*제외\s*\)?", "", n)
        n = re.sub(r"\(?\s*소액암\s*(?:및\s*)?유사암\s*제외\s*\)?", "", n)
        for it in self.items:
            if it["_exclude"] and any(k in n for k in it["_exclude"]):
                continue
            if it["_match"] and not any(k in n for k in it["_match"]):
                continue
            if it["_require"] and not any(k in n for k in it["_require"]):
                continue
            return it
        return None

    def by_key(self, key: str) -> dict | None:
        for it in self.items:
            if it["key"] == key:
                return it
        return None


def _money_values(text: str) -> list[tuple[int, str, str]]:
    """(원 단위 값, 억/만/천 단위, 원문) 목록."""
    out = []
    t = re.sub(r"(\d)\s+(\d{3})(?=[\d,\.]*\s*(?:억|만|천)?\s*원)", r"\1\2", text or "")
    for m in MONEY_RE.finditer(t):
        try:
            v = float(m.group(1).replace(",", "").replace(" ", ""))
        except ValueError:
            continue
        mult = {"억": 100_000_000, "만": 10_000, "천": 1_000, None: 1}[m.group(2)]
        won = int(v * mult)
        if won > 0:
            out.append((won, m.group(2) or "", m.group(0)))
    return out


def money_won(text: str) -> int | None:
    """'1 000만원'·'5,000만원'·'30,000,000원'·'1억원' → 원 단위 정수. 없으면 None."""
    vals = _money_values(text)
    return max((v for v, _, _ in vals), default=None)


def split_amount_note(amount: str) -> tuple[str, str]:
    """금액 칸을 (금액 머리, 조건 꼬리)로 가른다."""
    a = amount or ""
    m = NOTE_CUT.search(a)
    if not m:
        return a, ""
    return a[: m.start()], a[m.start():]


def parse_pct(text: str) -> tuple[int | None, bool]:
    """'보험가입금액의 100%'·'보험가입금액을 지급' → (지급률%, 감액 문맥뿐인지).

    '(단, 1년 미만 진단시 보험가입금액의 50% 지급)' 처럼 **감액 조항**의 50% 를 기본 지급률로
    읽으면 안 된다(2026-12-09 검증에서 AIG 간편보험 12개 상품이 50%로 잡힌 원인).
    감액 문맥(미만)을 뺀 지급률을 먼저 보고, 없으면 '보험가입금액 지급'=100%, 그것도 없으면
    감액 지급률을 돌려준다(호출부가 note 로 감액임을 밝힌다).
    """
    s = squeeze(text)
    if not s:
        return None, False
    matches: list[tuple[int, bool]] = []
    bounds = [m.start() for m in re.finditer(r"\(단|단,|다만|,\s*단", s)]
    for m in PCT_RE.finditer(s):
        try:
            v = int(m.group(1))
        except ValueError:
            continue
        if not (0 < v <= 200):
            continue
        pos = m.start()
        earlier = [b for b in bounds if b < pos]
        seg_start = max(earlier) if earlier else -1
        seg = s[seg_start:pos] if seg_start >= 0 else s[max(0, pos - 40): pos]
        matches.append((v, "미만" in seg))
    normal = [v for v, reduced in matches if not reduced]
    if normal:
        return max(normal), False
    if FULL_PAY_RE.search(s) or FULL_PAY_LOOSE.search(s):
        return 100, False
    if matches:
        if FULL_PAY_LOOSE2.search(s):
            return 100, True
        return max(v for v, _ in matches), True
    return None, False


def parse_amount(amount: str, extra: str = "", first_only: bool = False) -> dict:
    """금액 칸 → {won, minwon, maxwon, rng, pct, head, note, unit_hint}

    숫자 금액이 있으면 won, 없고 지급률만 있으면 pct. 둘 다 없으면 {}.
    first_only 는 텍스트/단어 방식으로 읽어 금액 칸 뒤에 다음 행이 붙어 버린 문서용 —
    칸에서 첫 금액만 믿는다(최대값을 쓰면 뒤 문장의 다른 숫자를 집어 온다).
    """
    head, tail = split_amount_note(amount)
    out: dict = {}
    rng = RANGE_RE.search(head)
    if rng:
        lo = money_won(rng.group(0).split("~")[0] if "~" in rng.group(0) else rng.group(0))
        vals = _money_values(head)
        if vals:
            won_vals = [v for v, _, _ in vals]
            lo, hi = min(won_vals), max(won_vals)
            out.update(won=hi, minwon=lo, maxwon=hi, rng=re.sub(r"\s+", " ", rng.group(0)).strip())
            if lo != hi:
                out["note"] = f"원문 표기 {out['rng']}"
            out["head"] = head
            if tail:
                out["tail"] = re.sub(r"\s+", " ", tail).strip()[:60]
            return out
    vals = _money_values(head)
    if vals:
        won_vals = [v for v, _, _ in vals]
        out.update(won=won_vals[0] if first_only else max(won_vals), head=head)
        if "한도" in (amount or ""):
            out["note"] = "한도액"
        if tail:
            out["tail"] = re.sub(r"\s+", " ", tail).strip()[:60]
        return out
    hs = squeeze(head)
    if hs and re.match(r"^(?:특약|보험)?가입금액", hs) and not re.search(r"\d", re.split(r"[~∼]|\(|\s의", hs)[0]):
        # 금액 칸이 '보험가입금액' 그 자체면 = 가입금액 전액(100%). 뒤에 붙은 '(다만 1년 미만 50%)'는 감액 조건.
        tail_s = re.sub(r"\s+", " ", tail).strip()[:60]
        cond = parse_pct(tail)[0] if tail else None
        out.update(pct=100, head=head, pct_reduced=bool(re.search(r"%", tail_s)))
        if cond:
            out["pct_cond"] = cond
        if tail_s:
            out["tail"] = tail_s
            out["note"] = "감액 조건 " + tail_s[:40]
        return out
    pct, reduced = parse_pct(head) if head else (None, False)
    if pct is None and extra:
        pct, reduced = parse_pct(extra)
    if pct is not None:
        out.update(pct=pct, head=head or "")
        if reduced:
            out["pct_reduced"] = True
        if tail:
            out["tail"] = re.sub(r"\s+", " ", tail).strip()[:60]
    return out


def unit_of(item: dict, taxo_item: dict, head: str = "") -> str:
    """일당인지 1회당인지 총액인지."""
    a = squeeze(head or item.get("a") or "")
    n = squeeze(item.get("n") or "") + squeeze(item.get("k") or "")
    if taxo_item.get("unit") == "daily" or "일당" in a or "1일당" in a or "입원1일" in a or "일당" in n:
        return "daily"
    if "회당" in a or "1회당" in a or "수술1회" in a or "회당" in n:
        return "case"
    return "total"


# 단위별 상식 범위 — 벗어난 값은 열이 밀려 읽힌 것으로 보고 비교에서 뺀다
PLAUSIBLE = {
    "daily": (1_000, 300_000),        # 입원·간병 일당
    "case": (10_000, 50_000_000),     # 수술·치료 1회당
    "total": (100_000, 1_000_000_000),  # 진단비·수술비 총액
}


def plausible(won: int, unit: str) -> bool:
    lo, hi = PLAUSIBLE.get(unit, (0, 10 ** 12))
    return lo <= won <= hi


def is_reduced(item: dict) -> bool:
    k = squeeze(item.get("k") or "")
    a = squeeze(item.get("a") or "")
    r = squeeze(item.get("r") or "")
    if REDUCE_RE.search(k) and ("미만" in k):
        return True
    if REDUCE_RE.search(a) and "미만" in a:
        return True
    if "50%를지급" in r and "1년미만" in r:
        return True
    return False


def _amount_prose_ok(amount_text: str, strict: bool) -> bool:
    """금액 칸이 '금액'인지 판정 — 머리에 문장이 섞였으면 열 밀림으로 본다."""
    head, _ = split_amount_note(amount_text)
    first = MONEY_RE.search(head)
    if first:
        korean = len(re.findall(r"[가-힣]", head[: first.start()]))
        return korean <= (0 if strict else 6)
    # 금액 칸이 '가입금액'/'특약가입금액' 한 단어면 가입금액 전액 지급(100%) 표기다
    if re.match(r"^(?:특약|보험)?\s*가입\s*금액$", squeeze(head)):
        return True
    # 숫자 금액이 없으면 지급률 표기만 허용 — 판단은 금액 머리(조건 문장 앞)까지만 본다.
    # 2026-12-10: '(다만 최초계약의 계약일부터 1년 미만에 …)' 같은 감액 조건까지 글자수에 넣어
    # 지급률만 적힌 정상 행을 버리던 문제 — 머리 글자수만 센다.
    if parse_pct(head or amount_text)[0] is not None:
        return len(re.findall(r"[가-힣]", squeeze(head))) <= (8 if strict else 24)
    return False


def collect_detail(items: list[dict], taxo: Taxonomy, strict: bool = False) -> dict:
    """문서의 담보 행들 → {values, seen, unmapped, rows}

    values:   {key: {won|pct, unit, raw, name, page, note}}
    seen:     원문에 이름이 나온 표준 축 key 목록(금액이 없어도)
    unmapped: 표준 축에 걸리지 않은 원문 담보명(개선 근거)
    rows:     이름이 성한 행 수(요약서 담보 목록의 충실도 판단용)
    """
    buckets: dict[str, list[tuple[dict, dict]]] = {}
    seen: list[str] = []
    unmapped: list[str] = []
    rows_ok = 0
    # '요약서 담보 목록을 읽었다'는 판단의 근거 — 담보 이름처럼 생긴 행만 센다
    NAME_SHAPE = re.compile(r"보험금|급여금|진단비|진단자금|수술비|치료비|입원일당|통원비|일당|지원비|보장금|자금|입원비|배상책임|후유장해")
    # 숫자 덩어리가 섮인 이름(열 밀림·수식 잔여)과 자부담 문구가 붙은 이름은 받지 않는다
    NAME_JUNK = re.compile(r"\d{4,}|본인부담금|자기부담금|자부담")
    # 문장 조각(열 밀림)으로 끝나는 이름
    NAME_PARTICLE = re.compile(r"(하여|으로|에서|부터|까지|대한|위한|따라|경우|때문|하며|하고|되는|하는|있는|마다|등|을|를|사고당|계약당)$")
    SUFFIX_TOKEN = re.compile(r"보험금|급여금|진단비|진단자금|수술비|치료비|입원일당|통원비|일당|지원비|보장금|자금|입원비|배상책임|후유장해")
    for it in items or []:
        raw = it.get("n") or ""
        if not raw or len(raw) > 46 or NAME_LEAK.search(raw) or NAME_JUNK.search(squeeze(raw)):
            continue
        if raw.count("(") != raw.count(")"):
            continue  # 열이 잘려 괄호가 남은 이름
        if NAME_PARTICLE.search(squeeze(raw)):
            continue
        if len(SUFFIX_TOKEN.findall(raw)) >= 3:
            continue  # 여러 담보가 한 칸에 뭉친 이름 — 어느 금액인지 특정할 수 없다
        amount_text = it.get("a") or ""
        if amount_text and not _amount_prose_ok(amount_text, strict):
            continue  # 금액 칸에 지급사유가 밀려 들어온 행
        t = taxo.canonical(raw)
        if t or NAME_SHAPE.search(raw):
            rows_ok += 1
        if not t:
            nm = re.sub(r"\s+", " ", raw).strip()
            if nm and nm not in unmapped and len(unmapped) < 40:
                unmapped.append(nm[:46])
            continue
        if t.get("family") == "indemnity":
            continue  # 실손은 요약서에 담보별 금액이 없어 별도 축으로 다룬다
        if t["key"] not in seen:
            seen.append(t["key"])
        buckets.setdefault(t["key"], []).append((it, t))
    out: dict[str, dict] = {}
    for key, rows in buckets.items():
        taxo_item = rows[0][1]
        full = [(it, t) for it, t in rows if not is_reduced(it)]
        pool = full or rows
        scored_won = []
        scored_pct = []
        for it, t in pool:
            extra = f"{it.get('r') or ''} {it.get('k') or ''}"
            amt = parse_amount(it.get("a") or "", extra, first_only=strict)
            if not amt:
                continue
            # 이름 안의 %(장해지급률·상피내암 20% 등)는 가입금액 지급률이 아니다 — 지급률로 쓰지 않는다
            if "%" in (it.get("n") or ""):
                continue
            if amt.get("won") is not None:
                scored_won.append((amt["won"], amt, it))
            elif amt.get("pct") is not None:
                scored_pct.append((amt["pct"], amt, it))
        note = ""
        if len(full) != len(rows):
            notes = []
            for it, _ in rows:
                if is_reduced(it):
                    w = money_won(it.get("a") or "")
                    if w:
                        notes.append(f"감액 {w // 10000:,}만원")
            if notes:
                note = " / ".join(dict.fromkeys(notes))[:60]
        # 체증형 상품은 같은 담보가 '가입금액 / 10년후 2배' 여러 줄로 나온다. 가장 큰 값(2배)을
        # 대표값으로 쓰면 기본 보장을 2배로 보여 주게 된다 — 변형 표시(체증)가 없는 기본 행을 먼저 본다.
        def _base_first(rows):
            return [x for x in rows if "체증" not in squeeze(x[2].get("n") or "")] or rows

        if scored_won:
            won, amt, best = max(_base_first(scored_won), key=lambda x: x[0])
            unit = unit_of(best, taxo_item, amt.get("head") or "")
            if not plausible(won, unit):
                continue
            entry = {
                "won": won,
                "unit": unit,
                "raw": (best.get("a") or "")[:60],
                "name": (best.get("n") or "")[:60],
                "page": best.get("p") or 0,
                "note": " · ".join(x for x in (note, amt.get("note") or "") if x)[:80],
            }
            if amt.get("minwon") is not None and amt.get("minwon") != won:
                entry["minwon"] = amt["minwon"]
            if amt.get("tail"):
                entry["cond"] = amt["tail"][:60]
            out[key] = entry
            continue
        if scored_pct:
            pct, amt, best = max(_base_first(scored_pct), key=lambda x: x[0])
            unit = unit_of(best, taxo_item, amt.get("head") or "")
            if amt.get("pct_cond"):
                note_txt = f"가입금액 기준 · 감액 시 {amt['pct_cond']}%"
            elif amt.get("pct_reduced"):
                note_txt = f"가입금액 기준 · 감액 기준 {pct}%"
            else:
                note_txt = "가입금액 기준"
            out[key] = {
                "pct": pct,
                "unit": unit,
                "raw": (best.get("a") or best.get("r") or "")[:60],
                "name": (best.get("n") or "")[:60],
                "page": best.get("p") or 0,
                "note": " ".join(x for x in (note, note_txt) if x)[:80],
            }
    return {"values": out, "seen": seen, "unmapped": unmapped, "rows": rows_ok}


def collect(items: list[dict], taxo: Taxonomy, strict: bool = False) -> dict[str, dict]:
    """문서의 담보 행들 → {key: {won|pct, unit, raw, name, page, note}} (하위 호환)."""
    return collect_detail(items, taxo, strict=strict)["values"]


def main() -> None:
    """추출 결과에 표준 축을 붙여 커버리지 통계를 본다."""
    cov_path = ROOT / "data" / "insu" / "document_coverages.json"
    docs = load(cov_path, {}).get("documents") or {}
    taxo = Taxonomy()
    from collections import Counter
    total_docs = len(docs)
    with_items = sum(1 for d in docs.values() if d.get("items"))
    key_hits = Counter()
    pct_hits = Counter()
    for d in docs.values():
        got = collect(d.get("items") or [], taxo)
        for k, v in got.items():
            key_hits[k] += 1
            if v.get("pct") is not None and v.get("won") is None:
                pct_hits[k] += 1
    print(f"문서 {total_docs} · 항목 있음 {with_items} · 표준 축에 걸린 담보")
    for it in taxo.items:
        n = key_hits.get(it["key"], 0)
        if n:
            print(f"  {it['label']:<22} {n:>5}건 (그중 가입금액 기준 {pct_hits.get(it['key'], 0)})")
    mapped = sum(1 for d in docs.values() if collect(d.get("items") or [], taxo))
    print(f"표준 담보가 1개 이상 잡힌 문서 {mapped} ({mapped / max(total_docs,1) * 100:.1f}%)")


if __name__ == "__main__":
    main()

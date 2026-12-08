#!/usr/bin/env python3
"""표준 담보 정규화 — document_coverages.json 의 담보 행을 coverage_taxonomy.json 의 축으로 모은다.

- 담보명 표기는 보험사마다 다르다('암진단급여금'·'암 진단자금'·'일반암진단비'). 같은 축으로 묶어야
  "동종 대비 얼마"를 말할 수 있다.
- 금액은 원 단위 정수로만 만든다. '보험가입금액'처럼 변수면 숫자를 만들지 않는다(표기만 남김).
- 감액(1년 미만 50% 등)이 붙은 행은 표준 금액에서 빼고, 감액 사실만 note 로 남긴다.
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
# 담보명 자리에 지급사유가 섮여 들어온 행(열 밀림) — 비교에 쓰면 안 된다
NAME_LEAK = re.compile(r"피보험자|보험기간|경우|지급사유|확정되었을|받았을|진단이|다만|습니다")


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


def money_won(text: str) -> int | None:
    if not text:
        return None
    t = re.sub(r"(\d)\s+(\d{3})(?=[\d,\.]*\s*(?:억|만|천)?\s*원)", r"\1\2", text)
    best = None
    for m in MONEY_RE.finditer(t):
        try:
            v = float(m.group(1).replace(",", "").replace(" ", ""))
        except ValueError:
            continue
        mult = {"억": 100_000_000, "만": 10_000, "천": 1_000, None: 1}[m.group(2)]
        won = int(v * mult)
        if won > 0:
            best = won if best is None else max(best, won)
    return best


def unit_of(item: dict, taxo_item: dict) -> str:
    """일당인지 1회당인지 총액인지."""
    a = squeeze(item.get("a") or "")
    n = squeeze(item.get("n") or "") + squeeze(item.get("k") or "")
    if taxo_item.get("unit") == "daily" or "일당" in a or "1일당" in a or "입원1일" in a:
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


def collect(items: list[dict], taxo: Taxonomy, strict: bool = False) -> dict[str, dict]:
    """문서의 담보 행들 → {key: {won, unit, raw, name, page, note}}

    같은 축에 여러 행(감액 전·후, 병원 종류별)이 있으면 감액 행을 뺀 뒤 가장 큰 금액을 대표값으로 쓴다.
    strict(텍스트·단어 좌표로 읽은 문서)는 금액 칸에 문장이 섮인 행을 버려 오탐을 막는다.
    """
    buckets: dict[str, list[tuple[dict, dict]]] = {}
    for it in items or []:
        raw = it.get("n") or ""
        if not raw or len(raw) > 46 or NAME_LEAK.search(raw):
            continue
        amount_text = it.get("a") or ""
        korean = len(re.findall(r"[가-힣]", amount_text))
        if korean > 14:
            continue  # 금액 칸에 지급사유가 밀려 들어온 행
        if strict and korean > 5:
            continue
        t = taxo.canonical(raw)
        if not t:
            continue
        if t.get("family") == "indemnity":
            continue  # 실손은 요약서에 담보별 금액이 없어 별도 축으로 다룬다
        buckets.setdefault(t["key"], []).append((it, t))
    out: dict[str, dict] = {}
    for key, rows in buckets.items():
        taxo_item = rows[0][1]
        full = [(it, t) for it, t in rows if not is_reduced(it)]
        pool = full or rows
        scored = []
        for it, t in pool:
            won = money_won(it.get("a") or "")
            if won is None:
                continue
            scored.append((won, it))
        if not scored:
            continue
        won, best = max(scored, key=lambda x: x[0])
        unit = unit_of(best, taxo_item)
        if not plausible(won, unit):
            continue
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
        out[key] = {
            "won": won,
            "unit": unit,
            "raw": (best.get("a") or "")[:60],
            "name": (best.get("n") or "")[:60],
            "page": best.get("p") or 0,
            "note": note,
        }
    return out


def main() -> None:
    """추출 결과에 표준 축을 붙여 커버리지 통계를 본다."""
    cov_path = ROOT / "data" / "insu" / "document_coverages.json"
    docs = load(cov_path, {}).get("documents") or {}
    taxo = Taxonomy()
    from collections import Counter
    total_docs = len(docs)
    with_items = sum(1 for d in docs.values() if d.get("items"))
    key_hits = Counter()
    prod_hits = Counter()
    for d in docs.values():
        got = collect(d.get("items") or [], taxo)
        for k in got:
            key_hits[k] += 1
    print(f"문서 {total_docs} · 항목 있음 {with_items} · 표준 축에 걸린 담보")
    for it in taxo.items:
        n = key_hits.get(it["key"], 0)
        if n:
            print(f"  {it['label']:<22} {n:>5}건")
    mapped = sum(1 for d in docs.values() if collect(d.get("items") or [], taxo))
    print(f"표준 담보가 1개 이상 잡힌 문서 {mapped} ({mapped / max(total_docs,1) * 100:.1f}%)")


if __name__ == "__main__":
    main()

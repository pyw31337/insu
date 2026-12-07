#!/usr/bin/env python3
"""판매실적 순위 데이터 빌더 — 협회 통계(생보 KLIA · 손보 KNIA)에서 회사·보종 순위를 만든다.

원천은 data/vendor/klia_sales_stats.json(생보) 과 data/vendor/knia_sales_stats.json(손보).
숫자는 원천 표의 값을 단위만 맞춰 옮기고, 없는 값은 만들지 않는다.
"상품 단위 판매량"은 공개 집계 자료가 없으므로 보종(상품종류) 단위까지만 만든다.

출력: data/site/rankings_products.json
사용: python3 scripts/insu/build_sales_rankings.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = DATA / "site" / "rankings_products.json"
KST = timezone(timedelta(hours=9))

# 협회 표기 → 사이트 보험사명
NAME_FIX = {"신한라이프생명": "신한라이프", "NH농협생명": "농협생명",
            "BNP파리바카디프생명": "카디프생명", "처브라이프생명": "처브라이프",
            "iM라이프생명": "iM라이프생명", "iM라이프": "iM라이프생명",
            "메트라이프생명": "메트라이프생명", "교보라이프플래닛생명": "교보라이프플래닛생명",
            "AIA생명": "AIA생명", "전사합계": "전사합계"}


def log(m: str) -> None:
    print(m, flush=True)


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def table_rows(stats: dict, cd: str) -> list[dict]:
    t = (stats.get("tables") or {}).get(cd) or {}
    return t.get("rows") or []


def company_metrics(stats: dict) -> dict[str, dict]:
    """회사별 신계약 건수(015) · 초회보험료(011). 초회보험료는 천원 단위 → 백만원으로 환산."""
    out: dict[str, dict] = {}
    for r in table_rows(stats, "015"):
        name = NAME_FIX.get(r["label"], r["label"])
        v = {int(k): num(x) for k, x in (r.get("values") or {}).items()}
        out.setdefault(name, {})["contracts"] = {
            "protection": v.get(1), "protection_amount": v.get(2),
            "savings": v.get(3), "savings_amount": v.get(4),
            "personal": v.get(5), "personal_amount": v.get(6),
            "group": v.get(7), "group_amount": v.get(8),
            "retirement": v.get(9), "retirement_amount": v.get(10),
        }
    for r in table_rows(stats, "011"):
        name = NAME_FIX.get(r["label"], r["label"])
        v = {int(k): num(x) for k, x in (r.get("values") or {}).items()}
        ip = lambda c: (v.get(c) or 0) / 1000.0  # noqa: E731  천원 → 백만원
        m = out.setdefault(name, {})
        m["premium"] = {
            "death": ip(1), "protection_other": ip(4),
            "protection": ip(1) + ip(4),
            "annuity": ip(7), "savings_other": ip(10),
            "savings": ip(7) + ip(10),
            "personal": ip(13), "group": ip(16), "general": ip(19),
            "retirement_savings": ip(22), "retirement": ip(28),
            "variable": ip(34), "special": ip(43),
            "total": ip(19) + ip(43),
        }
    return out


def rank(items: list[dict], key, unit: str, label: str, definition: str,
         limit: int | None = 15, fmt: str = "num") -> dict:
    rows = [x for x in items if isinstance(x.get(key), (int, float)) and x.get(key) is not None
            and x.get("name") != "전사합계"]
    rows.sort(key=lambda x: x[key], reverse=True)
    total = sum(x[key] for x in rows) or 1
    ranked = []
    for i, x in enumerate(rows[:limit] if limit else rows, 1):
        ranked.append({"rank": i, "insurer": x["name"], "insurer_id": x.get("insurer_id"),
                       "value": round(x[key], 3), "share": round(x[key] / total * 100, 2)})
    return {"id": key, "label": label, "unit": unit, "definition": definition,
            "rows": ranked, "sample": len(rows), "sum": round(total, 3), "fmt": fmt}


def build_life(stats: dict, insurers: list[dict]) -> dict:
    ids = {x["name"]: x["id"] for x in insurers}
    metrics = company_metrics(stats)
    comps = []
    for name, m in metrics.items():
        if name == "전사합계":
            continue
        c = m.get("contracts") or {}
        p = m.get("premium") or {}
        comps.append({"name": name, "insurer_id": ids.get(name), "contracts": c, "premium": p,
                      "contracts_personal": c.get("personal"),
                      "premium_total": p.get("total")})
    names = dict((x["name"], x) for x in comps)

    # 보험종류별 업계 합계(신계약 건수)
    class_totals = [
        {"id": "protection", "name": "보장성보험", "unit": "건",
         "value": round(sum((x["contracts"].get("protection") or 0) for x in comps), 0)},
        {"id": "savings", "name": "저축성보험", "unit": "건",
         "value": round(sum((x["contracts"].get("savings") or 0) for x in comps), 0)},
        {"id": "group", "name": "단체보험", "unit": "건",
         "value": round(sum((x["contracts"].get("group") or 0) for x in comps), 0)},
        {"id": "retirement", "name": "퇴직연금", "unit": "건",
         "value": round(sum((x["contracts"].get("retirement") or 0) for x in comps), 0)},
    ]
    class_totals.sort(key=lambda x: x["value"], reverse=True)
    total_all = sum(x["value"] for x in class_totals) or 1
    for x in class_totals:
        x["share"] = round(x["value"] / total_all * 100, 1)

    # 회사별 최다판매 보험종류 (신계약 건수 기준)
    per_company_top = []
    for x in comps:
        c = x["contracts"]
        parts = [(k, c.get(k) or 0) for k in ("protection", "savings", "group", "retirement")]
        k, v = max(parts, key=lambda kv: kv[1])
        tot = sum(p for _, p in parts) or 1
        label = {"protection": "보장성보험", "savings": "저축성보험",
                 "group": "단체보험", "retirement": "퇴직연금"}[k]
        per_company_top.append({"insurer": x["name"], "insurer_id": x["insurer_id"],
                                "class": label, "value": round(v, 0),
                                "share": round(v / tot * 100, 1), "total": round(tot, 0)})
    per_company_top.sort(key=lambda y: y["total"], reverse=True)

    return {
        "period": stats.get("period", {}),
        "source": stats.get("source", {}),
        "companies": comps,
        "rankings": {
            "contracts_personal": rank(comps, "contracts_personal", "건",
                                       "신계약 건수 — 개인보험",
                                       "Ⅳ-2 보험종류별 신계약의 개인보험 소계(건수). 보장성+저축성 계약 건수."),
            "premium_total": rank(comps, "premium_total", "백만원",
                                  "신계약 초회보험료 — 전체",
                                  "Ⅲ-1 보험종류별 수입보험료의 초회 합계(일반계정+특별계정). 신계약에서 처음 들어온 보험료."),
        },
        "class_totals": class_totals,
        "per_company_top": per_company_top,
        "class_rankings": {
            "protection": rank([{"name": x["name"], "insurer_id": x["insurer_id"],
                                 "v": (x["contracts"].get("protection") or 0)} for x in comps],
                               "v", "건", "보장성보험 신계약 — 회사별",
                               "Ⅳ-2 개인보험·보장성보험 건수(사망·질병·상해 등 보장성 계약).", limit=12),
            "savings": rank([{"name": x["name"], "insurer_id": x["insurer_id"],
                              "v": (x["contracts"].get("savings") or 0)} for x in comps],
                            "v", "건", "저축성보험 신계약 — 회사별",
                            "Ⅳ-2 개인보험·저축성보험 건수(연금·저축성 계약).", limit=12),
            "group": rank([{"name": x["name"], "insurer_id": x["insurer_id"],
                            "v": (x["contracts"].get("group") or 0)} for x in comps],
                          "v", "건", "단체보험 신계약 — 회사별",
                          "Ⅳ-2 단체보험 합계 건수.", limit=12),
        },
    }


def main() -> int:
    meta = load(DATA / "site" / "meta.json", {})
    insurers = meta.get("insurers") or []
    klia = load(DATA / "vendor" / "klia_sales_stats.json", {})
    knia = load(DATA / "vendor" / "knia_sales_stats.json", {})

    payload = {
        "schema": "letsinsu.sales_rankings.v1",
        "updated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "status": [],
    }
    if klia.get("tables"):
        life = build_life(klia, insurers)
        payload["life"] = life
        payload["status"].append({
            "indicator": "생명보험 신계약 건수·초회보험료(회사·보험종류)",
            "source": "생명보험협회 통계연보",
            "period": life["period"].get("label"),
            "state": "ok",
        })
    else:
        payload["status"].append({"indicator": "생명보험 판매실적", "state": "missing",
                                  "reason": "data/vendor/klia_sales_stats.json 없음"})

    if knia.get("tables"):
        payload["nonlife_raw"] = {"std_yymm": knia.get("std_yymm"),
                                  "titles": {k: v.get("title") for k, v in (knia.get("tables") or {}).items()}}
    payload["status"] += [
        {"indicator": "상품 단위 판매량(개별 상품 계약건수)",
         "source": "협회·금감원 공개 자료",
         "state": "unavailable",
         "reason": "상품별 판매실적은 보험사 자체 공시(형식 제각각·차단)에만 있고 협회 집계 표에는 없음. "
                   "보종(상품종류) 단위까지만 공개됨."},
        {"indicator": "손해보험 판매실적(종목별 보험료)",
         "source": "손해보험협회 손해보험통계",
         "state": "collecting" if not knia.get("tables") else "ok",
         "reason": None if knia.get("tables") else "해외 IP 차단 원천 — 맥(한국 IP) 수집기가 수집 중"},
        {"indicator": "보험다모아 인기·조회 순위",
         "source": "보험다모아",
         "state": "unavailable",
         "reason": "판매량이 아닌 보험료 비교 서비스. 조회 순위는 공개하지 않음."},
    ]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if "life" in payload:
        r = payload["life"]["rankings"]
        log(f"[판매실적] 생보 {payload['life']['period'].get('label')} · 회사 {len(payload['life']['companies'])}곳")
        for k, v in r.items():
            top = v["rows"][0] if v["rows"] else {}
            log(f"  {k}: 1위 {top.get('insurer')} {top.get('value')}{v['unit']} (표본 {v['sample']})")
        log(f"  보험종류별 1위: {payload['life']['class_totals'][0]['name']} "
            f"{payload['life']['class_totals'][0]['value']:,.0f}건")
    log(f"[판매실적] 저장: {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,}B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

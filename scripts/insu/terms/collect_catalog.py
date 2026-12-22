#!/usr/bin/env python3
"""보험사 공시실에서 '상품 × 판매기간' 약관 버전 카탈로그를 수집한다.

같은 상품도 판매기간(개정)마다 약관이 다르므로, 버전 단위로 행을 만든다.
출력
    data/terms/<insurer_id>.json   — 보험사별 전체 버전(화면이 필요할 때만 불러온다)
    data/terms/summary.json        — 보험사별 버전 수·기간·분야 분포·수집 상태(실측)

사용
    python3 scripts/insu/terms/collect_catalog.py                 # 어댑터가 있는 모든 보험사
    python3 scripts/insu/terms/collect_catalog.py insurer-001     # 특정 보험사
"""
from __future__ import annotations

import json
import sys
from datetime import date
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapters import ADAPTERS, BASES, EXTRA_NAMES, PAUSED, RUN_NOTES  # noqa: E402
from common import BLOCKED_SOURCES, CATALOG_DIR, DOCS_BLOCKED, DATA, PoliteClient, now_iso, topics_of  # noqa: E402


def version_id(r: dict) -> str:
    v = f"~{r['variant']}" if r.get("variant") else ""
    return f"{r.get('product_code') or r['product_name']}{v}:{r.get('sale_start') or '0000-00-00'}"


def compact(r: dict) -> dict:
    """화면·검색용 버전 행. 빈 값은 빼고, 같은 호스트의 GET 링크는 경로만 남긴다(base 로 복원)."""
    vid = version_id(r)
    r = {k: v for k, v in r.items() if v not in (None, "", [], {}) and k != "insurer_id"}   # 보험사는 파일 단위
    r["id"] = vid
    r["topics"] = topics_of(r.get("product_name", ""), r.get("category") or "", r.get("line") or "")
    docs = {}
    for kind, d in (r.get("docs") or {}).items():
        docs[kind] = "/" + d["url"].split("://", 1)[1].split("/", 1)[1] if set(d) == {"url"} else d
    if docs:
        r["docs"] = docs
    return r


def sale_date(value: str | None) -> date | None:
    """Return a real calendar date; source placeholders such as 0000-00-00 are unknown."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def merge_previous(path: Path, rows: list[dict]) -> list[dict]:
    """이전 수집에서 받아 둔 원문 상태(sha256·text_chars 등)를 같은 버전에 이어 붙인다."""
    if not path.exists():
        return rows
    prev = {v["id"]: v for v in json.loads(path.read_text(encoding="utf-8")).get("versions", [])}
    for r in rows:
        p = prev.get(r["id"])
        if p and p.get("fetched"):
            r["fetched"] = p["fetched"]
    return rows


def insurer_summary(cat: dict) -> dict:
    rows = cat["versions"]
    starts = sorted(d.isoformat() for r in rows if (d := sale_date(r.get("sale_start"))))
    products = {(r.get("product_code") or r["product_name"]) for r in rows}
    topic_counts = Counter(t for r in rows for t in r.get("topics", []))
    date_searchable = 0
    undated = 0
    invalid_range = 0
    for row in rows:
        start = sale_date(row.get("sale_start"))
        end = sale_date(row.get("sale_end"))
        if not start:
            undated += 1
        elif row.get("sale_end") and not end:
            invalid_range += 1
        elif end and end < start:
            invalid_range += 1
        elif not end and not row.get("on_sale"):
            # A blank end date is an open interval only when the source marked it on sale.
            invalid_range += 1
        else:
            date_searchable += 1
    return {
        "insurer": cat["insurer"], "status": "collected", "collected_at": cat.get("collected_at"),
        "versions": len(rows), "products": len(products),
        "on_sale": sum(1 for r in rows if r.get("on_sale")),
        "with_terms_pdf": sum(1 for r in rows if "terms" in (r.get("docs") or {})),
        "fetched_terms": sum(1 for r in rows if (r.get("fetched") or {}).get("terms")),
        "date_searchable": date_searchable,
        "undated_versions": undated,
        "invalid_periods": invalid_range,
        "earliest_sale_start": starts[0] if starts else None,
        "latest_sale_start": starts[-1] if starts else None,
        "topics": dict(topic_counts.most_common()),
        "file": f"data/terms/{cat['insurer_id']}.json",
        **({"partial": True} if cat.get("partial") else {}),
        **({"docs_blocked": DOCS_BLOCKED[cat["insurer_id"]]} if cat["insurer_id"] in DOCS_BLOCKED else {}),
    }


def refresh_summary(http_stats: dict | None = None) -> dict:
    """data/terms/insurer-*.json 파일에서 요약을 다시 계산한다(실측, 여러 스크립트가 써도 일관)."""
    providers = {p["id"]: p for p in json.loads((DATA / "provider_catalog.json").read_text(encoding="utf-8"))["providers"]}
    path = CATALOG_DIR / "summary.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    ins = {}
    for iid, p in providers.items():
        f = CATALOG_DIR / f"{iid}.json"
        if f.exists():
            ins[iid] = insurer_summary(json.loads(f.read_text(encoding="utf-8")))
            err = (old.get("insurers", {}).get(iid) or {}).get("last_error")
            if err:
                ins[iid]["last_error"] = err
        elif iid in BLOCKED_SOURCES:
            ins[iid] = {"insurer": p["insurer"], "status": "blocked", "reason": BLOCKED_SOURCES[iid],
                        "official_url": p.get("official_url")}
        elif iid in ADAPTERS:  # 어댑터는 있으나 체크포인트로 이어 받는 중(요청 제한 등)
            ins[iid] = {"insurer": p["insurer"], "status": "in_progress", "official_url": p.get("official_url"),
                        **({"note": RUN_NOTES[iid].get("note")} if RUN_NOTES.get(iid, {}).get("note") else {})}
        else:
            ins[iid] = {"insurer": p["insurer"], "status": "adapter_pending", "official_url": p.get("official_url")}
    summary = {
        "schema": "letsinsu.terms_summary.v1", "updated_at": now_iso(),
        "totals": {
            "insurers_collected": sum(1 for v in ins.values() if v.get("status") == "collected"),
            "insurers_blocked": sum(1 for v in ins.values() if v.get("status") == "blocked"),
            "insurers_in_progress": sum(1 for v in ins.values() if v.get("status") == "in_progress"),
            "insurers_pending": sum(1 for v in ins.values() if v.get("status") == "adapter_pending"),
            "versions": sum(v.get("versions", 0) for v in ins.values()),
            "products": sum(v.get("products", 0) for v in ins.values()),
            "fetched_terms": sum(v.get("fetched_terms", 0) for v in ins.values()),
            "date_searchable": sum(v.get("date_searchable", 0) for v in ins.values()),
            "undated_versions": sum(v.get("undated_versions", 0) for v in ins.values()),
            "invalid_periods": sum(v.get("invalid_periods", 0) for v in ins.values()),
        },
        "insurers": ins,
        "http_last_run": http_stats if http_stats is not None else old.get("http_last_run"),
    }
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str]) -> int:
    providers = {p["id"]: p for p in json.loads((DATA / "provider_catalog.json").read_text(encoding="utf-8"))["providers"]}
    targets = argv or list(ADAPTERS)
    CATALOG_DIR.mkdir(parents=True, exist_ok=True)
    errors: dict[str, str] = {}

    client = PoliteClient()
    for iid in targets:
        name = providers.get(iid, {}).get("insurer") or EXTRA_NAMES.get(iid, iid)
        if iid in PAUSED:
            print(f"[쉼] {name}: {PAUSED[iid]}")
            continue
        if iid not in ADAPTERS:
            print(f"[skip] {name}: 어댑터 없음")
            continue
        try:
            rows = [compact(r) for r in ADAPTERS[iid](client, lambda m: print("  ", m, flush=True))]
        except Exception as e:  # noqa: BLE001 — 실패는 기록만 하고 이전 카탈로그는 보존
            print(f"[error] {name}: {type(e).__name__}: {e}")
            errors[iid] = f"{now_iso()} {type(e).__name__}: {str(e)[:200]}"
            continue
        if not rows:
            print(f"[warn] {name}: 0건 — 이전 카탈로그를 덮어쓰지 않음")
            continue
        nameless = [r for r in rows if not r.get("product_name")]
        if nameless:
            print(f"[warn] {name}: 상품명 없는 행 {len(nameless)}개 제외")
            rows = [r for r in rows if r.get("product_name")]
        # 같은 버전 id 중복 제거(공시실이 같은 행을 두 번 내주는 경우)
        uniq = {}
        for r in rows:
            uniq.setdefault(r["id"], r)
        rows = sorted(uniq.values(), key=lambda r: (r["product_name"], r.get("sale_start") or ""))
        path = CATALOG_DIR / f"{iid}.json"
        rows = merge_previous(path, rows)
        path.write_text(json.dumps({
            "schema": "letsinsu.terms_catalog.v1", "insurer_id": iid, "insurer": name,
            "source": providers.get(iid, {}).get("official_url"), "collected_at": now_iso(),
            "base": BASES.get(iid),
            **({"partial": True} if RUN_NOTES.get(iid, {}).get("partial") else {}),
            "count": len(rows), "versions": rows,
        }, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

        info = insurer_summary(json.loads(path.read_text(encoding="utf-8")))
        print(f"[ok] {name}: 버전 {info['versions']} · 상품 {info['products']} · "
              f"{info['earliest_sale_start']} ~ {info['latest_sale_start']}")

    summary = refresh_summary(client.stats)
    for iid, err in errors.items():
        if iid in summary["insurers"]:   # 회사 목록에 아직 없는 곳은 요약에도 없다
            summary["insurers"][iid]["last_error"] = err
    (CATALOG_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("totals:", summary["totals"], "http:", client.stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

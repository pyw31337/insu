#!/usr/bin/env python3
"""보험사별 수집 현황(커버리지) 공개용 JSON — data/site/coverage.json.

모든 수치는 저장소에 있는 실측 파일에서 읽는다(RULE #75): 상품 수는 data/site/meta.json,
원문 문서 수는 data/insu_collection_stats.json, 가입일 매칭 카탈로그와 수집 불가 사유는
data/terms/summary.json, 공식 공시실 주소는 data/provider_catalog.json.
"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
J = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))

STATUS_LABEL = {
    "collected": "가입일별 약관 수집 완료",
    "in_progress": "수집 진행 중",
    "blocked": "자동 수집 불가(공식 공시실 안내)",
    "adapter_pending": "수집 준비 중(공식 공시실 안내)",
}


def main() -> None:
    meta, stats = J("data/site/meta.json"), J("data/insu_collection_stats.json")
    terms, prov = J("data/terms/summary.json"), J("data/provider_catalog.json")
    prod = {i["id"]: i for i in meta["insurers"]}
    docs_by_name = stats["documents"]["by_insurer"]
    prov_by_id = {p["id"]: p for p in prov["providers"]}
    rows = []
    for iid, t in terms["insurers"].items():
        name = t["insurer"]
        p = prod.get(iid)
        rows.append({
            "id": iid, "name": name,
            "has_products": bool(p),
            "products": (p or {}).get("products", 0),
            "documents": docs_by_name.get(name, 0),
            "terms_status": t["status"],
            "terms_status_label": STATUS_LABEL.get(t["status"], t["status"]),
            "terms_versions": t.get("versions") or 0,
            "reason": t.get("reason") or t.get("note") or "",
            "official_url": t.get("official_url") or prov_by_id.get(iid, {}).get("official_url", ""),
        })
    rows.sort(key=lambda r: (-r["products"], -r["documents"], r["name"]))
    tot = {
        "providers": len(rows),
        "with_products": sum(1 for r in rows if r["has_products"]),
        "terms_collected": sum(1 for r in rows if r["terms_status"] == "collected"),
        "blocked": sum(1 for r in rows if r["terms_status"] == "blocked"),
        "pending": sum(1 for r in rows if r["terms_status"] in ("adapter_pending", "in_progress")),
        "products": meta["counts"]["products"], "versions": meta["counts"]["versions"],
        "documents": meta["counts"]["documents"],
    }
    out = {
        "schema": "letsinsu.coverage.v1",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "basis": {"meta": meta.get("updated_at"), "stats": stats.get("updated_at"), "terms": terms.get("updated_at")},
        "totals": tot, "insurers": rows,
        "policy_note": "수집은 각 사이트의 robots.txt와 이용 조건을 지키며, 접근 통제를 우회하지 않습니다. 수집하지 못하는 보험사는 공식 공시실로 안내합니다.",
    }
    (ROOT / "data/site/coverage.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(tot)


if __name__ == "__main__":
    main()

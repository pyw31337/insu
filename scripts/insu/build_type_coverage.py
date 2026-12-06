#!/usr/bin/env python3
"""보종별 실제 수집 커버리지 계산 — data/insu_type_coverage.json.

보종 사전(all_insurance_categories_db.json)의 keywords 로 실제 수집된
상품 카탈로그(data/insu_products/*.json)와 공시문서 색인(insu_document_index.json)을
매칭해, 각 보종에서 지금 바로 내려볼 수 있는 상품·문서가 몇 건인지 실측한다.

가짜 수치 금지(RULE #75): 이 파일의 모든 숫자는 위 두 실데이터에서 센 값이다.

사용
    python3 scripts/insu/build_type_coverage.py
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = DATA / "insu_type_coverage.json"
KIND_LABEL = {"policy_terms": "약관", "business_method": "사업방법서",
              "product_summary": "상품요약서", "product_description": "상품설명서"}


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def main() -> int:
    cats = load(DATA / "all_insurance_categories_db.json", {}).get("categories") or []
    docs = load(DATA / "insu_document_index.json", {}).get("documents") or []
    index = load(DATA / "insu_products_index.json", {})

    products: list[dict] = []
    for row in index.get("insurers") or []:
        f = DATA / "insu_products" / f"{row['id']}.json"
        d = load(f, {})
        for p in d.get("products") or []:
            versions = p.get("versions") or []
            if not versions:
                continue
            latest = max(versions, key=lambda v: v.get("sale_start") or "")
            docs_in = latest.get("docs") or []
            products.append({
                "insurer": row["insurer"], "insurer_id": row["id"],
                "code": p.get("code"), "name": p.get("name"),
                "group": p.get("group"), "kind": p.get("kind"),
                "versions": len(versions),
                "latest_start": latest.get("sale_start"),
                "status": latest.get("status"),
                "doc": docs_in[0] if docs_in else None,
            })
    print(f"상품 {len(products)}건 · 문서 {len(docs)}건 로드")

    out = {"schema": "letsinsu.type_coverage.v1",
           "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "counts": {"categories": len(cats), "products": len(products), "documents": len(docs)},
           "categories": []}

    for c in cats:
        keys = [k for k in (c.get("keywords") or []) if k]
        name = c.get("name") or ""
        if not keys:
            keys = [name]
        matched = [p for p in products
                   if any(k in (p["name"] or "") or k in (p["group"] or "") or k in (p["kind"] or "")
                          for k in keys)]
        # 보험사별 대표 1건씩만 샘플로 (같은 상품명 중복 제거)
        seen: set[tuple] = set()
        samples = []
        for p in sorted(matched, key=lambda x: (x["latest_start"] or ""), reverse=True):
            key = (p["insurer"], p["name"])
            if key in seen:
                continue
            seen.add(key)
            samples.append({"insurer": p["insurer"], "insurer_id": p["insurer_id"],
                            "name": p["name"], "code": p["code"], "group": p["group"],
                            "status": p["status"], "latest_start": p["latest_start"],
                            "versions": p["versions"], "doc": p["doc"]})
            if len(samples) >= 10:
                break
        by_ins = Counter(p["insurer"] for p in matched)

        dmatched = [d for d in docs
                    if not d.get("low_value")
                    and any(k in ((d.get("title") or "") + " " + (d.get("product_name") or ""))
                            for k in keys)]
        doc_samples = []
        for d in sorted(dmatched, key=lambda x: (x.get("indexed_at") or ""), reverse=True)[:8]:
            doc_samples.append({"insurer": d.get("insurer"), "title": d.get("title"),
                                "kind": d.get("doc_kind"),
                                "kind_label": KIND_LABEL.get(d.get("doc_kind"), "문서"),
                                "text_url": d.get("text_url"), "source_url": d.get("source_url"),
                                "text_chars": d.get("text_chars"), "indexed_at": d.get("indexed_at")})
        out["categories"].append({
            "id": c["id"], "name": c["name"], "short": c.get("short"),
            "products": len(matched), "versions": sum(p["versions"] for p in matched),
            "documents": len(dmatched),
            "insurers": [{"insurer": k, "products": v} for k, v in by_ins.most_common()],
            "insurer_count": len(by_ins),
            "samples": samples,
            "doc_samples": doc_samples,
        })

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for r in out["categories"]:
        print(f"  {r['name']}: 상품 {r['products']} · 판매기간 {r['versions']} · 문서 {r['documents']} · 보험사 {r['insurer_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

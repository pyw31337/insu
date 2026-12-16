#!/usr/bin/env python3
"""보종별 커버리지 재집계 — data/insu_type_coverage.json.

모집단은 **화면 상품**이다. 원본 카탈로그(data/insu_products/*.json)의 행을
키워드로 다시 세지 않는다. 그 모집단은 화면과 다르다: 원본 행은 같은 상품의
상품코드·이름 변형이 따로 있고 한 상품이 여러 보종 키워드에 겹쳐 잡히지만,
화면 상품(build_site_v3.py 산출 data/site/list/all.json)은 보험사+정규화
상품명으로 묶인 그룹 하나를 한 상품으로 세고 classify() 로 보종 하나에만
넣는다(암·뇌심장은 3대 진단비 안의 구획 sec 으로 남는다).

그래서 이 스크립트는 build_site_v3.py **뒤에** 실행해 화면 상품 목록을
보종별로 다시 세고, 홈 타일 원천인 data/site/cats.json·meta.json 수치와
어긋나면 쓰지 않고 실패한다. 홈 타일 원천은 그대로 cats.json 이다 —
이 파일로 바꾸지 않는다. 문서 수는 cats.json 의 고유 원문(sha) 수이며
키워드로 문서 색인을 다시 세지 않는다.

사용
    python3 scripts/insu/build_site_v3.py
    python3 scripts/insu/build_type_coverage.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SITE = DATA / "site"
OUT = DATA / "insu_type_coverage.json"


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"화면 데이터 없음/깨짐: {path.relative_to(ROOT)} ({exc})") from exc


def rows_for(products: list[dict], cat: dict) -> list[dict]:
    # 접힌 보종(암·뇌심장)은 화면 목록에서 c 가 아니라 sec 으로 구분된다.
    if cat.get("hidden"):
        return [p for p in products if p.get("sec") == cat["id"]]
    return [p for p in products if p.get("c") == cat["id"]]


def main() -> int:
    products = load(SITE / "list" / "all.json")
    cats = load(SITE / "cats.json")
    meta = load(SITE / "meta.json")
    if not isinstance(products, list) or not isinstance(cats, list):
        raise SystemExit("화면 데이터 형식 오류: list/all.json·cats.json 은 배열이어야 한다")
    meta_counts = meta.get("counts") or {}

    categories = []
    errors = []
    for cat in cats:
        rows = rows_for(products, cat)
        versions = sum(int(p.get("v") or 0) for p in rows)
        by_insurer = Counter(p.get("in") or "" for p in rows)
        insurer_count = len({p.get("i") for p in rows if p.get("i")})
        # 홈 타일(cats.json)과 같은 모집단인지 대조한다. 어긋나면 낡은 화면
        # 데이터로 만든 수치이므로 덮어쓰지 않는다.
        for label, got, want in (
            ("products", len(rows), cat.get("products")),
            ("versions", versions, cat.get("versions")),
            ("insurer_count", insurer_count, cat.get("insurer_count")),
        ):
            if got != want:
                errors.append(f"{cat['id']}.{label}: 화면 목록 {got} != cats.json {want}")
        doc_links = {
            (s.get("insurer_id"), s.get("name")): s.get("doc") or ""
            for s in cat.get("samples") or []
        }
        samples = []
        seen = set()
        for p in sorted(rows, key=lambda x: (x.get("d") or "", x.get("in") or "", x.get("n") or ""), reverse=True):
            key = (p.get("i"), p.get("n"))
            if key in seen:
                continue
            seen.add(key)
            samples.append({
                "insurer": p.get("in"), "insurer_id": p.get("i"),
                "name": p.get("n"), "key": p.get("k"),
                "status": p.get("st"), "latest_start": p.get("d") or "",
                "versions": int(p.get("v") or 0),
                "doc": doc_links.get(key, ""),
            })
            if len(samples) >= 10:
                break
        row = {
            "id": cat["id"], "name": cat.get("name"), "short": cat.get("short"),
            "products": len(rows), "versions": versions,
            "documents": cat.get("docs"), "doc_basis": cat.get("doc_basis") or "고유 원문 문서",
            "insurers": [{"insurer": k, "products": v} for k, v in by_insurer.most_common()],
            "insurer_count": insurer_count,
            "samples": samples,
            "doc_samples": cat.get("doc_samples") or [],
        }
        if cat.get("hidden"):
            row["hidden"] = True
            row["merged_into"] = cat.get("merged_into")
            row["scope"] = cat.get("scope")
        categories.append(row)

    categorized = sum(1 for p in products if p.get("c") not in (None, "", "other"))
    counts = {
        "categories": len(cats),
        "categories_visible": sum(1 for c in cats if not c.get("hidden")),
        "products": len(products),
        "categorized": categorized,
        "other": len(products) - categorized,
        "versions": sum(int(p.get("v") or 0) for p in products),
        "documents": meta_counts.get("documents"),
        "indexed_docs": meta_counts.get("indexed_docs"),
        "insurers": len({p.get("i") for p in products if p.get("i")}),
    }
    for label in ("products", "categorized", "versions", "insurers"):
        if counts[label] != meta_counts.get(label):
            errors.append(f"counts.{label}: 화면 목록 {counts[label]} != meta.json {meta_counts.get(label)}")
    if errors:
        print("type_coverage 재집계 중단 — 화면 데이터와 어긋남:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    out = {
        "schema": "letsinsu.type_coverage.v2",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_updated_at": meta.get("updated_at"),
        "population": {
            "basis": "screen_products",
            "source": "data/site/list/all.json",
            "built_by": "scripts/insu/build_site_v3.py",
            "grouping": "보험사+정규화 상품명 그룹 1개 = 상품 1개",
            "classification": "build_site_v3 classify() 보종 1개 (암·뇌심장은 critical_illness 구획 sec)",
            "home_tile_source": "data/site/cats.json",
            "note": "원본 카탈로그 행·키워드 중복 집계가 아니다. 홈 타일 원천은 cats.json 그대로다.",
        },
        "counts": counts,
        "categories": categories,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"화면 상품 {counts['products']}건 (분류 {counts['categorized']} · 기타 {counts['other']}) · 판매기간 {counts['versions']}건")
    for r in categories:
        print(f"  {r['name']}: 상품 {r['products']} · 판매기간 {r['versions']} · 문서 {r['documents']} · 보험사 {r['insurer_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

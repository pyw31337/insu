#!/usr/bin/env python3
"""공시 원문 색인 재구축 — 기존 273건 + 이번에 새로 받은 약관·요약서를 합친다.

- 텍스트가 곧 근거: data/insu/document_text/<sha>.txt 가 있는 문서만 색인한다.
- 기존 색인(insu_document_index.json)의 항목은 그대로 보존하고(중복 sha 제외),
  새 항목에는 보험사·상품명·판매기간·문서종류·버전일자를 붙인다.
- 산출물: data/insu_document_index.json, data/insu_collection_stats.json

사용
    python3 scripts/insu/build_index.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from index_repair import quality_counts, repair, url_owners  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
TEXT_DIR = DATA / "insu" / "document_text"
NEW_DOCS = DATA / "insu" / "new_documents.json"
INDEX = DATA / "insu_document_index.json"
STATS = DATA / "insu_collection_stats.json"
# 원문 텍스트의 본 저장소는 Cloudflare R2 다(2026-12-18 이전). insu-archive 브랜치는
# 텍스트가 628MB/8,867건으로 커지며 `git fetch --depth 1` 조차 HTTP 413 이 나 레거시 읽기 전용으로 둔다.
R2_PUBLIC = "https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text"
ARCHIVE_RAW = R2_PUBLIC  # 하위 호환 이름(색인의 text_url/archive_raw_url 이 쓰는 값)
LEGACY_ARCHIVE_RAW = "https://raw.githubusercontent.com/pyw31337/insu/insu-archive/insu/document_text"

KIND_LABEL = {"policy_terms": "보험약관", "business_method": "사업방법서",
              "product_summary": "상품요약서", "product_description": "상품설명서"}


def load(p: Path, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def clean_title(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


ALIASES = {"NH농협손해보험": "NH손해보험", "농협손해보험": "NH손해보험", "NH농협생명": "농협생명",
           "신한라이프생명": "신한라이프", "BNP파리바카디프생명": "카디프생명", "iM라이프": "iM라이프생명",
           "교보라이프플래닛생명": "교보생명"}


def fill_insurer_from_text(docs: dict, providers: list[dict]) -> int:
    """보험사 귀속이 비어 있는 문서를 제목·요약의 보험사명으로 복원한다(별칭 포함)."""
    by_name = {p["insurer"]: p for p in providers}
    fixed = 0
    for d in docs.values():
        if d.get("insurer"):
            continue
        hay = " ".join([d.get("title") or "", d.get("file_name") or "", (d.get("snippet") or "")[:600]])
        hit = None
        for alias, real in ALIASES.items():
            if alias in hay:
                hit = by_name.get(real)
                break
        if not hit:
            for name, p in sorted(by_name.items(), key=lambda kv: -len(kv[0])):
                if name in hay:
                    hit = p
                    break
        if hit:
            d["insurer"] = hit["insurer"]
            d["insurer_id"] = hit["id"]
            fixed += 1
    return fixed


def main() -> int:
    existing = load(INDEX, {})
    old_docs = existing.get("documents") or []
    new_raw = load(NEW_DOCS, {}).get("documents") or []

    docs: dict[str, dict] = {}
    for d in old_docs:
        sha = d.get("sha256")
        if not sha:
            continue
        docs[sha] = {**d, "origin": d.get("origin", "legacy-archive")}

    added = 0
    for d in new_raw:
        sha = d.get("sha256")
        if not sha:
            continue
        if not (TEXT_DIR / f"{sha}.txt").exists() and not d.get("text_chars"):
            continue
        name = clean_title(d.get("product_name") or "")
        kind = d.get("doc_kind")
        label = KIND_LABEL.get(kind, "문서")
        date = d.get("sale_start") or ""
        title = " · ".join(x for x in [name, label, date] if x) or clean_title(d.get("title") or "")
        entry = {
            "sha256": sha,
            "title": title[:180],
            "file_name": (d.get("title") or "")[:180],
            "format": d.get("format") or "pdf",
            "extractor": d.get("extractor"),
            "text_chars": d.get("text_chars") or 0,
            "truncated": d.get("truncated", False),
            "bytes": d.get("bytes"),
            "low_value": d.get("low_value", False),
            "text_quality": d.get("text_quality"),
            "document_kinds": [kind] if kind else ["unclassified"],
            "insurer_id": d.get("insurer_id"),
            "insurer": d.get("insurer"),
            "product_name": name or None,
            "product_code": d.get("product_code"),
            "product_group": d.get("product_group"),
            "doc_kind": kind,
            "sale_start": d.get("sale_start"),
            "sale_end": d.get("sale_end"),
            "version_status": d.get("version_status"),
            "source_url": d.get("source_url"),
            "source_system": d.get("source_system"),
            "text_url": f"{ARCHIVE_RAW}/{sha}.txt",
            "indexed_at": d.get("indexed_at"),
            "origin": d.get("origin") or "daily-harvest",
        }
        if sha in docs:
            # 기존 항목이 있으면 새 메타데이터로 보강
            docs[sha].update({k: v for k, v in entry.items() if v not in (None, "")})
        else:
            docs[sha] = entry
            added += 1

    rows = sorted(docs.values(), key=lambda d: (1 if not d.get("insurer") else 0,
                                                d.get("insurer") or "",
                                                d.get("product_name") or "",
                                                d.get("sale_start") or ""))
    providers = load(DATA / "provider_catalog.json", {}).get("providers") or []
    # 차단·안내 페이지만 담긴 짧은 문서는 색인 품질을 위해 제외 표시
    for d in docs.values():
        t = (d.get("title") or "") + " " + (d.get("file_name") or "")
        if (d.get("text_chars") or 0) < 800 and any(k in t for k in ("해외 접속 제한", "접속이 제한", "Access Denied", "페이지를 찾을 수", "오류 안내")):
            d["low_value"] = True
    fixed = fill_insurer_from_text(docs, providers)
    repaired = repair(rows, url_owners())
    if repaired:
        print("색인 점검:", json.dumps(dict(repaired), ensure_ascii=False))
    if fixed or repaired["insurer"]:
        rows = sorted(docs.values(), key=lambda d: (1 if not d.get("insurer") else 0,
                                                    d.get("insurer") or "",
                                                    d.get("product_name") or "",
                                                    d.get("sale_start") or ""))
    kinds = Counter()
    for d in rows:
        for k in d.get("document_kinds") or []:
            kinds[k] += 1
    by_ins = Counter((d.get("insurer") or "미상") for d in rows)
    payload = {
        "schema": "letsinsu.document_index.v3",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "r2:letsinsu-text/archive/document_text",
        "archive": {
            "storage": "cloudflare-r2",
            "bucket": "letsinsu-text",
            "path_template": "archive/document_text/{sha256}.txt",
            "base_raw_url": R2_PUBLIC,
            "legacy_branch": "insu-archive",
            "legacy_base_raw_url": LEGACY_ARCHIVE_RAW,
            "pull_command": "python3 scripts/insu/pull_archive.py",
            "note": "main 에는 텍스트가 없다(.gitignore). 원문은 R2 공개 URL(위 base_raw_url) 또는 "
                    "pull_command 로 받는다. insu-archive 브랜치는 동결된 레거시 사본이다.",
        },
        "count": len(rows),
        "counts": {
            "documents": len(rows),
            "with_insurer": sum(1 for d in rows if d.get("insurer")),
            "text_extracted": sum(1 for d in rows if d.get("text_chars")),
            "low_value": sum(1 for d in rows if d.get("low_value")),
            **quality_counts(rows),
            "with_product": sum(1 for d in rows if d.get("product_name")),
            "total_text_chars": sum(d.get("text_chars") or 0 for d in rows),
            "kinds": dict(kinds),
            "by_insurer": dict(by_ins),
        },
        "documents": rows,
    }
    # 다른 에이전트가 git 없이도 원문을 찾도록 문서별 경로·raw URL 을 명시한다.
    for d in rows:
        sha = d.get("sha256")
        d["text_path"] = f"insu/document_text/{sha}.txt"
        d["archive_raw_url"] = f"{ARCHIVE_RAW}/{sha}.txt"
        if d.get("origin") == "manual":       # 직접 받은 문서는 저장소에 텍스트가 있다(import_manual_docs.py)
            d["archive_raw_url"] = f"https://raw.githubusercontent.com/pyw31337/insu/main/data/insu/manual_text/{sha}.txt"
        if d.get("text_pack"):                # 텍스트가 저장소 묶음에 있다 — 아직 열리지 않는 R2 주소를 적지 않는다
            d.pop("archive_raw_url")
            d.pop("text_url", None)
            continue
        d["text_url"] = d["archive_raw_url"]
        if sha:
            d["archive_legacy_url"] = f"{LEGACY_ARCHIVE_RAW}/{sha}.txt"
    INDEX.write_text(json.dumps(payload, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")

    products = load(DATA / "insu_products_index.json", {})
    covered = {d.get("insurer_id") for d in rows if d.get("insurer_id")}
    stats = {
        "schema": "letsinsu.collection_stats.v1",
        "updated_at": payload["updated_at"],
        "documents": payload["counts"],
        "products": products.get("counts") or {},
        "providers_total": len(providers),
        "providers_with_products": len({r["id"] for r in (products.get("insurers") or [])}),
        "providers_with_text": len(covered),
        "providers_without_text": sorted(p["insurer"] for p in providers if p["id"] not in covered),
        "new_in_this_build": added,
        "sources": products.get("sources") or [],
    }
    STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in payload["counts"].items() if k not in ("by_insurer", "kinds")}, ensure_ascii=False))
    print("kinds:", json.dumps(dict(kinds), ensure_ascii=False))
    print("by_insurer:", json.dumps(dict(by_ins), ensure_ascii=False))
    print(f"+{added} 새 문서 · 색인 {len(rows)}건 → {INDEX}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

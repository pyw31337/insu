#!/usr/bin/env python3
"""Offline consistency check for the insurer × product × sale-period catalogs."""
from __future__ import annotations

import json
import os
from collections import Counter

from collect_catalog import insurer_summary
from common import CATALOG_DIR, WORK_DIR, raw_root, vault_root


MAX_MISSING_TEXT = 10   # VAULT_POLICY.md 건강 검사 기준과 같다


def check_fetched_files() -> list:
    """카탈로그 fetched 해시의 raw PDF와 text 실존 검사. 볼트 경로가 없으면 경고만 하고 건너뛴다.

    볼트 운영 규칙(2026-12-23): 다시 받을 수 있는 원본 PDF 는 14일 뒤 지워질 수 있으므로 raw 누락은 알리기만 한다.
    text 는 남겨 두는 자료다. 몇 건 빠지면 알리고, 10건을 넘으면 볼트 손상으로 보고 실패시켜 게시를 멈춘다.
    """
    if vault_root() is None and not os.environ.get("INSU_TERMS_WORK_DIR") \
            and not os.environ.get("INSU_TERMS_RAW_DIR"):
        print(f"⚠ 볼트 경로 없음 — fetched raw/text 실존 검사 건너뜀 (작업 경로 {WORK_DIR})")
        return []
    if not WORK_DIR.exists():
        return [f"볼트 작업 경로 없음: {WORK_DIR}"]
    errors, no_raw, no_text = [], [], []
    raw = raw_root()
    for path in sorted(CATALOG_DIR.glob("insurer-*.json")):
        cat = json.loads(path.read_text(encoding="utf-8"))
        iid = cat.get("insurer_id", path.stem)
        for v in cat["versions"]:
            for kind, info in (v.get("fetched") or {}).items():
                sha = (info or {}).get("sha256")
                if not sha:
                    errors.append(f"{iid} {v['id']} fetched.{kind} sha256 없음")
                    continue
                if not (raw / f"{sha}.pdf").exists():
                    no_raw.append(f"{iid} {v['id']} {kind} {sha}")
                if not (WORK_DIR / "text" / f"{sha}.txt").exists():
                    no_text.append(f"{iid} {v['id']} {kind} {sha}")
    if no_raw:
        print(f"⚠ 원본 PDF 없음 {len(no_raw)}건(보관 기간이 지나 지워졌을 수 있음). 예: {no_raw[0]}")
    if len(no_text) > MAX_MISSING_TEXT:
        errors.append(f"텍스트 없음 {len(no_text)}건 — 볼트 손상 의심. 예: {no_text[0]}")
    else:
        for row in no_text:
            print(f"⚠ 텍스트 없음: {row}")
    return errors


def main() -> int:
    summary_path = CATALOG_DIR / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    errors += check_fetched_files()
    actual_totals = Counter()
    for iid, expected in summary.get("insurers", {}).items():
        if expected.get("status") != "collected":
            continue
        path = CATALOG_DIR / f"{iid}.json"
        if not path.exists():
            errors.append(f"{iid}: collected but catalog file is missing")
            continue
        catalog = json.loads(path.read_text(encoding="utf-8"))
        rows = catalog.get("versions")
        if not isinstance(rows, list) or catalog.get("count") != len(rows):
            errors.append(f"{iid}: catalog count does not match its version rows")
            continue
        ids = [row.get("id") for row in rows]
        duplicates = [key for key, n in Counter(ids).items() if not key or n > 1]
        if duplicates:
            errors.append(f"{iid}: {len(duplicates)} duplicate or empty version IDs")
        observed = insurer_summary(catalog)
        for field in ("versions", "products", "date_searchable", "undated_versions", "invalid_periods"):
            if expected.get(field, 0) != observed.get(field, 0):
                errors.append(f"{iid}: summary {field}={expected.get(field, 0)} but catalog has {observed.get(field, 0)}")
        for field in ("versions", "products", "date_searchable", "undated_versions", "invalid_periods", "fetched_terms"):
            actual_totals[field] += observed.get(field, 0)
        print(f"{iid}: {observed['versions']:,} versions; {observed['date_searchable']:,} date-searchable; "
              f"{observed['undated_versions']:,} undated; {observed['invalid_periods']:,} invalid ranges")

    for field, total in actual_totals.items():
        if summary.get("totals", {}).get(field, 0) != total:
            errors.append(f"totals.{field}: summary={summary.get('totals', {}).get(field, 0)} but catalogs={total}")
    if errors:
        print("catalog validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("catalog counts, version IDs, and date-quality summaries agree")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Offline consistency check for the insurer × product × sale-period catalogs."""
from __future__ import annotations

import json
from collections import Counter

from collect_catalog import insurer_summary
from common import CATALOG_DIR


def main() -> int:
    summary_path = CATALOG_DIR / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    errors: list[str] = []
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

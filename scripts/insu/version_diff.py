#!/usr/bin/env python3
"""Detect official-document changes by content hash, without interpreting text."""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "insu"
LOG = DATA / "source_fetch_log.json"
OUT = DATA / "policy_change_log.json"

def run():
    current = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {"items": []}
    previous = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"latest": {}}
    latest = previous.get("latest", {})
    # 변경 이력은 덮어쓰지 않고 누적한다(최근 500건). 같은 id가 한 로그에 여러 번
    # 나오면 마지막 행만 본다 — 중간 해시와의 비교로 가짜 CHANGED가 생기지 않게.
    changes = list(previous.get("changes") or [])
    before = len(changes)
    rows = {}
    for row in current.get("items", []):
        if row.get("id") and row.get("sha256"):
            rows[row["id"]] = row
    for row in rows.values():
        key, digest = row.get("id"), row.get("sha256")
        if not key or not digest: continue
        kind = "NEW" if key not in latest else ("CHANGED" if latest[key] != digest else "UNCHANGED")
        if kind != "UNCHANGED": changes.append({"id": key, "kind": kind, "old_sha256": latest.get(key), "new_sha256": digest, "detected_at": datetime.now(timezone.utc).isoformat(), "source_url": row.get("url")})
        latest[key] = digest
    OUT.write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(), "latest": latest, "changes": changes[-500:]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"insurance version changes: {len(changes) - before} new, {len(changes[-500:])} kept")

if __name__ == "__main__": run()

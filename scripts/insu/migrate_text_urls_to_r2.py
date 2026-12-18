#!/usr/bin/env python3
"""원문 텍스트 주소를 GitHub insu-archive → Cloudflare R2 로 바꾼다(데이터 파일 내 문자열 치환).

2026-12-18: `insu-archive` 브랜치가 628MB/8,867건으로 커져 `git fetch --depth 1` 조차
HTTP 413 으로 막혔다. 원문 텍스트의 본 저장소를 R2 버킷 `letsinsu-text`
(`archive/document_text/<sha256>.txt`, 공개: pub-20fe4e60828440bda576eb7483739b9a.r2.dev)
로 옮기고, 사이트·색인에 박혀 있던 raw.githubusercontent 주소를 R2 주소로 바꾼다.

- 치환 대상 키: JSON 문자열 안의 URL 뿐이다 — 파일 전체에서 정확한 접두사만 바꾼다.
- 원본은 `--backup` 디렉터리에 보관하지 않고 git 이력이 대신한다(같은 파일이 커밋됨).

사용
    python3 scripts/insu/migrate_text_urls_to_r2.py --dry-run
    python3 scripts/insu/migrate_text_urls_to_r2.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

OLD = "https://raw.githubusercontent.com/pyw31337/insu/insu-archive/insu/document_text"
NEW = "https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text"
# 예전 형식(재구축 스크립트가 만든 .../insu-archive/insu)도 함께 잡는다.
PATTERNS = [
    (re.compile(re.escape(OLD)), NEW),
    (re.compile(r"https://raw\.githubusercontent\.com/pyw31337/insu/insu-archive/insu(?=[\"'/])"), NEW.rsplit("/document_text", 1)[0]),
]


def targets() -> list[Path]:
    out: list[Path] = []
    for p in sorted(DATA.rglob("*.json")):
        if p.stat().st_size > 60_000_000:  # 단일 파일 상한(지금 최대 12MB)
            continue
        out.append(p)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    files = targets()
    if args.limit:
        files = files[: args.limit]
    changed = 0
    hits = 0
    for p in files:
        try:
            s = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if "raw.githubusercontent.com/pyw31337/insu/insu-archive" not in s:
            continue
        n = s
        for pat, rep in PATTERNS:
            n, k = pat.subn(rep, n)
            hits += k
        if n != s:
            changed += 1
            if not args.dry_run:
                p.write_text(n, encoding="utf-8")
    print(json.dumps({"files_scanned": len(files), "files_changed": changed, "url_replacements": hits,
                      "dry_run": args.dry_run, "new_base": NEW}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

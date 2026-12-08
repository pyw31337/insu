#!/usr/bin/env python3
"""보장내용 추출 단일 문서 실행기 — extract_coverages.doc_coverages 를 한 문서만 돌린다.

일괄 실행기(extract_coverages_bulk.py)가 문서 하나를 별도 프로세스로 띄워
딱딱 끊을 수 있게(slow PDF 에서 멈추지 않게) 하기 위한 워커.

표준입력: {"sha": "...", "doc_kind": "...", ...}
표준출력: {"sha": "...", "row": {...}}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_coverages import doc_coverages  # noqa: E402


def main() -> int:
    task = json.loads(sys.stdin.read() or "{}")
    if not task.get("sha"):
        print(json.dumps({"error": "no sha"}))
        return 2
    sha, row = doc_coverages(task)
    sys.stdout.write(json.dumps({"sha": sha, "row": row}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

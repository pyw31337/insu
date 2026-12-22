#!/usr/bin/env python3
"""문서 색인 자가 점검 — 회사명 오귀속·잘림·글자 깨짐을 바로잡고 표시한다.

build_index.py 가 매일 색인을 쓸 때 같은 함수를 부른다. 상품 상세 재생성 워크플로는 단독 실행한다.
- 회사명: 원문 URL 이 상품 카탈로그(data/insu_products/*.json)에서 한 보험사에만 속하면 그 보험사로 맞춘다.
  (생보협회 표의 행 밀림으로 생긴 오귀속. 상품 파일은 fix_klia_attribution.py 가 고쳤지만 색인은 그대로였다)
- 잘림: 글자 수가 옛 상한(15만 자)이면 truncated=True
- 품질: 로컬에 원문 텍스트가 있으면 실제 글자 수로 맞추고 빈 문서·깨진 문서를 low_value 로 표시한다.
  텍스트가 없는 환경에서는 앞서 매긴 표시를 그대로 둔다.

사용  python3 scripts/insu/index_repair.py [--check]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from text_quality import LEGACY_MAX_TEXT, MAX_TEXT, is_truncated, text_problem  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INDEX = DATA / "insu_document_index.json"
STATS = DATA / "insu_collection_stats.json"
TEXT_DIR = DATA / "insu" / "document_text"
PRODUCTS = DATA / "insu_products"


def url_owners(products_dir: Path = PRODUCTS) -> dict[str, tuple[str, str]]:
    """원문 URL → (insurer_id, insurer). 두 보험사 이상이 쓰는 URL 은 근거가 되지 않아 뺀다."""
    owners: dict[str, set] = {}
    for f in sorted(products_dir.glob("insurer-*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        who = (d.get("insurer_id"), d.get("insurer"))
        for p in d.get("products") or []:
            for v in p.get("versions") or []:
                for doc in v.get("docs") or []:
                    if doc.get("url"):
                        owners.setdefault(doc["url"], set()).add(who)
    return {u: next(iter(s)) for u, s in owners.items() if len(s) == 1}


def repair(rows: list[dict], owners: dict[str, tuple[str, str]], text_dir: Path = TEXT_DIR) -> Counter:
    changed: Counter = Counter()
    for d in rows:
        who = owners.get(d.get("source_url") or "")
        if who and who[0] and d.get("insurer_id") != who[0]:
            d["insurer_id"], d["insurer"] = who
            changed["insurer"] += 1
        # 한 번 잘린 문서는 글자 수가 조금 달라져도(줄바꿈·문단 정리) 재추출 전까지 잘린 문서다.
        # 재추출한 문서는 수집 기록에 옛 글자 수가 남아 있어도 다시 잘림으로 되돌리지 않는다.
        was_cut = not d.get("reextracted_at") and (bool(d.get("truncated")) or is_truncated(d.get("text_chars")))
        path = text_dir / f"{d.get('sha256')}.txt"
        if path.exists():
            text = path.read_bytes().decode("utf-8", errors="replace")   # 줄바꿈을 바꾸지 않고 센다
            if d.get("reextracted_at") and len(text) <= LEGACY_MAX_TEXT < (d.get("text_chars") or 0):
                continue   # 재추출 전 텍스트가 남은 기기 — 옛 사본으로 색인을 되돌리지 않는다
            if len(text) != d.get("text_chars"):
                d["text_chars"] = len(text)
                changed["text_chars"] += 1
            problem = text_problem(text)
            if problem != d.get("text_quality"):
                changed["quality"] += 1
                if problem:
                    d["text_quality"] = problem
                else:
                    d.pop("text_quality", None)
                    d["low_value"] = len(text) < 200
        if d.get("text_quality"):
            d["low_value"] = True
        cut = d.get("text_quality") != "empty" and (
            was_cut or (d.get("text_chars") or 0) >= MAX_TEXT
            or (not d.get("reextracted_at") and is_truncated(d.get("text_chars"))))
        if bool(d.get("truncated")) != cut:
            changed["truncated"] += 1
        d["truncated"] = cut
    return changed


def quality_counts(rows: list[dict]) -> dict[str, int]:
    q = Counter(d.get("text_quality") for d in rows)
    return {"truncated": sum(1 for d in rows if d.get("truncated")),
            "garbled": q["garbled"], "empty": q["empty"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="쓰지 않고 바뀔 건수만 센다")
    a = ap.parse_args()
    payload = json.loads(INDEX.read_text(encoding="utf-8"))
    rows = payload["documents"]
    changed = repair(rows, url_owners())
    counts = payload["counts"]
    counts.update(low_value=sum(1 for d in rows if d.get("low_value")),
                  text_extracted=sum(1 for d in rows if d.get("text_chars")),
                  total_text_chars=sum(d.get("text_chars") or 0 for d in rows),
                  by_insurer=dict(Counter(d.get("insurer") or "미상" for d in rows)),
                  **quality_counts(rows))
    print(json.dumps({"changed": dict(changed), **quality_counts(rows)}, ensure_ascii=False))
    if a.check or not changed:
        return 0
    INDEX.write_text(json.dumps(payload, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    if STATS.exists():
        stats = json.loads(STATS.read_text(encoding="utf-8"))
        stats["documents"] = counts
        STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

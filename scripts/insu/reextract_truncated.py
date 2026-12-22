#!/usr/bin/env python3
"""잘리거나 깨진 원문을 다시 추출해 R2 와 색인을 고친다(하루 할당, 멱등).

대상: 색인에서 truncated 이거나 text_quality 가 garbled/empty 인 PDF 문서.
원본: 로컬 raw_documents/<sha>.bin·약관 볼트 raw/<sha>.pdf 를 먼저 쓴다. 없으면 공시실에서 다시 받는다.
      robots.txt 가 금지한 호스트는 요청하지 않는다(로컬 원본이 있을 때만 재추출).
순서: 로컬 저장 → R2 덮어쓰기 → 색인 갱신. R2 에 못 올린 문서는 색인을 바꾸지 않고 다음 실행에서 다시 한다.

사용
    python3 scripts/insu/reextract_truncated.py --limit 40
    python3 scripts/insu/reextract_truncated.py --plan       # 대상만 센다
필요: pymupdf, pdftotext(poppler + poppler-data)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "terms"))
import r2_archive as r2  # noqa: E402
from common import PoliteClient, raw_root  # noqa: E402
from fetch_docs import RAW_DIR, TEXT_DIR, extract_pdf_text  # noqa: E402
from index_repair import INDEX, quality_counts  # noqa: E402
from robots_block import is_blocked  # noqa: E402
from text_quality import MAX_TEXT, text_problem  # noqa: E402

STATE = INDEX.parent / "insu" / "reextract_state.json"
MAX_TRIES = 3


def pdftotext(blob: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(blob)
        f.flush()
        try:
            p = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, timeout=180)
        except (OSError, subprocess.TimeoutExpired):
            return ""
    return p.stdout.decode("utf-8", "ignore")[:MAX_TEXT]


def best_text(blob: bytes) -> tuple[str, str]:
    """기본 추출이 비었거나 깨졌으면 pdftotext 로 한 번 더 읽는다."""
    text, method = extract_pdf_text(blob)
    if text_problem(text):
        alt = pdftotext(blob)
        if alt and not text_problem(alt):
            return alt, "pdftotext"
    return text, method


def local_blob(sha: str) -> bytes | None:
    for p in (RAW_DIR / f"{sha}.bin", raw_root() / f"{sha}.pdf"):
        if p.exists():
            return p.read_bytes()
    return None


def is_improved(old: dict, text: str) -> bool:
    if text_problem(text):
        return False
    return bool(old.get("text_quality")) or len(text) > (old.get("text_chars") or 0)


def targets(rows: list[dict]) -> list[dict]:
    out = [d for d in rows if d.get("format") in ("pdf", "html")
           and (d.get("truncated") or d.get("text_quality"))]
    # 판매중 약관부터, 최신 판매분 먼저
    out.sort(key=lambda d: d.get("sale_start") or "", reverse=True)
    out.sort(key=lambda d: (d.get("version_status") != "판매중", d.get("doc_kind") != "policy_terms"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args()
    payload = json.loads(INDEX.read_text(encoding="utf-8"))
    rows = payload["documents"]
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    todo = [d for d in targets(rows) if state.get(d["sha256"], 0) < MAX_TRIES]
    print(f"재추출 대상 {len(todo)}건", dict(Counter(d["insurer"] for d in todo)), flush=True)
    if a.plan or not todo:
        return 0
    if not r2.available():
        print("::warning::R2 자격 증명 없음 — 재추출을 건너뜀(색인만 바꾸면 원문과 어긋난다)")
        return 0
    client = PoliteClient(min_interval=1.0)
    result: Counter = Counter()
    for d in todo:
        if result["시도"] >= a.limit:
            break
        sha, url = d["sha256"], d.get("source_url") or ""
        blob = local_blob(sha)
        if blob is None and (is_blocked(url) or not url.startswith("http")):
            result["원본 없음(수집 금지)"] += 1
            continue
        result["시도"] += 1
        state[sha] = state.get(sha, 0) + 1
        if blob is None:
            try:
                _, _, blob = client.request(url)
            except Exception as e:  # noqa: BLE001 — 한 건 실패는 기록하고 다음으로
                result[f"받기 실패 {type(e).__name__}"] += 1
                continue
            if hashlib.sha256(blob).hexdigest() != sha:
                result["원본이 바뀜(일일 재확인이 처리)"] += 1
                continue
        text, method = best_text(blob)
        if not is_improved(d, text):
            result["나아지지 않음"] += 1
            continue
        TEXT_DIR.mkdir(parents=True, exist_ok=True)
        try:
            r2.put_text(sha, text)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::R2 업로드 실패, 오늘은 멈춤: {str(e)[:120]}")
            state[sha] -= 1
            break
        (TEXT_DIR / f"{sha}.txt").write_text(text, encoding="utf-8")
        d.update(text_chars=len(text), extractor=method, truncated=len(text) >= MAX_TEXT, low_value=False,
                 reextracted_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        d.pop("text_quality", None)
        state.pop(sha, None)
        result["고침"] += 1
    payload["counts"].update(total_text_chars=sum(d.get("text_chars") or 0 for d in rows),
                             low_value=sum(1 for d in rows if d.get("low_value")), **quality_counts(rows))
    INDEX.write_text(json.dumps(payload, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    STATE.write_text(json.dumps(state, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(dict(result), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

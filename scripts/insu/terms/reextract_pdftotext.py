#!/usr/bin/env python3
"""색인된 PDF 를 pdftotext 로 다시 읽어 더 많은 글자가 나오면 텍스트·색인을 갱신한다.

한글 글꼴이 PDF 에 내장되지 않은 문서(삼성화재 등)는 poppler-data(한글 CMap)가 없으면 글자가 비어 나온다.
poppler-data 설치 후 재추출하는 용도. 멱등: 글자 수가 늘어난 경우에만 갱신. 필요: pdftotext, poppler-data.
"""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, WORK_DIR  # noqa: E402

INDEX = DATA / "insu_document_index.json"
TEXT = DATA / "insu" / "document_text"
RAW = WORK_DIR / "raw"


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--insurer", default=None)
    ap.add_argument("--max-chars", type=int, default=100000, help="이 글자 수 미만인 문서만")
    a = ap.parse_args()
    idx = json.loads(INDEX.read_text(encoding="utf-8")); docs = idx["documents"]
    up = tot = 0
    for d in docs:
        if d.get("origin") not in ("terms-catalog", "lina-disclosure"):
            continue
        if a.insurer and d.get("insurer_id") != a.insurer:
            continue
        pdf = RAW / f"{d['sha256']}.pdf"
        if not pdf.exists():
            continue
        tot += 1
        p = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, timeout=90)
        t = p.stdout.decode("utf-8", "ignore")
        if len(t) > (d.get("text_chars") or 0):
            (TEXT / f"{d['sha256']}.txt").write_text(t, encoding="utf-8")
            d.update(text_chars=len(t), extractor="pdftotext", low_value=len(t) < 200); up += 1
    c = idx["counts"]
    c["low_value"] = sum(1 for d in docs if d.get("low_value"))
    c["total_text_chars"] = sum(d.get("text_chars") or 0 for d in docs)
    c["text_extracted"] = sum(1 for d in docs if d.get("text_chars"))
    INDEX.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"대상 {tot}건 중 갱신 {up}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

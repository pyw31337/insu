#!/usr/bin/env python3
"""텍스트가 거의 없는(이미지 PDF) 라이나 상품요약서를 OCR(tesseract kor+eng)로 읽어 텍스트·색인을 갱신한다.

가입연령·특이사항은 요약서 앞부분(1~3쪽)에 있으므로 그 범위만 읽는다. 멱등: extractor 가 pdf_ocr 이면 건너뜀.
필요: pdftoppm(poppler), tesseract + kor 언어팩.
"""
from __future__ import annotations
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, WORK_DIR  # noqa: E402

INDEX = DATA / "insu_document_index.json"
TEXT = DATA / "insu" / "document_text"
RAW = WORK_DIR / "raw"
PAGES = 3


def ocr(sha: str) -> str:
    pdf = RAW / f"{sha}.pdf"
    if not pdf.exists():
        return ""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", "150", "-f", "1", "-l", str(PAGES), "-png", str(pdf), f"{tmp}/p"], check=True, timeout=120)
        out = []
        for f in sorted(os.listdir(tmp)):
            r = subprocess.run(["tesseract", f"{tmp}/{f}", "-", "-l", "kor+eng", "--psm", "6"], capture_output=True, text=True,
                               timeout=120, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
            out.append(r.stdout)
        return "\n".join(out)


def main() -> int:
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    todo = [d for d in idx["documents"] if d.get("origin") in ("lina-disclosure", "terms-catalog") and d.get("text_chars", 0) < 500
            and d.get("extractor") != "pdf_ocr"]
    print(f"OCR 대상 {len(todo)}건", flush=True)

    def run(d):
        try:
            return d["sha256"], ocr(d["sha256"])
        except Exception as e:  # noqa: BLE001
            print("실패", d["sha256"][:8], e.__class__.__name__, flush=True)
            return d["sha256"], ""

    done = 0
    by = {d["sha256"]: d for d in todo}
    with ThreadPoolExecutor(4) as ex:
        for sha, text in ex.map(run, todo):
            if len(text) > by[sha].get("text_chars", 0):
                (TEXT / f"{sha}.txt").write_text(text, encoding="utf-8")
                by[sha].update(text_chars=len(text), extractor="pdf_ocr", low_value=len(text) < 200)
            done += 1
            if done % 50 == 0:
                print(f"{done}건 처리", flush=True)
    c = idx["counts"]
    docs = idx["documents"]
    c["low_value"] = sum(1 for d in docs if d.get("low_value"))
    c["total_text_chars"] = sum(d.get("text_chars") or 0 for d in docs)
    INDEX.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")
    print("완료", done)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""사람이 보험사 공시실에서 직접 받은 PDF를 상품에 연결한다.

자동 수집을 막는 보험사(메리츠화재 등)는 우회하지 않는다. 사람이 받은 파일만 넣는다.
- 추출 텍스트: data/insu/manual_text/<sha256>.txt (git 에 올린다 — R2 에 쓸 수 없는 환경에서도 재생성되게)
- PDF 원본: data/insu/manual_pdf/<sha256>.pdf (사이트 안에서 바로 연다)
- 본문에 회사 이름이 없는 요약서는, 같은 상품의 약관을 함께 받았고 그 약관에 회사 이름이 있을 때만 넣는다.
- 상품은 파일 이름 → 본문 순으로 찾고, 본문에 회사 이름과 상품 이름이 모두 있어야 넣는다.
  Ⅰ·Ⅱ, 일반심사형·간편심사형처럼 일부만 다른 상품이 여러 개면 추측하지 않고 건너뛴다.

사용  python3 scripts/insu/import_manual_docs.py <PDF·ZIP·폴더 …> [--insurer 메리츠화재] [--source-url URL] [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_docs import MAX_BYTES, NEW_DOCS, TEXT_DIR, extract_pdf_text, load_json  # noqa: E402
from text_quality import MAX_TEXT, text_problem  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "data" / "site" / "product"
MANUAL = ROOT / "data" / "insu" / "manual_text"
MANUAL_PDF = ROOT / "data" / "insu" / "manual_pdf"
NO_INSURER = "본문에 {} 이름이 없음"
KINDS = (("product_summary", r"상품\s*요약서|요약서"), ("business_method", r"사업\s*방법서"),
         ("product_description", r"상품\s*설명서"), ("policy_terms", r"약관"))
SOURCE = {"메리츠화재": "https://www.meritzfire.com/disclosure/product-announcement/product-list.do"}


def norm(s: str) -> str:
    """비교용 이름. 맥 파일 이름의 풀어쓴 한글을 합치고 Ⅱ→II 로 바꿔 차수를 남긴다."""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", unicodedata.normalize("NFKC", s or "")).lower()


def kind_of(name: str, text: str) -> str | None:
    for hay in (unicodedata.normalize("NFC", name), text[:400]):
        for kind, pat in KINDS:
            if re.search(pat, hay):
                return kind
    return None


def file_key(name: str) -> str:
    s = unicodedata.normalize("NFC", Path(name).stem)
    s = re.sub(r"\s*(?:\(\d{1,2}\)|-\s*복사본)\s*$", "", s)          # 같은 파일을 두 번 받은 표시
    s = re.sub(r"(?:상품\s*)?요약서|사업\s*방법서|(?:상품\s*)?설명서|(?:보험)?약관", "", s)
    return norm(s)


def find_product(name: str, text: str, products: list[dict]) -> tuple[dict | None, str]:
    keys = [(norm(p["n"]), p) for p in products]
    body = norm(text)
    want = file_key(name)
    hit = [p for k, p in keys if k == want]
    if len(hit) == 1:
        # 파일 이름은 잘못 붙을 수 있다. 괄호·개정번호를 뺀 이름이 본문에 있는지 본다.
        base = norm(re.sub(r"\([^)]*\)|\d{4}(?:\.\d)?(?=\(|$)|무배당", "", unicodedata.normalize("NFKC", hit[0]["n"])))
        return (hit[0], "파일 이름") if base and base in body else (None, "본문에 이 상품 이름이 없음")
    head = body[:3000]
    found = [(k, p) for k, p in keys if len(k) >= 6 and k in head]
    # 다른 후보 이름에 통째로 들어 있는 짧은 이름은 뺀다(주택화재보험 ⊂ 훼밀리주택화재보험)
    found = [(k, p) for k, p in found if not any(k != o and k in o for o, _ in found)]
    if len(found) == 1:
        return found[0][1], "본문"
    return None, "맞는 상품을 찾지 못함" if not found else "후보가 여럿: " + ", ".join(p["n"] for _, p in found[:4])


def blobs(paths: list[Path]):
    for p in paths:
        if p.is_dir():
            yield from blobs(sorted(x for x in p.rglob("*") if x.suffix.lower() in (".pdf", ".zip")))
        elif p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                for i in z.infolist():
                    if i.filename.lower().endswith(".pdf") and i.file_size <= MAX_BYTES:
                        n = i.filename
                        if not i.flag_bits & 0x800:         # 윈도 압축은 이름이 CP949 다
                            try:
                                n = n.encode("cp437").decode("cp949")
                            except UnicodeError:
                                pass
                        yield Path(n).name, z.read(i)
        else:
            yield p.name, p.read_bytes()


def read(name: str, blob: bytes, insurer: str, products: list[dict], vouched: frozenset = frozenset()) -> tuple[dict | None, str, str]:
    """(색인 항목, 텍스트, 사유)"""
    if blob[:5] != b"%PDF-":
        return None, "", "PDF가 아님"
    text, method = extract_pdf_text(blob)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)      # 글자 사이에 낀 제어문자(화면에 네모로 보인다)
    if not text or text_problem(text):
        return None, "", "글자를 읽을 수 없음(스캔본이거나 글꼴 깨짐)"
    named = norm(insurer) in norm(text)
    if not named and not vouched:
        return None, "", NO_INSURER.format(insurer)
    kind = kind_of(name, text)
    if not kind:
        return None, "", "문서 종류를 알 수 없음"
    p, why = find_product(name, text, products)
    if not p:
        return None, "", why
    if not named:
        if p["k"] not in vouched:
            return None, "", NO_INSURER.format(insurer)
        why += ", 같은 상품 약관으로 회사 확인"
    v = (p.get("versions") or [{}])[0]
    return {"sha256": hashlib.sha256(blob).hexdigest(), "title": unicodedata.normalize("NFC", name),
            "insurer_id": p["i"], "insurer": p["in"], "product_name": p["n"], "product_group": p.get("group"),
            "doc_kind": kind, "sale_start": v.get("s") or None, "sale_end": v.get("e") or None,
            "version_status": v.get("st"), "source_url": SOURCE.get(insurer),
            "source_system": f"{insurer} 공시실(직접 내려받음)", "format": "pdf", "extractor": method,
            "text_chars": len(text), "low_value": False, "truncated": len(text) >= MAX_TEXT, "bytes": len(blob),
            "indexed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "origin": "manual"}, text, why


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--insurer", default="메리츠화재")
    ap.add_argument("--source-url", help="문서를 받은 주소(기본: 그 보험사 공시실)")
    ap.add_argument("--dry-run", action="store_true", help="연결 결과만 보고 쓰지 않는다")
    a = ap.parse_args()
    products = [p for p in (json.loads(f.read_text(encoding="utf-8")) for f in SITE.glob("*.json"))
                if p.get("in") == a.insurer]
    got, bad = {}, 0
    files = [(n, b, read(n, b, a.insurer, products)) for n, b in blobs(a.paths)]
    by_name = {(p["i"], p["n"]): p["k"] for p in products}
    vouched = frozenset(by_name[(r["insurer_id"], r["product_name"])] for _, _, (r, _, _) in files if r)
    for name, blob, (row, text, why) in files:
        if not row and why == NO_INSURER.format(a.insurer) and vouched:
            row, text, why = read(name, blob, a.insurer, products, vouched)
        if row and a.source_url:
            row["source_url"] = a.source_url
        if not row:
            bad += 1
            print(f"건너뜀  {name} — {why}")
            continue
        got[row["sha256"]] = row
        print(f"연결    {name} → {row['product_name']} · {row['doc_kind']} · {row['text_chars']:,}자 ({why})")
        if not a.dry_run:
            for d in (MANUAL, TEXT_DIR):
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{row['sha256']}.txt").write_text(text, encoding="utf-8")
            MANUAL_PDF.mkdir(parents=True, exist_ok=True)
            (MANUAL_PDF / f"{row['sha256']}.pdf").write_bytes(blob)
    print(f"연결 {len(got)} · 건너뜀 {bad}")
    if got and not a.dry_run:
        old = {d["sha256"]: d for d in load_json(NEW_DOCS, {}).get("documents") or []}
        NEW_DOCS.write_text(json.dumps({"documents": list({**old, **got}.values())}, ensure_ascii=False) + "\n",
                            encoding="utf-8")
        import build_index
        build_index.main()
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

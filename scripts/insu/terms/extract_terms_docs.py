#!/usr/bin/env python3
"""라이나생명 상품요약서 → 텍스트 추출 → 문서 색인(data/insu_document_index.json) 등록.

가입연령·특이사항은 사이트 빌더가 색인된 요약서 텍스트에서 읽는다. 라이나 공시실 수집본(data/terms)의
상품별 '가장 최근 요약서' 1건씩을 받아(판매중 먼저, 요청 간격 1초, robots.txt 준수) 텍스트로 바꾸고
색인에 넣는다. 멱등: 이미 색인된 source_url 은 건너뛴다. 원본 PDF 는 WORK_DIR/raw/<sha256>.pdf(커밋 안 함),
텍스트는 data/insu/document_text/<sha256>.txt(gitignore, 원문은 R2 letsinsu-text 동기화 대상).

사용
    python3 scripts/insu/terms/extract_lina_summaries.py [--limit N]
"""
from __future__ import annotations
import argparse, hashlib, json, subprocess, sys, tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, WORK_DIR, PoliteClient  # noqa: E402

INS = "insurer-023"  # --insurer 로 덮어쓴다
INS_NAME = "라이나생명"
ORIGIN = "lina-disclosure"
INDEX = DATA / "insu_document_index.json"
TEXT_DIR = DATA / "insu" / "document_text"
RAW = WORK_DIR / "raw"


def resolve(base: str, spec) -> tuple[str, bytes | None, dict | None, str]:
    """카탈로그 문서 항목 → (색인 키 URL, POST 본문, 헤더, 파일명).
    문자열은 base 상대경로 GET, {url, form} 은 공시실 다운로드 폼 POST(흥국화재 등).
    POST 는 같은 URL 에 폼이 여러 개라서 색인 키에 폼 값을 붙여 유일하게 만든다."""
    import urllib.parse
    if isinstance(spec, dict) and spec.get("hi_apnfl"):      # 현대해상: 받기 직전에 실제 경로를 묻는다(fetch 단계)
        return f'hi_apnfl:{spec["hi_apnfl"]}', None, None, f'{spec["hi_apnfl"]}.pdf'
    if isinstance(spec, dict) and not spec.get("form"):      # 주소만 있는 항목
        return spec["url"], None, None, spec["url"].rsplit("/", 1)[-1]
    if isinstance(spec, dict):
        q = urllib.parse.urlencode(spec["form"])
        return f'{spec["url"]}?{q}', q.encode(), {"Content-Type": "application/x-www-form-urlencoded"}, \
            spec["form"].get("fileRealName") or spec["form"].get("fileSaveName") or "doc.pdf"
    url = base + spec
    return url, None, None, url.rsplit("/", 1)[-1]


def fetch(client, spec, url, body, hdrs):
    """문서 1건을 받는다. 현대해상 첨부 id 는 adapters.resolve_doc 로 실제 주소를 얻은 뒤 받는다."""
    if isinstance(spec, dict) and spec.get("hi_apnfl"):
        from adapters import resolve_doc, download_spec
        u, b, h = download_spec(resolve_doc(client, spec))
        return client.request(u, data=b, headers=h or None, timeout=90)
    return client.request(url.split("?", 1)[0] if body else url, data=body, headers=hdrs, timeout=90)


def save_index(idx: dict) -> None:
    """색인 집계는 실제 문서 목록에서 다시 센다(RULE #75). 임시 파일에 쓴 뒤 바꿔 끼워 중간에 끊겨도 깨지지 않게 한다."""
    docs = idx["documents"]
    idx["count"] = len(docs)
    c = idx.setdefault("counts", {})
    c["documents"] = len(docs)
    c["with_insurer"] = sum(1 for d in docs if d.get("insurer"))
    c["text_extracted"] = sum(1 for d in docs if d.get("text_chars"))
    c["low_value"] = sum(1 for d in docs if d.get("low_value"))
    c["with_product"] = sum(1 for d in docs if d.get("product_name"))
    c["total_text_chars"] = sum(d.get("text_chars") or 0 for d in docs)
    c["kinds"] = dict(Counter(d.get("doc_kind") for d in docs))
    c["by_insurer"] = dict(sorted(Counter(d.get("insurer") for d in docs).items()))
    tmp = INDEX.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")
    tmp.replace(INDEX)


def pdf_text(blob: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(blob); f.flush()
        p = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, timeout=60)
    return p.stdout.decode("utf-8", "ignore")


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=100000)
    ap.add_argument("--insurer", default="insurer-023")
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--kind", choices=["summary", "method"], default="summary", help="받을 문서 종류(method=사업방법서)")
    ap.add_argument("--only-missing-age", action="store_true", help="사이트 목록에서 가입연령이 비어 있는 상품만")
    a = ap.parse_args()
    global INS, INS_NAME, ORIGIN
    INS = a.insurer
    meta = json.loads((DATA / "site" / "meta.json").read_text(encoding="utf-8"))
    INS_NAME = next(i["name"] for i in meta["insurers"] if i["id"] == INS)
    ORIGIN = "terms-catalog"
    kd = a.kind
    label, dkind = ("상품요약서", "product_summary") if kd == "summary" else ("사업방법서", "business_method")
    skip_names = None
    if a.only_missing_age:
        import re
        nn = lambda x: re.sub(r"[^0-9A-Za-z가-힣]", "", re.sub(r"\[[^\]]*\]|\([^)]*\)", "", x or "")).lower()
        lst = json.loads((DATA / "site" / "list" / "all.json").read_text(encoding="utf-8"))
        skip_names = {nn(x["n"]) for x in lst if x["i"] == INS and not x.get("age")}
    cat = json.loads((DATA / "terms" / f"{INS}.json").read_text(encoding="utf-8"))
    base = cat["base"].rstrip("/")
    best: dict[str, dict] = {}
    for v in cat["versions"]:
        if kd not in (v.get("docs") or {}):
            continue
        n = v["product_name"]
        if skip_names is not None and nn(n) not in skip_names:
            continue
        if n not in best or (v.get("sale_start") or "") > (best[n].get("sale_start") or ""):
            best[n] = v
    todo = sorted(best.values(), key=lambda v: (not v.get("on_sale"), (v.get("sale_start") or "")), reverse=False)
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    docs = idx["documents"]
    have = {d.get("source_url") for d in docs}
    client = PoliteClient(min_interval=a.interval)
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        RAW.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print("원본 PDF 저장 경로를 쓸 수 없음 — 로컬 폴더로 대체:", RAW, e.__class__.__name__, flush=True)
    added = 0
    for v in todo:
        if added >= a.limit:
            break
        url, body, hdrs, fname = resolve(base, v["docs"][kd])
        if url in have:
            continue
        try:
            _, _, blob = fetch(client, v["docs"][kd], url, body, hdrs)
        except Exception as e:  # noqa: BLE001 — 한 건 실패는 기록만 하고 다음으로
            print("건너뜀", url, e.__class__.__name__); continue
        if not blob.startswith(b"%PDF"):
            print("PDF 아님, 건너뜀", url[:120]); continue
        sha = hashlib.sha256(blob).hexdigest()
        try:
            (RAW / f"{sha}.pdf").write_bytes(blob)
        except OSError as e:  # 외장하드가 빠진 경우 등 — 원본은 로컬 폴더에 두고 계속한다
            alt = DATA / "insu" / "terms_work" / "raw"; alt.mkdir(parents=True, exist_ok=True)
            (alt / f"{sha}.pdf").write_bytes(blob)
            print("원본 저장 경로 오류, 로컬 폴더로 대체:", e.__class__.__name__, flush=True)
        text = pdf_text(blob)
        (TEXT_DIR / f"{sha}.txt").write_text(text, encoding="utf-8")
        docs.append({
            "sha256": sha, "title": f"{v['product_name']} · {label} · {v.get('sale_start') or ''}",
            "file_name": fname, "format": "pdf", "extractor": "pdftotext",
            "text_chars": len(text), "truncated": False, "bytes": len(blob), "low_value": len(text) < 200,
            "document_kinds": [dkind], "insurer_id": INS, "insurer": INS_NAME,
            "product_name": v["product_name"], "product_code": v.get("product_code"), "product_group": "",
            "doc_kind": dkind, "sale_start": (v.get("sale_start") or ""), "sale_end": v.get("sale_end"),
            "version_status": "판매중" if v.get("on_sale") else "판매중지", "source_url": url,
            "source_system": f"{INS_NAME} 상품공시실", "indexed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "origin": ORIGIN, "text_path": f"insu/document_text/{sha}.txt",
        })
        have.add(url); added += 1
        if added % 25 == 0:
            save_index(idx)
        if added % 50 == 0:
            print(f"{added}건 처리", flush=True)
    save_index(idx)
    print(f"색인 추가 {added}건 · 전체 {len(docs)}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

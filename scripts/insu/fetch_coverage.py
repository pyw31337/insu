#!/usr/bin/env python3
"""상품별 '대표 상품요약서' 확보 — 비교 화면이 빈칸(미확보)이 되지 않도록 그룹마다 최신 요약서 1건을 받는다.

배경(2026-12-08 실측)
- 상품 그룹 2,732개 중 색인 문서가 붙은 그룹은 1,000여 개뿐이었고, 나머지는 공시 카탈로그에
  상품요약서 URL이 있는데도 파일을 받지 않아 비교표가 '미확보'로 채워졌다.
- 문서 1,640건을 전부 받는 대신 **상품(그룹)마다 가장 최근 판매기간의 상품요약서 1건**만 받는다.
  같은 그룹의 과거 버전은 이미 받은 것만 쓰고, 새로 받지 않는다(용량·시간 절약).

사용
    python3 scripts/insu/fetch_coverage.py --limit 200 --workers 10
    python3 scripts/insu/fetch_coverage.py --max-seconds 240      # 시간 제한 두고 이어받기
    python3 scripts/insu/fetch_coverage.py --plan                 # 받을 목록만 세어 본다
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_docs import (CHECKPOINT, NEW_DOCS, UA, load_json,  # noqa: E402
                        RAW_DIR, TEXT_DIR)

MAX_BYTES = 25_000_000
from text_quality import MAX_TEXT  # noqa: E402 — 약관을 중간에서 자르지 않는다
FETCH_TIMEOUT = 35

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PRODUCTS_DIR = DATA / "insu_products"
INDEX = DATA / "insu_document_index.json"

_lock_import = __import__("threading")
_lock = _lock_import.Lock()


def norm_name(value: str) -> str:
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】", "", value or "")
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s).lower()


def norm_full(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", value or "").lower()


def build_groups() -> dict[tuple[str, str], dict]:
    index = load_json(DATA / "insu_products_index.json", {})
    groups: dict[tuple[str, str], dict] = {}
    for row in index.get("insurers") or []:
        iid = row["id"]
        payload = load_json(PRODUCTS_DIR / f"{iid}.json", {})
        for p in payload.get("products") or []:
            key = (iid, norm_name(p.get("name") or ""))
            g = groups.setdefault(key, {
                "insurer_id": iid, "insurer": payload.get("insurer") or row.get("insurer"),
                "name": p.get("name") or "", "codes": set(), "names": set(),
                "summary": [], "docs": [],
            })
            g["names"].add(p.get("name") or "")
            if p.get("code"):
                g["codes"].add(p["code"])
            for v in p.get("versions") or []:
                s = v.get("sale_start") or ""
                for d in v.get("docs") or []:
                    url = d.get("url") or ""
                    if not url.startswith("http"):
                        continue
                    item = {"url": url, "kind": d.get("kind") or "doc", "sale_start": s,
                            "sale_end": v.get("sale_end"), "status": v.get("status"),
                            "product_name": p.get("display_name") or p.get("name"),
                            "product_code": p.get("code"), "group": p.get("group"),
                            "kind_name": p.get("kind")}
                    g["docs"].append(item)
                    if item["kind"] == "product_summary":
                        g["summary"].append(item)
    return groups


def covered_keys(groups: dict, docs: list[dict]) -> set[tuple[str, str]]:
    """이미 색인 문서(텍스트)가 붙어 있는 그룹."""
    by_code: dict[str, tuple[str, str]] = {}
    by_name: dict[tuple[str, str], set] = {}
    for key, g in groups.items():
        for c in g["codes"]:
            by_code[c] = key
        for n in g["names"]:
            by_name.setdefault((key[0], norm_name(n)), set()).add(key)
            by_name.setdefault((key[0], norm_full(n)), set()).add(key)
    # 문서 종류에 상관없이 '텍스트가 있는 문서'면 그 상품은 원문이 있는 것으로 본다
    out: set[tuple[str, str]] = set()
    for d in docs:
        code = d.get("product_code")
        if code and code in by_code:
            out.add(by_code[code])
            continue
        iid = d.get("insurer_id")
        name = d.get("product_name") or ""
        for k in (by_name.get((iid, norm_name(name))) or set()) | (by_name.get((iid, norm_full(name))) or set()):
            out.add(k)
    return out


def pick_candidates(groups: dict, checkpoint: dict, covered: set) -> list[dict]:
    cands = []
    for key, g in groups.items():
        if key in covered:
            continue
        subs = sorted(g["summary"], key=lambda x: (x.get("sale_start") or "", x.get("status") == "판매중"), reverse=True)
        # 이 그룹의 요약서를 이미 한 건이라도 받았으면 다시 받지 않는다(버전을 끝없이 따라가지 않게)
        if any(u["url"] in checkpoint and checkpoint[u["url"]].get("status") == "ok" for u in subs):
            continue
        picked = None
        for s in subs:
            if s["url"] in checkpoint and checkpoint[s["url"]].get("status") == "ok":
                continue
            picked = s
            break
        if not picked:
            continue
        cands.append({
            "url": picked["url"], "insurer_id": g["insurer_id"], "insurer": g["insurer"],
            "product_name": picked["product_name"], "product_code": picked["product_code"],
            "product_group": picked["group"], "product_kind": picked["kind_name"],
            "doc_kind": "product_summary", "sale_start": picked["sale_start"],
            "sale_end": picked["sale_end"], "version_status": picked["status"],
            "source": f"공시 카탈로그 · {g['insurer']}", "group_key": key,
        })
    # 최근 판매 상품을 먼저(비교 화면 기본 노출순)
    cands.sort(key=lambda c: (c.get("sale_start") or "", c["insurer_id"]), reverse=True)
    return cands


def save_state(checkpoint: dict, new_docs: dict) -> None:
    """체크포인트와 새 문서 목록을 함께 저장한다(중간에 끊겨도 둘이 어긋나지 않게)."""
    CHECKPOINT.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    NEW_DOCS.write_text(json.dumps({
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "documents": list(new_docs.values()),
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def pdf_text_fast(blob: bytes) -> tuple[str, str]:
    """pymupdf 로 텍스트 추출(pypdf 보다 10~40배 빠름). 페이지·글자 상한을 둔다."""
    try:
        import pymupdf  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        try:
            import fitz as pymupdf  # type: ignore # noqa: PLC0415
        except Exception:  # noqa: BLE001
            pymupdf = None
    if pymupdf is not None:
        try:
            doc = pymupdf.open(stream=blob, filetype="pdf")
            parts, total = [], 0
            for page in doc:
                parts.append(page.get_text())
                total += len(parts[-1])
                if total > MAX_TEXT:
                    break
            doc.close()
            text = "\n".join(parts)
            if len(text.strip()) >= 80:
                return text[:MAX_TEXT], "pdf_text"
        except Exception:  # noqa: BLE001
            pass
    return "", "pdf_no_text_layer"


def curl_fallback(url: str) -> tuple[bytes | None, str | None, str | None, str]:
    """curl 로 받기(파이썬 TLS 가 막히는 호스트용). (blob, etag, last_modified, error)"""
    import subprocess  # noqa: PLC0415

    try:
        p = subprocess.run(["curl", "-s", "-L", "--max-time", "45", "-A", UA,
                            "-H", "Referer: https://www.aig.co.kr/", url],
                           capture_output=True, timeout=60)
        blob = p.stdout or b""
        if not blob or len(blob) > MAX_BYTES:
            return None, None, None, "curl_empty_or_large"
        return blob, None, None, ""
    except Exception as e:  # noqa: BLE001
        return None, None, None, f"curl:{type(e).__name__}"


def fetch_fast(s: requests.Session, cand: dict) -> dict:
    """상품요약서 한 건 — 스트리밍·빠른 추출·원문/텍스트 저장. 실패는 사유와 함께 돌려준다."""
    import hashlib  # noqa: PLC0415

    url = cand["url"]
    try:
        r = s.get(url, timeout=FETCH_TIMEOUT, stream=True,
                  headers={"Referer": "https://pub.insure.or.kr/"})
        if r.status_code != 200:
            return {**cand, "status": "http_error", "http": r.status_code}
        buf = bytearray()
        for chunk in r.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > MAX_BYTES:
                return {**cand, "status": "too_large", "bytes": len(buf)}
        blob = bytes(buf)
        etag = r.headers.get("etag")
        last_modified = r.headers.get("last-modified")
    except Exception as e:  # noqa: BLE001
        # 일부 보험사(AIG 등)는 파이썬 TLS 핸드셰이크를 끊는다 — curl 로 대신 받는다
        blob, etag, last_modified, err = curl_fallback(url)
        if blob is None:
            return {**cand, "status": "error", "error": (err or str(e))[:160]}
    if not blob:
        return {**cand, "status": "error", "error": "empty"}
    sha = hashlib.sha256(blob).hexdigest()
    is_pdf = blob[:5] == b"%PDF-"
    if is_pdf:
        text, method = pdf_text_fast(blob)
        fmt = "pdf"
    else:
        s2 = blob.decode("utf-8", "ignore")
        s2 = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", s2, flags=re.I)
        s2 = re.sub(r"<[^>]+>", " ", s2)
        text, method, fmt = re.sub(r"\s+", " ", s2).strip()[:MAX_TEXT], "html_text", "html"
    low = len(text.strip()) < 400 or bool(re.search(
        r"doesn't work properly|Access Denied|403 Forbidden|페이지를 찾을 수|서비스 접근 제한", text[:800], re.I))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"{sha}.bin").write_bytes(blob)
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    if text.strip():
        (TEXT_DIR / f"{sha}.txt").write_text(text, encoding="utf-8")
    return {**cand, "status": "ok", "sha256": sha, "bytes": len(blob), "filename": cand.get("file_name") or "",
            "format": fmt, "extractor": method, "text_chars": len(text), "low_value": low,
            "truncated": len(text) >= MAX_TEXT, "etag": etag, "last_modified": last_modified}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=400)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--max-seconds", type=int, default=260)
    ap.add_argument("--plan", action="store_true", help="받을 목록만 세고 끝낸다")
    args = ap.parse_args()

    checkpoint = load_json(CHECKPOINT, {})
    index = load_json(INDEX, {})
    docs = [d for d in index.get("documents") or [] if not d.get("low_value")]
    groups = build_groups()
    covered = covered_keys(groups, docs)
    from robots_block import is_blocked  # noqa: PLC0415
    cands = [c for c in pick_candidates(groups, checkpoint, covered) if not is_blocked(c["url"])]
    print(f"상품 그룹 {len(groups):,} · 문서 있는 그룹 {len(covered):,} "
          f"({len(covered) / max(len(groups), 1) * 100:.1f}%) · 받을 요약서 {len(cands):,}")
    if args.plan or not cands:
        return 0

    chosen = cands[: args.limit]
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    prev = load_json(NEW_DOCS, {"documents": []})
    new_docs: dict[str, dict] = {d["sha256"]: d for d in prev.get("documents") or [] if d.get("sha256")}
    ok = err = 0
    t0 = time.time()
    per_ins = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_fast, s, c): c for c in chosen}
        for i, fut in enumerate(as_completed(futures), 1):
            res = fut.result()
            with _lock:
                checkpoint[res["url"]] = {
                    "sha256": res.get("sha256"), "status": res["status"],
                    "bytes": res.get("bytes"), "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "etag": res.get("etag"), "last_modified": res.get("last_modified"),
                    "error": res.get("error") or res.get("http"),
                }
                if res["status"] == "ok" and res.get("sha256"):
                    ok += 1
                    new_docs[res["sha256"]] = {
                        "sha256": res["sha256"], "title": res.get("filename") or "",
                        "insurer_id": res["insurer_id"], "insurer": res["insurer"],
                        "product_name": res.get("product_name"), "product_code": res.get("product_code"),
                        "product_group": res.get("product_group"), "product_kind": res.get("product_kind"),
                        "doc_kind": res.get("doc_kind"), "sale_start": res.get("sale_start"),
                        "sale_end": res.get("sale_end"), "version_status": res.get("version_status"),
                        "source_url": res["url"], "source_system": res.get("source"),
                        "format": res.get("format"), "extractor": res.get("extractor"),
                        "text_chars": res.get("text_chars"), "low_value": res.get("low_value"),
                        "bytes": res.get("bytes"),
                        "indexed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    }
                else:
                    err += 1
                per_ins[res["insurer_id"]] = per_ins.get(res["insurer_id"], 0) + (res["status"] == "ok")
            if i % 25 == 0:
                save_state(checkpoint, new_docs)
                print(f"  {i}/{len(chosen)} · ok {ok} · err {err} · {int(time.time() - t0)}s", flush=True)
            if time.time() - t0 > args.max_seconds:
                for f in futures:
                    f.cancel()
                break
    save_state(checkpoint, new_docs)
    remaining = len(cands) - ok
    print(json.dumps({"ok": ok, "err": err, "remaining": max(remaining, 0),
                      "seconds": int(time.time() - t0), "by_insurer": per_ins},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

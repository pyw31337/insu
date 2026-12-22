#!/usr/bin/env python3
"""상품 카탈로그의 원본 PDF를 내려받아 텍스트를 추출한다 (로컬 우선, RULE #79).

- 원본 PDF는 data/insu/raw_documents/ 에만 두고 git 에는 올리지 않는다.
- 추출 텍스트는 data/insu/document_text/<sha256>.txt 로 저장하며, 파이프라인이
  Cloudflare R2(letsinsu-text)로 올린다(sync_archive.py).
- 이미 받은 URL 은 checkpoint 로 건너뛴다(멱등·재개 가능).
- 예산(문서 수·용량)을 지키고, 보험사별로 고르게 배분한다.

사용
    python3 scripts/insu/fetch_docs.py --budget 600
    python3 scripts/insu/fetch_docs.py --insurer insurer-001 --budget 100
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from robots_block import UA, RobotsGate, is_blocked  # noqa: E402
from text_quality import MAX_TEXT, text_problem  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PRODUCTS_DIR = DATA / "insu_products"
TEXT_DIR = DATA / "insu" / "document_text"
RAW_DIR = DATA / "insu" / "raw_documents"
CHECKPOINT = DATA / "insu" / "document_checkpoint.json"
NEW_DOCS = DATA / "insu" / "new_documents.json"

KIND_LABEL = {"policy_terms": "보험약관", "business_method": "사업방법서",
              "product_summary": "상품요약서", "product_description": "상품설명서"}
KIND_WEIGHT = {"policy_terms": 120, "product_summary": 70, "business_method": 30,
               "product_description": 10}
MAX_BYTES = 40_000_000

_lock = threading.Lock()


def log(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------- 보종 우선순위(빈약 보종 먼저)
def type_weights() -> tuple[list[tuple[str, list[str]]], dict[str, int]]:
    """(카테고리, 키워드) 목록과 카테고리별 현재 색인 문서 수.

    문서가 0~3건인 보종(어린이·뇌심장·치아·펫 등)이 먼저 채워지도록 점수를 준다.
    수치는 data/insu_type_coverage.json 의 실측값이다(가짜 수치 금지).
    """
    cats = load_json(DATA / "all_insurance_categories_db.json", {}).get("categories") or []
    tc = load_json(DATA / "insu_type_coverage.json", {}).get("categories") or []
    doc_by_id = {c.get("id"): int(c.get("documents") or 0) for c in tc}
    pairs: list[tuple[str, list[str]]] = []
    ids: dict[str, int] = {}
    for c in cats:
        keys = [k for k in (c.get("keywords") or []) if k] or [c.get("name") or ""]
        pairs.append((c["id"], keys))
        ids[c["id"]] = doc_by_id.get(c["id"], 0)
    return pairs, ids


def type_boost(name: str, group: str, kind: str, pairs, docs_by_type: dict[str, int]) -> int:
    hay = f"{name or ''} {group or ''} {kind or ''}"
    best = 0
    for cid, keys in pairs:
        if not any(k in hay for k in keys):
            continue
        n = docs_by_type.get(cid, 0)
        w = 400 if n == 0 else 300 if n < 5 else 200 if n < 15 else 120 if n < 50 else 0
        best = max(best, w)
    return best


def load_json(p: Path, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def year_of(date: str | None) -> int:
    try:
        return int((date or "")[:4]) or 0
    except ValueError:
        return 0


def build_candidates(checkpoint: dict, only_insurer: str | None) -> list[dict]:
    index = load_json(DATA / "insu_products_index.json", {})
    rows = index.get("insurers") or []
    pairs, docs_by_type = type_weights()
    candidates: list[dict] = []
    for row in rows:
        iid = row["id"]
        if only_insurer and iid != only_insurer:
            continue
        f = PRODUCTS_DIR / f"{iid}.json"
        if not f.exists():
            continue
        d = load_json(f, {})
        insurer = d.get("insurer")
        known = sum(1 for _ in (TEXT_DIR.glob("*.txt"))) if False else None
        for p in d.get("products") or []:
            for v in p.get("versions") or []:
                for doc in v.get("docs") or []:
                    url = doc.get("url")
                    if not url:
                        continue
                    if url in checkpoint or is_blocked(url):
                        continue
                    kind = doc.get("kind") or "unknown"
                    score = KIND_WEIGHT.get(kind, 20)
                    score += min(max(year_of(v.get("sale_start")) - 2000, 0), 30)
                    if v.get("status") == "판매중":
                        score += 8
                    score += type_boost(p.get("display_name") or p.get("name"),
                                        p.get("group"), p.get("kind"), pairs, docs_by_type)
                    candidates.append({
                        "url": url, "insurer_id": iid, "insurer": insurer,
                        "product_name": p.get("display_name") or p.get("name"),
                        "product_code": p.get("code"), "product_group": p.get("group"),
                        "product_kind": p.get("kind"), "doc_kind": kind,
                        "sale_start": v.get("sale_start"), "sale_end": v.get("sale_end"),
                        "version_status": v.get("status"), "source": p.get("source"),
                        "score": score,
                    })
        for doc in d.get("documents") or []:
            url = doc.get("url")
            if not url or url in checkpoint or is_blocked(url):
                continue
            candidates.append({
                "url": url, "insurer_id": iid, "insurer": insurer,
                "product_name": doc.get("label") or "보험사 공시 문서",
                "product_code": None, "product_group": None, "product_kind": None,
                "doc_kind": doc.get("kind") or "unknown",
                "sale_start": None, "sale_end": None, "version_status": None,
                "source": doc.get("source"),
                "score": KIND_WEIGHT.get(doc.get("kind"), 20) + type_boost(
                    doc.get("label"), None, None, pairs, docs_by_type),
            })
    return candidates


# 보험사별·문서종류별 수집 상한 (약관은 용량이 커서 상한을 따로 둔다)
QUOTA_BIG = {"policy_terms": 30, "product_summary": 90, "business_method": 0, "product_description": 0}
QUOTA_MID = {"policy_terms": 60, "product_summary": 45, "business_method": 0, "product_description": 0}
QUOTA_THIN = {"policy_terms": 45, "product_summary": 40, "business_method": 6, "product_description": 2}
QUOTA_DEFAULT = {"policy_terms": 6, "product_summary": 22, "business_method": 0, "product_description": 0}
BIG = {"insurer-001", "insurer-003"}
THIN = {"insurer-004", "insurer-007", "insurer-011"}


def pick(candidates: list[dict], budget: int, per_insurer_cap: int, scale: int = 1) -> list[dict]:
    """보험사별 상한 안에서 점수순으로 뽑되, 라운드로빈으로 모든 보험사가 먼저 채워지게 한다.

    scale 은 --backfill(초기 대량 수집)에서 종류별 할당량을 늘리는 배수다.
    """
    by_ins: dict[str, list[dict]] = {}
    for c in candidates:
        by_ins.setdefault(c["insurer_id"], []).append(c)
    for v in by_ins.values():
        v.sort(key=lambda c: -c["score"])
    order = sorted(by_ins, key=lambda i: -by_ins[i][0]["score"] if by_ins[i] else 0)
    chosen: list[dict] = []
    used: dict[tuple, int] = {}
    count_by: dict[str, int] = {}
    while len(chosen) < budget:
        progressed = False
        for iid in order:
            if len(chosen) >= budget:
                break
            quota = (QUOTA_MID if iid == "insurer-003" else
                     QUOTA_THIN if iid in THIN else
                     QUOTA_BIG if iid in BIG else QUOTA_DEFAULT)
            if scale > 1:
                quota = {k: v * scale for k, v in quota.items()}
            if count_by.get(iid, 0) >= per_insurer_cap:
                continue
            pool = by_ins[iid]
            while pool:
                c = pool.pop(0)
                kind = c["doc_kind"]
                if used.get((iid, kind), 0) >= quota.get(kind, 0):
                    continue
                chosen.append(c)
                used[(iid, kind)] = used.get((iid, kind), 0) + 1
                count_by[iid] = count_by.get(iid, 0) + 1
                progressed = True
                break
        if not progressed:
            break
    kinds: dict[str, int] = {}
    for c in chosen:
        kinds[c["doc_kind"]] = kinds.get(c["doc_kind"], 0) + 1
    log(f"선택 {len(chosen)}건 · 보험사 {len(count_by)}곳 · {kinds}")
    return chosen


def extract_pdf_text(blob: bytes) -> tuple[str, str]:
    import io

    # PyMuPDF 먼저 — 같은 PDF에서 pypdf보다 훨씬 빠르다(2026-12-10 흥국화재 2,933건 실측:
    # pypdf 5.3초/건 vs 다운로드만 0.08초/건 → 수집 시간의 대부분이 pypdf 텍스트 추출이었다).
    try:
        import pymupdf as _fitz  # PyMuPDF 1.24+ (구 이름 fitz)
    except Exception:  # noqa: BLE001
        try:
            import fitz as _fitz  # noqa: PLC0415
        except Exception:  # noqa: BLE001
            _fitz = None
    if _fitz is not None:
        try:
            doc = _fitz.open(stream=blob, filetype="pdf")
            parts, total = [], 0
            for page in doc:
                parts.append(page.get_text() or "")
                total += len(parts[-1])
                if total > MAX_TEXT:
                    break
            doc.close()
            text = "\n".join(parts)
            if len(text.strip()) >= 80:
                return text[:MAX_TEXT], "pdf_text"
        except Exception:  # noqa: BLE001
            pass

    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(blob))
        parts, total = [], 0
        for page in reader.pages:
            parts.append(page.extract_text() or "")
            total += len(parts[-1])
            if total > MAX_TEXT:
                break
        text = "\n".join(parts)
        if len(text.strip()) >= 80:
            return text[:MAX_TEXT], "pdf_text"
    except Exception:  # noqa: BLE001
        pass
    return "", "pdf_no_text_layer"


def visible_html(blob: bytes) -> str:
    import html as htmlmod

    s = blob.decode("utf-8", "ignore")
    if s.lstrip()[:1] not in "<!{":  # 텍스트 파일
        return s[:MAX_TEXT]
    s = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", htmlmod.unescape(s)).strip()[:MAX_TEXT]


def filename_from_headers(resp: requests.Response, url: str) -> str:
    cd = resp.headers.get("content-disposition") or ""
    m = re.search(r"filename\*\s*=\s*[^']*'[^']*'([^;]+)", cd)
    if not m:
        m = re.search(r'filename="?([^";]+)"?', cd)
    name = m.group(1).strip() if m else ""
    from urllib.parse import unquote
    name = unquote(name)
    if not name:
        name = unquote(url.split("?")[0].rstrip("/").split("/")[-1])
    return name[:180]


def curl_download(url: str) -> tuple[bytes | None, str, str]:
    """파이썬 TLS를 거부하는 호스트용 curl 다운로드. (bytes, filename, content_type)"""
    import subprocess
    from urllib.parse import unquote
    try:
        p = subprocess.run(["curl", "-s", "-L", "--max-time", "240", "-A", UA,
                            "-H", "Referer: https://www.aig.co.kr/", url],
                           capture_output=True, timeout=300)
        blob = p.stdout or b""
        if not blob or len(blob) > MAX_BYTES:
            return None, "", ""
        name = unquote(url.split("?")[0].rstrip("/").split("/")[-1]) or "document"
        return blob, name[:180], "application/pdf" if blob[:5] == b"%PDF-" else ""
    except Exception:  # noqa: BLE001
        return None, "", ""


def fetch_one(s: requests.Session, cand: dict) -> dict:
    url = cand["url"]
    try:
        r = s.get(url, timeout=120, stream=True, headers={"Referer": cand.get("source_url") or ""})
        if r.status_code != 200:
            return {**cand, "status": "http_error", "http": r.status_code}
        buf = bytearray()
        for chunk in r.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > MAX_BYTES:
                return {**cand, "status": "too_large", "bytes": len(buf)}
        blob = bytes(buf)
        name = filename_from_headers(r, url)
        content_type = r.headers.get("content-type", "")
        etag = r.headers.get("etag")
        last_modified = r.headers.get("last-modified")
    except requests.exceptions.SSLError:
        # 일부 보험사(AIG 등)는 파이썬 TLS 핸드셰이크를 끊는다 — curl로 대신 받는다
        blob, name, content_type = curl_download(url)
        if blob is None:
            return {**cand, "status": "error", "error": "tls_blocked"}
    except Exception as e:  # noqa: BLE001
        return {**cand, "status": "error", "error": str(e)[:200]}
    try:
        sha = hashlib.sha256(blob).hexdigest()
        is_pdf = blob[:5] == b"%PDF-"
        if is_pdf:
            text, method = extract_pdf_text(blob)
        else:
            text, method = visible_html(blob), "html_text"
        low = len(text.strip()) < 400 or bool(re.search(
            r"doesn't work properly|Access Denied|403 Forbidden|페이지를 찾을 수|서비스 접근 제한", text[:800], re.I))
        quality = text_problem(text)
        low = low or quality is not None
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        (RAW_DIR / f"{sha}.bin").write_bytes(blob)
        TEXT_DIR.mkdir(parents=True, exist_ok=True)
        if text.strip():
            (TEXT_DIR / f"{sha}.txt").write_text(text, encoding="utf-8")
        return {**cand, "status": "ok", "sha256": sha, "bytes": len(blob), "filename": name,
                "format": "pdf" if is_pdf else "html", "extractor": method,
                "text_chars": len(text), "low_value": low, "truncated": len(text) >= MAX_TEXT,
                "text_quality": quality,
                "content_type": content_type}
    except Exception as e:  # noqa: BLE001
        return {**cand, "status": "error", "error": str(e)[:200]}


def save_state(checkpoint: dict, docs: list[dict]) -> None:
    uniq = {d["sha256"]: d for d in docs}
    CHECKPOINT.write_text(json.dumps(checkpoint, ensure_ascii=False), encoding="utf-8")
    NEW_DOCS.write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "documents": list(uniq.values())}, ensure_ascii=False) + "\n",
                        encoding="utf-8")


def recheck_changed(s: requests.Session, checkpoint: dict, limit: int) -> int:
    """이미 받은 문서 중 원본이 바뀐 것(ETag/Last-Modified 변경)을 찾아 재수집 대상으로 되돌린다.

    URL 이 같아도 개정 약관으로 파일이 갱신되는 경우를 잡기 위한 것이다(증분 수집의 '갱신·변경').
    변경이 확인된 URL 은 체크포인트에서 지워 다음 수집에서 다시 받는다. 가짜 판정은 하지 않는다.
    """
    if limit <= 0:
        return 0
    rows = [(u, v) for u, v in checkpoint.items()
            if v.get("status") == "ok" and not is_blocked(u) and (v.get("etag") or v.get("last_modified"))]
    rows.sort(key=lambda kv: kv[1].get("at") or "")
    changed = checked = 0
    for url, meta in rows[:limit]:
        headers = {}
        if meta.get("etag"):
            headers["If-None-Match"] = meta["etag"]
        if meta.get("last_modified"):
            headers["If-Modified-Since"] = meta["last_modified"]
        try:
            r = s.head(url, timeout=30, allow_redirects=True, headers=headers)
        except Exception:  # noqa: BLE001
            continue
        checked += 1
        if r.status_code == 200:
            changed += 1
            checkpoint.pop(url, None)
        time.sleep(0.1)
    log(f"[recheck] 확인 {checked}건 · 변경 {changed}건(다음 수집에서 재다운로드)")
    return changed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=int(os.environ.get("INSU_DOC_BUDGET", "600")))
    ap.add_argument("--per-insurer", type=int, default=int(os.environ.get("INSU_PER_INSURER", "90")))
    ap.add_argument("--insurer", default=None)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--kinds", default=os.environ.get("INSU_KINDS", ""), help="쉼표 구분 문서종류만 수집")
    ap.add_argument("--recheck", type=int, default=0,
                    help="이미 받은 문서 중 N건을 HEAD 로 재확인해 바뀐 것만 재수집(기본 0)")
    ap.add_argument("--backfill", action="store_true",
                    help="초기 대량 모드: 종류별 할당량 4배·보험사당 상한 4배로 최대한 끌어모은다")
    args = ap.parse_args()

    checkpoint = load_json(CHECKPOINT, {})
    prev_new = load_json(NEW_DOCS, {"documents": []})
    candidates = build_candidates(checkpoint, args.insurer)
    if args.kinds:
        keep = {k.strip() for k in args.kinds.split(",") if k.strip()}
        candidates = [c for c in candidates if c["doc_kind"] in keep]
    # 기본(일일) 실행은 증분: 체크포인트에 있는 URL 은 이미 후보에서 빠져 있다.
    # --backfill 은 아직 한 번도 안 받은 것을 할당량 제한 없이 넓게 가져간다.
    mode = "backfill" if args.backfill else "incremental"
    log(f"[{mode}] 후보 {len(candidates)}건 (이미 받은 URL {len(checkpoint)}건)")
    if not candidates:
        log("새로 받을 문서 없음 — 증분 수집 종료")
        return 0
    scale = 4 if args.backfill else 1
    cap = args.per_insurer * (4 if args.backfill else 1)
    chosen = pick(candidates, args.budget, cap, scale)
    # 표에 없는 호스트도 받기 직전에 robots.txt 로 확인한다
    gate = RobotsGate()
    denied = [c for c in chosen if not gate.allowed(c["url"])]
    if denied:
        chosen = [c for c in chosen if c not in denied]
        log(f"[robots] 금지 또는 확인 불가 {len(denied)}건 제외 · 보험사 "
            + ", ".join(sorted({c["insurer"] or "" for c in denied})))
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    if args.recheck:
        recheck_changed(s, checkpoint, args.recheck)
    docs = list(prev_new.get("documents") or [])
    ok = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_one, s, c): c for c in chosen}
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
                    docs.append({
                        "sha256": res["sha256"], "title": res.get("filename") or "",
                        "insurer_id": res["insurer_id"], "insurer": res["insurer"],
                        "product_name": res.get("product_name"), "product_code": res.get("product_code"),
                        "product_group": res.get("product_group"), "product_kind": res.get("product_kind"),
                        "doc_kind": res.get("doc_kind"), "sale_start": res.get("sale_start"),
                        "sale_end": res.get("sale_end"), "version_status": res.get("version_status"),
                        "source_url": res["url"], "source_system": res.get("source"),
                        "format": res.get("format"), "extractor": res.get("extractor"),
                        "text_chars": res.get("text_chars"), "low_value": res.get("low_value"),
                        "truncated": res.get("truncated", False), "text_quality": res.get("text_quality"),
                        "bytes": res.get("bytes"),
                        "indexed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    })
            if i % 10 == 0:
                save_state(checkpoint, docs)
                log(f"  {i}/{len(chosen)} · 저장 {ok} · {int(time.time()-t0)}s")
    # sha 중복 제거(같은 파일이 여러 상품에 걸릴 수 있음)
    uniq: dict[str, dict] = {}
    for d in docs:
        uniq.setdefault(d["sha256"], d)
    NEW_DOCS.write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "documents": list(uniq.values())}, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
    CHECKPOINT.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    stats = {"requested": len(chosen), "ok": ok, "known_urls": len(checkpoint),
             "unique_docs": len(uniq), "seconds": int(time.time() - t0)}
    log(json.dumps(stats, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    # PyMuPDF는 인터프리터 종료 때 MuPDF 컨텍스트를 정리하면서
    # 세그멘테이션 오류로 죽는 경우가 있다(Python 3.12 + 구버전 PyMuPDF).
    # main()이 끝나면 모든 파일 쓰기와 스레드풀 종료가 끝난 상태이므로,
    # 정상 종료 경로를 건너뛰고 바로 나간다. (atexit 핸들러는 이 스크립트에 없다.)
    _code = 0
    try:
        _code = main()
    except SystemExit as _e:
        _code = _e.code if isinstance(_e.code, int) else (0 if _e.code is None else 1)
    except BaseException:
        import traceback
        traceback.print_exc()
        _code = 1
    try:
        sys.stdout.flush()
    except Exception:
        pass
    try:
        sys.stderr.flush()
    except Exception:
        pass
    os._exit(_code if isinstance(_code, int) else 0)

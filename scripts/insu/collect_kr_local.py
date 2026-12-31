#!/usr/bin/env python3
"""한국 IP 전용 수집기 — 클라우드(해외 IP)에서 막힌 원천을 집 아이맥·회사 맥미니에서 수집한다.

왜 필요한가
    손해보험협회(knia.or.kr·kpub.knia.or.kr)와 보험다모아(e-insmarket.or.kr)는 해외 IP에서
    TCP 연결이 끊긴다(2026-12-06 실측). 클라우드 파이프라인은 이 원천을 'blocked'로만 기록한다.
    이 스크립트는 **한국 IP 맥에서** 실행해 같은 원천을 수집하고, 기존 정본 형식
    (`data/insu_products/*.json`, `data/insu_associations.json`)에 **덮어쓰지 않고 병합**한다.
    이후 `fetch_docs.py → build_index.py → build_type_coverage.py → sync_archive.py →
    check_consistency.py` 파이프라인이 그대로 이어받는다.

안전장치
    - 한국 IP 확인: ipinfo.io → ip-api.com 순으로 국가를 확인하고, KR 이 아니면 아무것도 쓰지 않고 중단.
      (테스트용 `--force-kr` 는 로그에 남긴다.)
    - 병합 보호: 기존 파일을 `data/insu/backup/<UTC>/` 에 백업하고, 병합 결과가 기존보다
      줄어들면 쓰지 않는다(RULE #75 실데이터 회귀 금지).
    - `--dry-run`: 네트워크 수집·파싱만 하고 파일은 쓰지 않는다.

사용 (맥에서)
    python3 scripts/insu/collect_kr_local.py --dry-run          # 접속·파싱만 확인
    python3 scripts/insu/collect_kr_local.py --backfill         # 초기: 최대한 많이
    python3 scripts/insu/collect_kr_local.py                     # 이후: 신규·갱신분만
    python3 scripts/insu/collect_kr_local.py --pipeline          # 수집 후 파이프라인까지 한 번에
    python3 scripts/insu/collect_kr_local.py --selftest          # 오프라인 파서·병합 단위 점검
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

try:  # 원천별 수집 모듈(한국 IP 전용 공시실·보험다모아)
    from kr_disclosure import (harvest_hyundai, harvest_heungkuk, harvest_mg,
                               harvest_insmarket as harvest_insmarket_catalog)
    KR_DISCLOSURE = True
except Exception:  # noqa: BLE001
    KR_DISCLOSURE = False

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PRODUCTS_DIR = DATA / "insu_products"
PRODUCTS_INDEX = DATA / "insu_products_index.json"
ASSOC = DATA / "insu_associations.json"
BACKUP_DIR = DATA / "insu" / "backup"

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"}

KNIA = "https://www.knia.or.kr"
KPUB = "https://kpub.knia.or.kr"
INSMARKET = "https://www.e-insmarket.or.kr"

KIND_WORDS = ((("사업방법서",), "business_method"),
              (("상품요약서", "요약서"), "product_summary"),
              (("상품설명서", "설명서"), "product_description"),
              (("약관",), "policy_terms"))
DOC_EXT = (".pdf", ".hwp", ".hwpx", ".doc", ".docx", ".zip", ".txt")

# 한국 IP에서만 접근되는 보험사 공시실(맥에서 --url insurer-005=... 로 덮어쓸 수 있다)
INSURER_TARGETS = [
    {"id": "insurer-002", "insurer": "현대해상", "url": "https://www.hi.co.kr/",
     "hint": "공시실·상품약관"},
    # 메리츠화재(insurer-005)는 뺐다 — 자동 접속을 막아 같은 IP의 사용자 접속까지 끊길 수 있다(2026-12-22)
    {"id": "insurer-006", "insurer": "한화손해보험", "url": "https://www.hwgeneralins.com/",
     "hint": "공시실·상품약관"},
    {"id": "insurer-009", "insurer": "MG손해보험", "url": "https://www.mggeneralins.com/",
     "hint": "공시실·상품약관"},
    {"id": "insurer-012", "insurer": "하나손해보험", "url": "https://www.hanainsure.co.kr/",
     "hint": "공시실·상품약관"},
    {"id": "insurer-013", "insurer": "삼성생명", "url": "https://www.samsunglife.com/",
     "hint": "상품공시·약관"},
    {"id": "insurer-014", "insurer": "한화생명", "url": "https://www.hanwhalife.com/",
     "hint": "상품공시·약관"},
    {"id": "insurer-015", "insurer": "교보생명", "url": "https://www.kyobo.com/",
     "hint": "상품공시·약관"},
    {"id": "insurer-019", "insurer": "DB생명", "url": "https://www.dblife.co.kr/",
     "hint": "상품공시·약관"},
    {"id": "insurer-029", "insurer": "IBK연금보험", "url": "https://www.ibkpe.com/",
     "hint": "상품공시·약관"},
]

# JS 앱으로만 그려지는 사이트(Playwright 필요)
PLAYWRIGHT_HINT = {"insurer-002", "insurer-012"}


def log(msg: str) -> None:
    print(msg, flush=True)


def kst() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- 접속 국가 확인
def detect_country(timeout: int = 12) -> str | None:
    for url, key in (("https://ipinfo.io/json", "country"),
                     ("http://ip-api.com/json/?fields=countryCode", "countryCode")):
        try:
            r = requests.get(url, timeout=timeout, headers=HEADERS)
            if r.status_code == 200:
                v = (r.json() or {}).get(key)
                if isinstance(v, str) and len(v) == 2:
                    return v.upper()
        except Exception:  # noqa: BLE001
            continue
    return None


def guard_country(args) -> str:
    if args.force_kr:
        log("! --force-kr: 국가 확인을 건너뜁니다(테스트·수동 실행 전용, 로그에 기록됨)")
        return "FORCED"
    country = detect_country()
    log(f"접속 국가: {country or '확인 불가'}")
    if country != "KR":
        raise SystemExit(
            "중단: 한국 IP가 아닙니다(국가=%s). 이 수집기는 집 아이맥·회사 맥미니(한국 회선)에서만 "
            "실행합니다. 기존 데이터를 보호하기 위해 아무것도 쓰지 않았습니다." % (country or "?"))
    return "KR"


# ---------------------------------------------------------------- 문서 링크 추출
def kind_of(label: str, url: str = "") -> str | None:
    hay = f"{label} {url}"
    for words, kind in KIND_WORDS:
        if any(w in hay for w in words):
            return kind
    return None


def extract_docs(html: str, base: str, limit: int = 400) -> list[dict]:
    """HTML 한 장에서 약관·요약서·사업방법서 링크를 뽑는다(서버 렌더링 공통)."""
    out: dict[str, dict] = {}
    for href, label in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
        label = clean(label)[:200]
        url = urljoin(base, href.strip())
        low = url.lower()
        if not (low.endswith(DOC_EXT) or ".pdf" in low or "download" in low or "filedown" in low):
            continue
        kind = kind_of(label, url)
        if not kind:
            continue
        out.setdefault(url, {"kind": kind, "url": url, "label": label or url.rsplit("/", 1)[-1]})
        if len(out) >= limit:
            break
    return list(out.values())


def extract_items(html: str, base: str, agency: str, agency_key: str, board: str,
                  category: str, limit: int = 60) -> list[dict]:
    """게시판 목록에서 제목·게시일·원문 링크를 뽑는다(공통 파서)."""
    items = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S | re.I):
        m = re.search(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', tr, re.S | re.I)
        if not m:
            continue
        title = clean(m.group(2))
        if len(title) < 8 or title.endswith("목록"):
            continue
        url = urljoin(base, m.group(1))
        if "javascript" in url.lower() or url.endswith("#"):
            continue
        dm = re.search(r"(20\d\d)[.\-/](\d{1,2})[.\-/](\d{1,2})", clean(tr))
        published = f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}" if dm else None
        items.append({"id": f"{agency_key}:{hashlib.sha1(url.encode()).hexdigest()[:12]}",
                      "agency": agency, "agency_key": agency_key, "board": board,
                      "category": category, "title": title[:220],
                      "published_at": published, "url": url, "department": None})
        if len(items) >= limit:
            break
    return items


def board_links(html: str, base: str, hints: tuple[str, ...]) -> list[str]:
    out = []
    for href, label in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
        text = clean(label)
        if any(h in text for h in hints):
            url = urljoin(base, href)
            if urlparse(url).netloc and url not in out:
                out.append(url)
    return out


def crawl_docs(s: requests.Session, starts: list[str], max_pages: int = 12,
               max_docs: int = 800, delay: float = 0.4) -> tuple[list[dict], list[dict]]:
    """같은 호스트 안에서 목록 페이지를 따라가며 문서 링크를 모은다.

    반환: (docs, visited_log)
    """
    seen_pages: set[str] = set()
    queue = [u for u in starts if u]
    docs: dict[str, dict] = {}
    visited: list[dict] = []
    while queue and len(seen_pages) < max_pages and len(docs) < max_docs:
        url = queue.pop(0)
        host = urlparse(url).netloc
        if url in seen_pages or not host:
            continue
        seen_pages.add(url)
        try:
            r = s.get(url, timeout=40)
            r.raise_for_status()
            r.encoding = r.encoding or "utf-8"
        except Exception as e:  # noqa: BLE001
            visited.append({"url": url, "status": "error", "error": str(e)[:120]})
            continue
        found = extract_docs(r.text, url)
        for d in found:
            docs.setdefault(d["url"], d)
        visited.append({"url": url, "status": "ok", "docs": len(found)})
        # 다음 페이지·하위 목록 후보를 같은 호스트로 제한해 추가
        for nxt in board_links(r.text, url, ("약관", "공시", "상품", "다음", "more", "더보기", ">")):
            if urlparse(nxt).netloc == host and nxt not in seen_pages:
                queue.append(nxt)
        time.sleep(delay)
    return list(docs.values()), visited


# ---------------------------------------------------------------- 원천별 수집
def harvest_knia(s: requests.Session) -> dict:
    """손해보험협회 보도자료·공지 + 전 손보사 공시 링크."""
    out = {"items": [], "docs": [], "sources": [], "blocked": []}
    try:
        r = s.get(KNIA + "/", timeout=30)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        out["blocked"].append({"agency": "손해보험협회", "url": KNIA, "status": "error",
                               "note": str(e)[:180]})
        return out
    links = board_links(r.text, KNIA + "/", ("보도자료", "공지사항", "보험뉴스", "자료실"))
    log(f"[손해보험협회] 게시판 링크 {len(links)}개")
    for url in links[:8]:
        html = ""
        try:
            rr = s.get(url, timeout=30)
            rr.raise_for_status()
            html = rr.text
        except Exception as e:  # noqa: BLE001
            out["blocked"].append({"agency": "손해보험협회", "url": url, "status": "error",
                                   "note": str(e)[:120]})
            continue
        label = "보도자료" if "보도" in url else "공지" if "공지" in url or "notice" in url else "자료"
        items = extract_items(html, url, "손해보험협회", "knia", label, label)
        out["items"].extend(items)
        out["sources"].append({"agency": "손해보험협회", "agency_key": "knia", "board": label,
                               "url": url, "items": len(items), "status": "ok", "error": None})
        log(f"  {label}: {len(items)}건")
    return out


def harvest_kpub(s: requests.Session, targets: list[dict], max_pages: int) -> dict:
    """손해보험협회 공시실(kpub) — 전 손보사 공시 상품·약관 링크."""
    out = {"docs_by_insurer": {}, "visited": [], "blocked": []}
    try:
        r = s.get(KPUB + "/", timeout=30)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        out["blocked"].append({"agency": "손해보험협회 공시실", "url": KPUB, "status": "error",
                               "note": str(e)[:180]})
        return out
    insurer_names = [t["insurer"] for t in targets]
    starts: dict[str, list[str]] = {}
    for href, label in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r.text, re.S | re.I):
        text = clean(label)
        for name in insurer_names:
            if name.replace("손해보험", "") in text or name in text:
                starts.setdefault(name, []).append(urljoin(KPUB + "/", href))
    for name, urls in starts.items():
        docs, visited = crawl_docs(s, urls[:3], max_pages=max_pages)
        out["docs_by_insurer"].setdefault(name, []).extend(docs)
        out["visited"].extend(visited[:5])
        log(f"[공시실] {name}: 문서 링크 {len(docs)}건")
    if not starts:
        out["blocked"].append({"agency": "손해보험협회 공시실", "url": KPUB, "status": "no_links",
                               "note": "홈에서 보험사별 공시 링크를 찾지 못함(사이트 구조 변경 가능)"})
    return out


def harvest_insmarket(s: requests.Session, max_pages: int) -> dict:
    """보험다모아(e-insmarket) — 상품·비교 데이터."""
    out = {"docs": [], "items": [], "visited": [], "blocked": []}
    try:
        r = s.get(INSMARKET + "/", timeout=30)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        out["blocked"].append({"agency": "보험다모아", "url": INSMARKET, "status": "error",
                               "note": str(e)[:180]})
        return out
    starts = board_links(r.text, INSMARKET + "/", ("상품", "비교", "검색", "공시", "약관"))
    docs, visited = crawl_docs(s, starts[:6], max_pages=max_pages)
    out["docs"], out["visited"] = docs, visited
    log(f"[보험다모아] 문서 링크 {len(docs)}건 · 페이지 {len(visited)}장")
    return out


def harvest_insurers(s: requests.Session, targets: list[dict], max_pages: int) -> dict:
    out = {"docs_by_insurer": {}, "visited": [], "failed": []}
    for t in targets:
        try:
            r = s.get(t["url"], timeout=40)
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            out["failed"].append({"insurer_id": t["id"], "url": t["url"], "error": str(e)[:120]})
            log(f"[{t['insurer']}] 홈 접속 실패: {str(e)[:80]}")
            continue
        starts = [t["url"]] + board_links(r.text, t["url"], ("공시", "약관", "상품", "자료실"))
        docs, visited = crawl_docs(s, starts[:8], max_pages=max_pages)
        out["docs_by_insurer"][t["id"]] = {"insurer": t["insurer"], "docs": docs}
        out["visited"].extend(visited[:3])
        log(f"[{t['insurer']}] 문서 링크 {len(docs)}건")
    return out


def harvest_playwright(targets: list[dict], max_pages: int) -> dict:
    """JS 앱 공시실용(선택). playwright 미설치면 조용히 건너뛴다."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:  # noqa: BLE001
        log("! playwright 미설치 — JS 사이트 수집 건너뜀(설치: pip3 install playwright && playwright install chromium)")
        return {"docs_by_insurer": {}, "visited": [], "failed": [{"note": "playwright_missing"}]}
    out = {"docs_by_insurer": {}, "visited": [], "failed": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(user_agent=UA, locale="ko-KR")
        for t in targets:
            page = ctx.new_page()
            try:
                page.goto(t["url"], wait_until="networkidle", timeout=45000)
                html = page.content()
                hrefs = page.eval_on_selector_all("a", "els => els.map(e => [e.href, e.innerText])")
                joined = "".join(f'<a href="{h}">{lbl}</a>' for h, lbl in hrefs)
                docs = extract_docs(joined or html, t["url"])
                # 약관 링크가 없으면 공시실 메뉴를 한 단계 더 연다
                if not docs:
                    for lbl in ("공시실", "상품공시", "약관"):
                        try:
                            page.get_by_text(lbl, exact=False).first.click(timeout=4000)
                            page.wait_for_timeout(1500)
                            hrefs = page.eval_on_selector_all("a", "els => els.map(e => [e.href, e.innerText])")
                            docs = extract_docs("".join(f'<a href="{h}">{lbl}</a>' for h, lbl in hrefs), t["url"])
                            if docs:
                                break
                        except Exception:  # noqa: BLE001
                            continue
                out["docs_by_insurer"][t["id"]] = {"insurer": t["insurer"], "docs": docs}
                log(f"[PW {t['insurer']}] 문서 링크 {len(docs)}건")
            except Exception as e:  # noqa: BLE001
                out["failed"].append({"insurer_id": t["id"], "url": t["url"], "error": str(e)[:120]})
                log(f"[PW {t['insurer']}] 실패: {str(e)[:80]}")
            finally:
                page.close()
        browser.close()
    return out


# ---------------------------------------------------------------- 병합(덮어쓰기 금지)
def _backup(paths: list[Path]) -> str | None:
    if not paths:
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = BACKUP_DIR / stamp
    dest.mkdir(parents=True, exist_ok=True)
    for p in paths:
        if p.exists():
            shutil.copy2(p, dest / p.name)
    # 공개 저장소에 로컬 절대경로를 남기지 않도록 저장소 기준 상대경로로 기록한다.
    return str(dest.relative_to(ROOT))


def _norm(name: str) -> str:
    return re.sub(r"[\s·\-_()\[\]]+", "", name or "").lower()


def merge_docs_into_product_file(path: Path, insurer_id: str, insurer: str,
                                 docs: list[dict], source: str, dry_run: bool) -> dict:
    """공시 문서 링크를 보험사 파일에 병합한다. 기존 products/documents 는 그대로 둔다."""
    cur = load(path, {})
    old_docs = cur.get("documents") or []
    by_url = {d.get("url"): d for d in old_docs if d.get("url")}
    added = 0
    for d in docs:
        if d["url"] in by_url:
            continue
        by_url[d["url"]] = {"kind": d["kind"], "url": d["url"], "label": d.get("label"),
                            "source": source, "collected_at": kst()}
        added += 1
    meta = {
        "schema": cur.get("schema") or "letsinsu.products.v1",
        "updated_at": kst(),
        "insurer_id": insurer_id,
        "insurer": insurer,
        "sources": sorted(set((cur.get("sources") or []) + [source])),
        "products": cur.get("products") or [],
        "documents": list(by_url.values()),
    }
    counts = cur.get("counts") or {}
    meta["counts"] = {
        "products": len(meta["products"]),
        "versions": sum(len(p.get("versions") or []) for p in meta["products"]),
        "documents": sum(len(v.get("docs") or []) for p in meta["products"] for v in (p.get("versions") or []))
                     + len(meta["documents"]),
    }
    # 병합 가드: 기존보다 줄어들면 쓰지 않는다
    if (counts.get("documents") or 0) > meta["counts"]["documents"]:
        log(f"! {insurer}: 병합 결과 문서 수가 기존({counts['documents']})보다 적어 건너뜀")
        return {"added": 0, "skipped": True}
    if added and not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return {"added": added, "total_documents": meta["counts"]["documents"]}


def merge_products_into_product_file(path: Path, insurer_id: str, insurer: str,
                                    products: list[dict], source: str, dry_run: bool) -> dict:
    """공시실 수집 상품(판매기간·문서 포함)을 보험사 파일에 병합한다.

    같은 상품코드는 새 수집 결과로 교체하고, 다른 원천이 넣은 기존 상품은 그대로 둔다.
    병합 결과 문서 수가 기존보다 줄면 쓰지 않는다(RULE #75)."""
    cur = load(path, {})
    old_products = cur.get("products") or []
    old_docs_in_versions = sum(len(v.get("docs") or []) for p in old_products for v in (p.get("versions") or []))
    old_counts = cur.get("counts") or {}
    old_total_docs = int(old_counts.get("documents") or 0) or (old_docs_in_versions + len(cur.get("documents") or []))

    new_codes = {p["code"] for p in products}
    keep = [p for p in old_products if p.get("code") not in new_codes]
    old_by_code = {p.get("code"): p for p in old_products}
    added = updated = 0
    merged_products = []
    for p in products:
        prev = old_by_code.get(p["code"])
        if prev is None:
            added += 1
        else:
            updated += 1
        merged_products.append({**(prev or {}), **p, "source": source})
    all_products = keep + merged_products
    docs = sum(len(v.get("docs") or []) for p in all_products for v in (p.get("versions") or []))
    documents = cur.get("documents") or []
    meta = {
        "schema": cur.get("schema") or "letsinsu.products.v1",
        "updated_at": kst(),
        "insurer_id": insurer_id,
        "insurer": insurer,
        "sources": sorted(set((cur.get("sources") or []) + [source])),
        "products": all_products,
        "documents": documents,
        "counts": {"products": len(all_products),
                   "versions": sum(len(p.get("versions") or []) for p in all_products),
                   "documents": docs + len(documents)},
    }
    if old_total_docs and meta["counts"]["documents"] < old_total_docs:
        log(f"! {insurer}: 병합 결과 문서 수({meta['counts']['documents']})가 기존({old_total_docs})보다 적어 건너뜀")
        return {"added": 0, "updated": 0, "skipped": True, "total_documents": old_total_docs}
    if (added or updated) and not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return {"added": added, "updated": updated,
            "total_documents": meta["counts"]["documents"],
            "total_products": len(all_products)}


def merge_associations(items: list[dict], sources: list[dict], dry_run: bool) -> dict:
    cur = load(ASSOC, {"schema": "letsinsu.associations.v1", "items": [], "sources": [], "blocked": []})
    by_id = {i.get("id"): i for i in cur.get("items") or []}
    added = 0
    for it in items:
        if it["id"] in by_id:
            continue
        by_id[it["id"]] = it
        added += 1
    src = {(s.get("agency_key"), s.get("board")): s for s in cur.get("sources") or []}
    for s in sources:
        src[(s.get("agency_key"), s.get("board"))] = s
    all_items = list(by_id.values())
    from collections import Counter
    payload = {
        "schema": cur.get("schema") or "letsinsu.associations.v1",
        "updated_at": kst(),
        "counts": {"items": len(all_items),
                   "by_agency": dict(Counter(i.get("agency") or "미상" for i in all_items)),
                   "by_category": dict(Counter(i.get("category") or "미상" for i in all_items)),
                   "sources_ok": sum(1 for s in src.values() if s.get("status") == "ok"),
                   "sources_error": sum(1 for s in src.values() if s.get("status") != "ok"),
                   "sources_stale": sum(1 for s in src.values() if s.get("status") == "stale")},
        "sources": list(src.values()),
        "blocked": cur.get("blocked") or [],
        "items": all_items,
    }
    if len(all_items) < len(cur.get("items") or []):
        log("! 협회 항목이 줄어들어 쓰지 않음")
        return {"added": 0, "skipped": True}
    if added and not dry_run:
        ASSOC.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"added": added, "total": len(all_items)}


def refresh_products_index(dry_run: bool) -> None:
    """data/insu_products/*.json 의 실측 counts 로 인덱스 행을 다시 맞춘다.

    인덱스에 행이 없는 보험사(이번에 처음 수집한 7개사)는 파일에서 새 행을 만든다."""
    index = load(PRODUCTS_INDEX, {})
    rows = index.get("insurers") or []
    known = {r.get("id") for r in rows}
    for path in sorted(PRODUCTS_DIR.glob("insurer-*.json")):
        iid = path.stem
        if iid in known:
            continue
        d = load(path, {})
        if not (d.get("counts") or d.get("products")):
            continue
        versions = [v for p in d.get("products") or [] for v in (p.get("versions") or [])]
        rows.append({"id": iid, "insurer": d.get("insurer") or iid,
                     "products": 0, "versions": 0, "documents": 0,
                     "sale_status": {st: sum(1 for v in versions if v.get("status") == st)
                                     for st in ("판매중", "판매중지")},
                     "sources": d.get("sources") or []})
        known.add(iid)
    if not rows:
        return
    rows.sort(key=lambda r: r.get("id") or "")
    total = {"products": 0, "versions": 0, "documents": 0}
    for row in rows:
        d = load(PRODUCTS_DIR / f"{row['id']}.json", {})
        c = d.get("counts") or {}
        for k in total:
            total[k] += int(c.get(k) or 0)
        row["products"] = int(c.get("products") or row.get("products") or 0)
        row["versions"] = int(c.get("versions") or row.get("versions") or 0)
        row["documents"] = int(c.get("documents") or row.get("documents") or 0)
        if d.get("sources"):
            row["sources"] = d["sources"]
    index["insurers"] = rows
    index["counts"] = {"insurers": len(rows), **total}
    index["updated_at"] = kst()
    if not dry_run:
        PRODUCTS_INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- 파이프라인 연결
def run_pipeline(args) -> int:
    steps = [
        ["fetch_docs.py", "--backfill", "--recheck", "40"] if args.backfill else ["fetch_docs.py", "--recheck", "40"],
        ["collect_kr_sales.py", "--months", "6"],   # 손해보험협회 종목별 보험료(한국 IP 전용)
        ["build_index.py"],
        ["build_type_coverage.py"],
        ["sync_archive.py"],
        ["check_consistency.py"],
    ]
    code = 0
    for cmd in steps:
        full = [sys.executable, "-u", str(Path(__file__).with_name(cmd[0]))] + cmd[1:]
        # fetch_docs 는 --incremental 플래그가 없으므로 제거
        full = [x for x in full if x != "--incremental"]
        log(f"\n▶ {' '.join(cmd)}")
        p = subprocess.run(full, cwd=ROOT)
        if p.returncode != 0:
            code = p.returncode
            log(f"! {cmd[0]} 종료코드 {p.returncode}")
    return code


# ---------------------------------------------------------------- 단위 점검(오프라인)
FIXTURE = """<html><body>
<table>
<tr><td>1</td><td>2026-12-05</td><td><a href="/board/view.do?no=11">2026년 손해보험 시장 동향 보도자료</a></td></tr>
<tr><td>2</td><td>2026.12.01</td><td><a href="/board/view.do?no=10">12월 공지사항 안내드립니다</a></td></tr>
</table>
<a href="/down/약관/화재보험_보통약관.pdf">화재보험 보통약관</a>
<a href="/down/요약서/운전자보험_상품요약서.pdf">운전자보험 상품요약서</a>
<a href="/down/기타/회사소개.pdf">회사소개</a>
</body></html>"""


def selftest() -> int:
    docs = extract_docs(FIXTURE, "https://kpub.knia.or.kr/")
    kinds = sorted(d["kind"] for d in docs)
    assert kinds == ["policy_terms", "product_summary"], kinds
    assert all(d["url"].startswith("https://kpub.knia.or.kr/down/") for d in docs)
    items = extract_items(FIXTURE, "https://www.knia.or.kr/", "손해보험협회", "knia", "보도자료", "보도자료")
    assert len(items) == 2, len(items)
    assert items[0]["published_at"] == "2026-12-05", items[0]
    assert items[1]["published_at"] == "2026-12-01", items[1]
    assert kind_of("사업방법서") == "business_method"
    assert kind_of("무관한 문서") is None
    # 병합 가드: 기존보다 적으면 쓰지 않는다
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "insurer-999.json"
        p.write_text(json.dumps({"counts": {"documents": 5}, "documents": [],
                                 "products": [], "sources": []}), encoding="utf-8")
        r = merge_docs_into_product_file(p, "insurer-999", "테스트", [], "KR-local", dry_run=False)
        assert r.get("skipped") is True, r
    log("selftest OK")
    return 0


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force-kr", action="store_true", help="국가 확인 생략(테스트 전용)")
    ap.add_argument("--backfill", action="store_true", help="초기 대량: 페이지·문서 상한을 크게")
    ap.add_argument("--max-pages", type=int, default=None)
    ap.add_argument("--only", default="", help="쉼표 구분: knia,kpub,insmarket,compare,insurers,playwright")
    ap.add_argument("--url", action="append", default=[], help="insurer-005=https://... 형식 덮어쓰기")
    ap.add_argument("--pipeline", action="store_true", help="수집 후 fetch_docs→…→check_consistency 실행")
    ap.add_argument("--max-resolve", type=int, default=4000,
                    help="현대해상 첸부파일 경로 확인 상한(실행당, 캐시로 재개)")
    ap.add_argument("--limit-products", type=int, default=None, help="시험용 상품 수 제한")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    wanted = {x.strip() for x in args.only.split(",") if x.strip()}
    max_pages = args.max_pages or (40 if args.backfill else 8)
    country = guard_country(args)

    targets = [dict(t) for t in INSURER_TARGETS]
    for u in args.url:
        if "=" not in u:
            continue
        iid, url = u.split("=", 1)
        for t in targets:
            if t["id"] == iid:
                t["url"] = url

    s = requests.Session()
    s.headers.update(HEADERS)
    result = {"at": kst(), "country": country, "mode": "backfill" if args.backfill else "incremental",
              "dry_run": args.dry_run, "sources": {}, "blocked": []}

    assoc_items: list[dict] = []
    assoc_sources: list[dict] = []
    docs_by_insurer: dict[str, dict] = {}
    products_by_insurer: dict[str, dict] = {}

    def add_products(res: dict) -> None:
        """공시실 수집 결과(products)를 보험사별 버킷에 넣는다."""
        iid = res.get("insurer_id")
        if not iid or not res.get("products"):
            return
        b = products_by_insurer.setdefault(iid, {"insurer": res["insurer"], "products": [],
                                                 "source": res["source"]})
        b["products"].extend(res["products"])

    def run_source(name: str, fn) -> dict | None:
        """원천 하나가 접속 오류로 죽어도 나머지 원천 수집은 계속한다."""
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            log(f"[{name}] 수집 실패: {type(e).__name__}: {e}")
            result["sources"][name] = {"error": f"{type(e).__name__}: {e}"}
            return None

    if not wanted or "hyundai" in wanted:
        if not KR_DISCLOSURE:
            log("! kr_disclosure 모듈을 불러오지 못해 현대해상 수집을 건너뜀")
        else:
            r = run_source("hyundai", lambda: harvest_hyundai(s, limit_products=args.limit_products, max_resolve=args.max_resolve))
            if r:
                add_products(r)
                result["sources"]["hyundai"] = {"products": len(r["products"]), **(r.get("stats") or {})}

    if not wanted or "heungkuk" in wanted:
        if KR_DISCLOSURE:
            r = run_source("heungkuk", lambda: harvest_heungkuk(s))
            if r:
                add_products(r)
                result["sources"]["heungkuk"] = {"products": len(r["products"]), **(r.get("stats") or {})}

    if not wanted or "mg" in wanted:
        if KR_DISCLOSURE:
            r = run_source("mg", lambda: harvest_mg(s))
            if r:
                add_products(r)
                result["sources"]["mg"] = {"products": len(r["products"]), **(r.get("stats") or {})}

    if not wanted or "knia" in wanted:
        r = run_source("knia", lambda: harvest_knia(s))
        if r:
            assoc_items += r["items"]
            assoc_sources += r["sources"]
            result["blocked"] += r["blocked"]
            result["sources"]["knia"] = {"items": len(r["items"]), "blocked": len(r["blocked"])}

    if not wanted or "kpub" in wanted:
        r = run_source("kpub", lambda: harvest_kpub(s, targets, max_pages))
        if r:
            result["blocked"] += r["blocked"]
            name_to_target = {t["insurer"]: t for t in targets}
            for name, docs in r["docs_by_insurer"].items():
                t = name_to_target.get(name)
                if t:
                    docs_by_insurer.setdefault(t["id"], {"insurer": t["insurer"], "docs": []})["docs"].extend(docs)
            result["sources"]["kpub"] = {"insurers": len(r["docs_by_insurer"]),
                                         "docs": sum(len(v) for v in r["docs_by_insurer"].values())}

    if not wanted or "insmarket" in wanted:
        if KR_DISCLOSURE:
            r = run_source("insmarket", lambda: harvest_insmarket_catalog(s))
            if r:
                result["sources"]["insmarket"] = {"items": len(r.get("items") or []),
                                                  **(r.get("stats") or {})}
                if r.get("items") and not args.dry_run:
                    (DATA / "insu" / "insmarket_products.json").write_text(
                        json.dumps({"collected_at": kst(), "source": r["source"],
                                    "source_url": r["source_url"], "items": r["items"]},
                                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        else:
            r = run_source("insmarket", lambda: harvest_insmarket(s, max_pages))  # 이전 방식(문서 링크 크롤) — 실패 시 0건
            if r:
                result["blocked"] += r["blocked"]
                result["sources"]["insmarket"] = {"pages": len(r["visited"]), "docs": len(r["docs"])}
                # 예전 방식에서 찾은 문서는 보험사 귀속이 없어 문서함에 넣지 않고 별도 기록만 한다
                if r["docs"] and not args.dry_run:
                    (DATA / "insu" / "insmarket_docs.json").write_text(
                        json.dumps({"collected_at": kst(), "documents": r["docs"]}, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")

    if not wanted or "compare" in wanted:
        # 금감원 상품 비교공시 두 원천(보험다모아 표준조건 보험료 · 생손보험협회 공시이율/해지환급금/사업비)
        try:
            from collect_compare_public import fetch_assoc as cp_fetch_assoc
            from collect_compare_public import fetch_insmarket as cp_fetch_insmarket
            from collect_compare_public import session as cp_session
            cp_raw = DATA / "insu" / "kr_raw" / "compare_public"
            cs = cp_session()
            cp_im = cp_fetch_insmarket(cs, cp_raw, 6)
            cp_assoc = cp_fetch_assoc(cs, cp_raw)
            cp_payload = {"collected_at": kst(), "crawler": "collect_kr_local.py:compare",
                          "insmarket": cp_im, "assoc": cp_assoc}
            if not args.dry_run:
                cp_dir = DATA / "insu" / "compare_public"
                cp_dir.mkdir(parents=True, exist_ok=True)
                (cp_dir / "compare_public.json").write_text(
                    json.dumps(cp_payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            result["sources"]["compare"] = {
                "insmarket": {c["key"]: c.get("count", 0) for c in cp_im["categories"]},
                "assoc": {k: v.get("count", 0) for k, v in cp_assoc["sources"].items()}}
        except Exception as e:  # noqa: BLE001
            result["sources"]["compare"] = {"error": f"{type(e).__name__}: {e}"}
            log(f"[비교공시] 실패: {type(e).__name__}: {e}")

    if not wanted or "insurers" in wanted:
        r = run_source("insurers", lambda: harvest_insurers(s, targets, max_pages))
        if r:
            for iid, v in r["docs_by_insurer"].items():
                docs_by_insurer.setdefault(iid, {"insurer": v["insurer"], "docs": []})["docs"].extend(v["docs"])
            result["sources"]["insurers"] = {"insurers": len(r["docs_by_insurer"]),
                                             "failed": len(r["failed"]),
                                             "docs": sum(len(v["docs"]) for v in r["docs_by_insurer"].values())}

    if (not wanted or "playwright" in wanted) and any(t["id"] in PLAYWRIGHT_HINT for t in targets):
        pw_targets = [t for t in targets if t["id"] in PLAYWRIGHT_HINT]
        r = run_source("playwright", lambda: harvest_playwright(pw_targets, max_pages))
        if r:
            for iid, v in r["docs_by_insurer"].items():
                docs_by_insurer.setdefault(iid, {"insurer": v["insurer"], "docs": []})["docs"].extend(v["docs"])
            result["sources"]["playwright"] = {"insurers": len(r["docs_by_insurer"]),
                                                "failed": len(r["failed"])}

    # ---- 병합
    merged = {}
    paths = [PRODUCTS_DIR / f"{iid}.json" for iid in docs_by_insurer]
    backup = _backup(paths + [PRODUCTS_INDEX, ASSOC] if not args.dry_run else [])
    for iid, v in docs_by_insurer.items():
        merged[iid] = merge_docs_into_product_file(
            PRODUCTS_DIR / f"{iid}.json", iid, v["insurer"], v["docs"], "KR-local: 공시실/협회", args.dry_run)
        log(f"  병합 {iid} {v['insurer']}: +{merged[iid]['added']}건 (총 {merged[iid].get('total_documents')})")
    for iid, v in products_by_insurer.items():
        res = merge_products_into_product_file(PRODUCTS_DIR / f"{iid}.json", iid, v["insurer"],
                                               v["products"], v["source"], args.dry_run)
        merged[iid] = res
        log(f"  상품 병합 {iid} {v['insurer']}: +{res.get('added')} 신규 · {res.get('updated')} 갱신 "
            f"· 문서 {res.get('total_documents')}")
    if merged and not args.dry_run:
        refresh_products_index(args.dry_run)
    assoc_merge = merge_associations(assoc_items, assoc_sources, args.dry_run)

    result["merged"] = {"insurers": merged, "associations": assoc_merge, "backup": backup}
    out = DATA / "insu" / "kr_local_last_run.json"
    if not args.dry_run:
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(json.dumps(result["sources"], ensure_ascii=False))
    log(json.dumps({"associations": assoc_merge, "insurers": len(merged),
                    "backup": backup, "result_file": str(out)}, ensure_ascii=False))

    if args.pipeline and not args.dry_run:
        return run_pipeline(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())

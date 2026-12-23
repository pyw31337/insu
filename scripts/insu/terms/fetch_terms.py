#!/usr/bin/env python3
"""카탈로그의 약관 PDF 를 우선순위대로 조금씩 받아 텍스트·조항 목차·전문검색 색인을 만든다.

- 우선순위: RULE #77 핵심 분야(실손·3대진단·배상책임·자동차/운전자·치매/간병) → 판매 중 → 최근 판매 개시
- 하루 할당(기본 60건, INSU_TERMS_DAILY_LIMIT)만 받아 공시실에 부담을 주지 않는다(RULE #76).
- 원본 PDF: 외장하드 LETS_DATA_VAULT(RULE #78) 또는 로컬 대체 경로, 파일명은 SHA-256(RULE #74, 중복 차단).
- 텍스트·SQLite FTS 는 커밋하지 않는다(data/insu/terms_work). 커밋하는 것은
  data/terms/<insurer>.json 의 fetched 상태와 data/terms/toc/<insurer>.json 의 조항 목차뿐이다.

사용
    python3 scripts/insu/terms/fetch_terms.py --insurer insurer-001 --limit 40
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapters import download_spec, resolve_doc  # noqa: E402
from common import CATALOG_DIR, PRIORITY_TOPICS, WORK_DIR, PoliteClient, now_iso, raw_root  # noqa: E402

TEXT_DIR = WORK_DIR / "text"
FTS_DB = WORK_DIR / "terms_fts.sqlite"
TOC_DIR = CATALOG_DIR / "toc"
ARTICLE_RE = re.compile(r"^\s*(제\s?\d{1,3}\s?조(?:의\s?\d+)?)\s*[\(（]\s*([^)）\n]{1,40})\s*[\)）]", re.M)
SECTION_RE = re.compile(r"^\s*([^\n]{2,40}(?:보통약관|특별약관|특약))\s*$", re.M)


def priority(v: dict) -> tuple:
    topics = v.get("topics") or []
    core = min((PRIORITY_TOPICS.index(t) for t in topics if t in PRIORITY_TOPICS), default=99)
    return (core, 0 if v.get("on_sale") else 1, -(int((v.get("sale_start") or "0000-00-00").replace("-", "")) or 0))


def spread_by_year(queue: list, limit: int) -> list:
    """같은 분야 안에서는 판매 개시 연도를 돌아가며 고른다 — 가입 시기별 약관 차이를 먼저 확보하기 위해."""
    from collections import defaultdict, deque
    queue.sort(key=lambda x: x[0])
    by_core: dict = defaultdict(lambda: defaultdict(deque))
    for item in queue:
        core = item[0][0]
        year = (item[2].get("sale_start") or "0000")[:4]
        by_core[core][year].append(item)
    out = []
    for core in sorted(by_core):
        years = by_core[core]
        order = sorted(years, reverse=True)
        while len(out) < limit and any(years[y] for y in order):
            for y in order:
                if years[y] and len(out) < limit:
                    out.append(years[y].popleft())
        if len(out) >= limit:
            break
    return out


def pdf_to_pages(path: Path) -> list[str]:
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
                             capture_output=True, timeout=300)
        return out.stdout.decode("utf-8", "ignore").split("\f")
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return []
    return [(p.extract_text() or "") for p in PdfReader(str(path)).pages]


def build_toc(pages: list[str]) -> list[list]:
    """[[page, '제N조', '제목'], ...] — 보통약관·특별약관 경계도 남긴다."""
    toc, seen = [], set()
    for i, page in enumerate(pages, 1):
        for m in SECTION_RE.finditer(page):
            title = re.sub(r"\s+", " ", m.group(1)).strip()
            if ("S", title) not in seen and len(title) <= 40:
                seen.add(("S", title))
                toc.append([i, "§", title])
        arts = []
        for m in ARTICLE_RE.finditer(page):
            no = re.sub(r"\s+", "", m.group(1))
            title = re.sub(r"\s+", " ", m.group(2)).strip()
            arts.append([i, no, title])
        # 2단 편집 페이지는 텍스트 순서가 섞이므로 같은 쪽 안에서는 조 번호 순으로 정렬
        arts.sort(key=lambda a: tuple(int(n) for n in re.findall(r"\d+", a[1])))
        toc.extend(arts)
    return toc


def open_fts() -> sqlite3.Connection:
    FTS_DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(FTS_DB)
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5("
                "sha256 UNINDEXED, insurer_id UNINDEXED, version_id UNINDEXED, product, sale_start UNINDEXED, "
                "sale_end UNINDEXED, page UNINDEXED, body, tokenize='unicode61')")
    return con


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--insurer", action="append", help="insurer-001 등(여러 번 가능). 없으면 카탈로그 전체")
    ap.add_argument("--limit", type=int, default=int(os.environ.get("INSU_TERMS_DAILY_LIMIT", "60")))
    ap.add_argument("--kind", default="terms", choices=["terms", "method", "summary"])
    ap.add_argument("--core-only", action="store_true",
                    help="우선 분야(실손·3대진단·배상책임·자동차운전자·치매간병) 버전만 받는다")
    ap.add_argument("--only-id", action="append", metavar="VERSION_ID",
                    help="이 버전 id만 큐에 넣는다(여러 번 가능). 없으면 기존 큐 전체")
    args = ap.parse_args()
    only_ids = set(args.only_id or [])

    files = [CATALOG_DIR / f"{i}.json" for i in args.insurer] if args.insurer else \
        sorted(p for p in CATALOG_DIR.glob("insurer-*.json"))
    cats = {p: json.loads(p.read_text(encoding="utf-8")) for p in files if p.exists()}
    queue = []
    for p, cat in cats.items():
        for v in cat["versions"]:
            doc = (v.get("docs") or {}).get(args.kind)
            if doc and not (v.get("fetched") or {}).get(args.kind) and \
                    (not only_ids or v.get("id") in only_ids):
                pr = priority(v)
                if args.core_only and pr[0] == 99:
                    continue
                queue.append((pr, p, v))
    limit = max(args.limit, len(only_ids)) if only_ids else args.limit
    queue = spread_by_year(queue, limit)
    print(f"대기 {len(queue)}건(할당 {limit}) · 원본 저장: {raw_root()}")

    client, con = PoliteClient(), open_fts()
    raw = raw_root()
    raw.mkdir(parents=True, exist_ok=True)
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    TOC_DIR.mkdir(parents=True, exist_ok=True)
    tocs: dict[str, dict] = {}
    done = failed = 0
    for _, path, v in queue:
        cat = cats[path]
        doc = v["docs"][args.kind]
        if isinstance(doc, str):
            doc = {"url": (cat.get("base") or "") + doc}
        try:
            url, body, headers = download_spec(resolve_doc(client, doc))
            _, hdr, blob = client.request(url, data=body, headers=headers, timeout=120)
            if not blob.startswith(b"%PDF"):
                raise ValueError(f"PDF 아님({hdr.get('Content-Type')}, {len(blob)}B)")
        except Exception as e:  # noqa: BLE001 — 실패는 버전에 기록하고 다음 날 다시 시도
            failed += 1
            v.setdefault("fetch_errors", {})[args.kind] = f"{now_iso()} {type(e).__name__}: {str(e)[:120]}"
            print(f"  ✗ {v['product_name'][:40]} {v.get('sale_start')} — {e}")
            continue
        sha = hashlib.sha256(blob).hexdigest()
        dest = raw / f"{sha}.pdf"
        if not dest.exists():
            dest.write_bytes(blob)
        pages = pdf_to_pages(dest)
        text = "\f".join(pages)
        (TEXT_DIR / f"{sha}.txt").write_text(text, encoding="utf-8")
        toc = build_toc(pages)
        iid = cat["insurer_id"]
        tocs.setdefault(iid, {})[sha] = toc
        con.execute("DELETE FROM pages WHERE sha256=?", (sha,))
        con.executemany("INSERT INTO pages VALUES (?,?,?,?,?,?,?,?)", [
            (sha, iid, v["id"], v["product_name"], v.get("sale_start"), v.get("sale_end"), i, pg)
            for i, pg in enumerate(pages, 1) if pg.strip()])
        v.setdefault("fetched", {})[args.kind] = {
            "sha256": sha, "bytes": len(blob), "pages": len(pages), "text_chars": len(text),
            "articles": sum(1 for t in toc if t[1] != "§"), "at": now_iso()}
        v.get("fetch_errors", {}).pop(args.kind, None)
        done += 1
        print(f"  ✓ {v['product_name'][:40]} {v.get('sale_start')} · {len(pages)}쪽 · 조항 {v['fetched'][args.kind]['articles']}")
    con.commit()
    con.close()

    for path, cat in cats.items():
        path.write_text(json.dumps(cat, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for iid, new in tocs.items():
        tp = TOC_DIR / f"{iid}.json"
        cur = json.loads(tp.read_text(encoding="utf-8")) if tp.exists() else {}
        cur.update(new)
        tp.write_text(json.dumps(cur, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    from collect_catalog import refresh_summary
    t = refresh_summary()["totals"]
    print(f"완료 {done} · 실패 {failed} · http {client.stats} · 누적 원문 {t['fetched_terms']}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

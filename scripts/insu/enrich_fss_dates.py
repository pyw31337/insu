#!/usr/bin/env python3
"""금융감독원 보도자료·분쟁조정 안내에 **게시일·담당부서**를 붙인다(2026-12).

`collect_korean_insu_live.py` 는 목록의 제목·링크만 저장해 날짜가 비어 있었다.
같은 목록 페이지(B0000188)의 표에는 등록일과 담당부서가 있으므로, 수집된 nttId 를
목록에서 다시 찾아 채운다. 새 글을 만들지 않고 **있는 글의 메타데이터만** 보강한다.

사용
    python3 scripts/insu/enrich_fss_dates.py
"""
from __future__ import annotations

import html as htmlmod
import json
import re
import ssl
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INTEL = DATA / "insu_live_intel.json"
KEYWORDS = ["보험", "실손", "분쟁조정"]
DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
TAG_RE = re.compile(r"<[^>]+>")


def ctx():
    c = ssl.create_default_context()
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE
    return c


def fetch(url: str) -> str:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (LetsInsu/3.6)"})
    with urlopen(req, timeout=25, context=ctx()) as r:
        return r.read().decode("utf-8", errors="ignore")


def parse_page(page: str) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    for tr in re.findall(r"<tr[\s\S]*?</tr>", page, re.I):
        m = re.search(r'view\.do\?nttId=(\d+)[^"\']*["\'][^>]*>([\s\S]*?)</a>', tr)
        if not m:
            continue
        ntt, title_raw = m.group(1), m.group(2)
        title = htmlmod.unescape(TAG_RE.sub(" ", title_raw))
        title = re.sub(r"\s+", " ", title).strip()
        dm = DATE_RE.search(TAG_RE.sub(" ", tr))
        cells = [re.sub(r"\s+", " ", htmlmod.unescape(TAG_RE.sub(" ", c))).strip() for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr, re.I)]
        dept = next((c for c in cells if re.search(r"(국|부|팀|실|원)$", c) and len(c) <= 20 and not DATE_RE.search(c)), None)
        rows[ntt] = {"published_at": dm.group(1) if dm else None, "department": dept, "title": title}
    return rows


def main() -> int:
    intel = json.loads(INTEL.read_text(encoding="utf-8"))
    notices = intel.get("fss_notices") or []
    found: dict[str, dict] = {}
    for kw in KEYWORDS:
        for page_no in range(1, 16):
            qs = urlencode({"menuNo": "200218", "searchCnd": "1", "searchWrd": kw, "pageIndex": page_no})
            try:
                page = fetch(f"https://www.fss.or.kr/fss/bbs/B0000188/list.do?{qs}")
            except Exception as e:  # noqa: BLE001
                print(f"[warn] {kw} p{page_no}: {e}")
                break
            rows = parse_page(page)
            if not rows:
                break
            found.update(rows)
            total_pages = re.search(r"페이지\s*<em>\d+</em>\s*/\s*(\d+)", page)
            if total_pages and page_no >= int(total_pages.group(1)):
                break
            if page_no >= 12:
                break
    print(f"목록에서 찾은 글 {len(found)}건")

    updated = 0
    for n in notices:
        hit = found.get(str(n.get("source_id")))
        if hit:
            if hit.get("published_at"):
                n["published_at"] = hit["published_at"]
            if hit.get("department"):
                n["department"] = hit["department"]
            updated += 1

    # 중복(같은 제목) 정리 — 날짜가 있는 것을 우선
    seen: dict[str, dict] = {}
    for n in notices:
        key = re.sub(r"\s+", "", n.get("title") or "")
        if key in seen:
            keep, drop = (n, seen[key]) if n.get("published_at") else (seen[key], n)
            seen[key] = keep
            keep.setdefault("duplicates", 0)
            keep["duplicates"] += 1
        else:
            seen[key] = n
    deduped = list(seen.values())
    deduped.sort(key=lambda n: (n.get("published_at") or "0000-00-00"), reverse=True)

    intel["counts"]["fss_collected_total"] = len(notices)
    intel["counts"]["fss_duplicates_removed"] = len(notices) - len(deduped)
    intel["fss_notices"] = deduped
    intel.setdefault("counts", {})["fss_live_notices"] = len(deduped)
    intel["fss_enriched_at"] = datetime.now(timezone.utc).isoformat()
    intel["counts"]["fss_with_date"] = sum(1 for n in deduped if n.get("published_at"))
    INTEL.write_text(json.dumps(intel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"날짜 보강 {updated}건 · 중복 정리 {len(notices) - len(deduped)}건 · 최종 {len(deduped)}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

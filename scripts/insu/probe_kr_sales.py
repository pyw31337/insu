#!/usr/bin/env python3
"""한국 IP 전용 원천의 '판매실적/순위' 화면 탐색기 (맥에서 실행).

손해보험협회(knia·kpub)와 보험다모아(e-insmarket)는 해외 IP에서 연결이 끊긴다.
이 스크립트는 한국 회선(집 아이맥·회사 맥미니)에서 후보 URL을 열어
상태코드·제목·메뉴 링크(실적/판매/통계/순위/인기 관련)와 표 구조 요약을 JSON으로 남긴다.
수집·가공이 아니라 '어디에 어떤 판매실적 지표가 공개되어 있는지'를 실측하는 탐색이다.

사용:
    python3 scripts/insu/probe_kr_sales.py --out data/insu/kr_sales_probe.json
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin

import requests

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

HOME = [
    "https://kpub.knia.or.kr/",
    "https://www.knia.or.kr/",
    "https://www.e-insmarket.or.kr/",
    "https://consumer.knia.or.kr/",
]
KEY = ("실적", "판매", "통계", "순위", "인기", "가입", "상품", "공시", "비교", "다모아", "계약")


def title_of(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:120] if m else ""


def links_of(html: str, base: str) -> list[dict]:
    out, seen = [], set()
    for m in re.finditer(r"<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", html, re.S | re.I):
        href, label = m.group(1), re.sub(r"<[^>]+>", " ", m.group(2))
        label = re.sub(r"\s+", " ", label).strip()[:60]
        if not label or href.startswith(("javascript", "#", "mailto")):
            continue
        if not any(k in label for k in KEY):
            continue
        full = urljoin(base, href)
        if (label, full) in seen:
            continue
        seen.add((label, full))
        out.append({"label": label, "href": full})
    # javascript:void(0) 메뉴는 onclick 안의 URL을 본다
    for m in re.finditer(r"<a\b[^>]*onclick=[\"']([^\"']*(?:location|href|open)[^\"']*)[\"'][^>]*>(.*?)</a>", html, re.S | re.I):
        label = re.sub(r"<[^>]+>", " ", m.group(2))
        label = re.sub(r"\s+", " ", label).strip()[:60]
        if not label or not any(k in label for k in KEY):
            continue
        u = re.search(r"['\"]([^'\"]*(?:\.do|/)[^'\"]*)['\"]", m.group(1))
        if not u:
            continue
        full = urljoin(base, u.group(1))
        if (label, full) in seen:
            continue
        seen.add((label, full))
        out.append({"label": label, "href": full})
    return out


def tables_of(html: str) -> list[dict]:
    """표의 caption과 헤더 텍스트만 요약한다(값은 옮기지 않는다)."""
    out = []
    for tb in re.findall(r"<table\b.*?</table>", html, re.S | re.I)[:6]:
        cap = re.search(r"<caption[^>]*>(.*?)</caption>", tb, re.S | re.I)
        head = re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S | re.I)[:14]
        out.append({
            "caption": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cap.group(1))).strip()[:80] if cap else "",
            "head": [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()[:24] for h in head],
            "rows": tb.count("<tr"),
        })
    return out


def fetch(s: requests.Session, url: str, note: str = "") -> dict:
    rec = {"url": url, "note": note, "status": None, "title": "", "links": [], "tables": [],
           "error": None, "bytes": 0}
    try:
        r = s.get(url, timeout=25, allow_redirects=True)
        rec["status"] = r.status_code
        r.encoding = r.apparent_encoding or r.encoding
        rec["bytes"] = len(r.content)
        rec["title"] = title_of(r.text)
        rec["links"] = links_of(r.text, r.url)
        rec["tables"] = tables_of(r.text)
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"{type(e).__name__}: {str(e)[:120]}"
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/insu/kr_sales_probe.json")
    ap.add_argument("--max-links", type=int, default=45)
    args = ap.parse_args()

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    pages, queue, seen = [], list(HOME), set()
    depth0 = len(queue)

    while queue and len(pages) < 16:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        rec = fetch(s, url)
        rec["links"] = rec["links"][: args.max_links]
        pages.append(rec)
        # 홈에서 찾은 실적·판매 관련 링크 중 같은 호스트만 2단계까지 따라간다
        if len(seen) <= depth0:
            host = re.sub(r"^https?://([^/]+).*", r"\1", url)
            for l in rec["links"]:
                if host in l["href"] and any(k in l["label"] for k in ("실적", "판매", "통계", "순위", "인기")):
                    if l["href"] not in seen and len(queue) < 12:
                        queue.append(l["href"])

    data = {
        "schema": "letsinsu.kr_sales_probe.v1",
        "probed_at": datetime.now(KST).isoformat(timespec="seconds"),
        "pages": pages,
        "summary": {
            "ok": sum(1 for p in pages if p["status"] == 200),
            "blocked": [p["url"] for p in pages if p["status"] is None],
        },
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(json.dumps({"out": args.out, "pages": len(pages), "ok": data["summary"]["ok"],
                      "blocked": data["summary"]["blocked"]}, ensure_ascii=False))
    for p in pages:
        print(f'{p["status"]} {p["url"]} links={len(p["links"])} tables={len(p["tables"])} {p["error"] or ""}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

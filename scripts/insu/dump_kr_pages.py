#!/usr/bin/env python3
"""한국 IP 전용 페이지 원본 덤프(맥 전용).

손해보험협회 통계 화면은 해외 IP에서 연결이 끊겨 클라우드에서 구조를 볼 수 없다.
이 스크립트는 한국 회선에서 후보 화면을 그대로 받아 저장소에 남겨,
클라우드에서 표 구조·데이터 API를 확정할 수 있게 한다(수집·가공 아님, 원본 보관).

사용:
    python3 scripts/insu/dump_kr_pages.py --outdir data/insu/kr_raw
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

PAGES = [
    ("knia_monthly02", "https://www.knia.or.kr/data/gistat/statistics-monthly02?rptdocGrpCd=02"),
    ("knia_monthly02_202609", "https://www.knia.or.kr/data/gistat/statistics-monthly02?rptdocGrpCd=02&stdYYYY=2026&stdMM=09"),
    ("knia_monthly01", "https://www.knia.or.kr/data/gistat/statistics-monthly01?rptdocGrpCd=01"),
    ("knia_monthly01_202609", "https://www.knia.or.kr/data/gistat/statistics-monthly01?rptdocGrpCd=01&stdYYYY=2026&stdMM=09"),
    ("knia_monthly02_202512", "https://www.knia.or.kr/data/gistat/statistics-monthly02?rptdocGrpCd=02&stdYYYY=2025&stdMM=12"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="data/insu/kr_raw")
    args = ap.parse_args()
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    manifest = {"schema": "letsinsu.kr_raw.v1",
                "dumped_at": datetime.now(KST).isoformat(timespec="seconds"), "pages": []}
    for slug, url in PAGES:
        rec = {"slug": slug, "url": url, "status": None, "bytes": 0, "error": None}
        try:
            r = s.get(url, timeout=40)
            r.encoding = r.apparent_encoding or r.encoding
            rec["status"] = r.status_code
            rec["bytes"] = len(r.content)
            (out / f"{slug}.html").write_text(r.text, encoding="utf-8")
            title = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
            rec["title"] = re.sub(r"\s+", " ", title.group(1)).strip()[:80] if title else ""
            rec["tables"] = r.text.count("<table")
            rec["table_captions"] = [re.sub(r"\s+", " ",
                                            re.sub(r"<[^>]+>", " ", c)).strip()[:60]
                                     for c in re.findall(r"<caption[^>]*>(.*?)</caption>", r.text, re.S | re.I)][:40]
            rec["endpoints"] = sorted(set(re.findall(r'["\'](/data/[A-Za-z0-9_\-/\.]+)["\']', r.text)))[:30]
        except Exception as e:  # noqa: BLE001
            rec["error"] = f"{type(e).__name__}: {str(e)[:120]}"
        manifest["pages"].append(rec)
        print(f'{rec["status"]} {slug} {rec["bytes"]}B tables={rec.get("tables")} {rec["error"] or ""}', flush=True)

    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pages": len(manifest["pages"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

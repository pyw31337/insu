#!/usr/bin/env python3
"""한국 IP 전용 — 흥국화재 첨부 URL이 GET(링크)으로도 열리는지 확인."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HK = "https://www.heungkukfire.co.kr"


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    s.get(HK + "/FRW/announce/insGoodsGongsiSale.do", timeout=45)
    r = s.post(HK + "/FRW/announce/insGoodsGongsiSale.do",
               data={"page": "1", "mode": "go", "type": "3", "searchvalue": ""},
               headers={"Referer": HK + "/FRW/announce/insGoodsGongsiSale.do"}, timeout=45)
    found = re.findall(r"fn_filedownX\('([^']*)',\s*'([^']*)',\s*'([^']*)'", r.text)[:3]
    out = []
    for path, fname, save in found:
        q = urlencode({"URL": "/common/download.do", "FILE_NAME": path + save,
                       "TYPE": "filedownX", "FILE_EXT_NAME": fname})
        url = HK + "/common/download.do?" + q
        try:
            rr = s.get(url, timeout=60, headers={"Referer": HK + "/FRW/announce/insGoodsGongsiSale.do"},
                       stream=True)
            chunk = next(rr.iter_content(2048), b"")
            rec = {"save": save, "status": rr.status_code,
                   "ctype": (rr.headers.get("content-type") or "")[:40],
                   "pdf": chunk[:5] == b"%PDF-"[:5], "bytes": rr.headers.get("content-length")}
            rr.close()
        except Exception as e:  # noqa: BLE001
            rec = {"save": save, "error": str(e)[:100]}
        out.append(rec)
        print("  HK GET", rec)
    # 세션 없이(새 클라이언트)도 열리는지
    fresh = requests.Session()
    fresh.headers.update({"User-Agent": UA})
    if found:
        path, fname, save = found[0]
        q = urlencode({"URL": "/common/download.do", "FILE_NAME": path + save,
                       "TYPE": "filedownX", "FILE_EXT_NAME": fname})
        try:
            rr = fresh.get(HK + "/common/download.do?" + q, timeout=60)
            out.append({"fresh": True, "status": rr.status_code,
                        "ctype": (rr.headers.get("content-type") or "")[:40],
                        "pdf": rr.content[:5] == b"%PDF-"})
            print("  HK GET(no session)", out[-1])
        except Exception as e:  # noqa: BLE001
            print("  HK GET(no session) error", str(e)[:80])
    Path("data/insu/kr_raw/lab7").mkdir(parents=True, exist_ok=True)
    Path("data/insu/kr_raw/lab7/hk_get.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = any(x.get("pdf") for x in out)
    print("hk_get_pdf=", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

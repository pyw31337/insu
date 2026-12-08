#!/usr/bin/env python3
"""한국 IP 전용 — 문서 URL 실체 확인(현대해상·흥국화재·MG손보).

수집기가 저장할 PDF URL이 실제로 열리는지(세션·리퍼러 없이) 1회씩 확인한다.
저장: data/insu/kr_raw/lab3/docs.json
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

import requests

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
OUT = Path("data/insu/kr_raw/lab3")


def s_new() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    return s


def probe(s: requests.Session, name: str, url: str, referer: str | None = None) -> dict:
    d = {"name": name, "url": url[:200], "at": datetime.now(KST).isoformat(timespec="seconds")}
    try:
        r = s.get(url, timeout=60, headers={"Referer": referer} if referer else {},
                  stream=True, allow_redirects=True)
        chunk = next(r.iter_content(2048), b"")
        d.update({"status": r.status_code, "ctype": (r.headers.get("content-type") or "")[:50],
                  "final_url": r.url[:200], "pdf": chunk[:5] == b"%PDF-",
                  "first": chunk[:16].decode("latin-1", "replace")})
        r.close()
    except Exception as e:  # noqa: BLE001
        d["error"] = str(e)[:160]
    print(f"  {name}: {d.get('status')} {d.get('ctype','')} pdf={d.get('pdf')} "
          f"{d.get('error','')[:80]} {d.get('final_url','')[:100]}")
    return d


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    s = s_new()
    out = []
    # 1) 현대해상 — 확인된 파일 경로가 그대로 열리는가
    out.append(probe(s, "hyundai_pdf",
                     "https://www.hi.co.kr/data/202601/45da406dcc4fd5f3a1c49446cbe6d0ec.pdf",
                     "https://www.hi.co.kr/serviceAction.do?menuId=100932"))
    # 2) 흥국화재 — 정적 경로 / 세션 후 download.do
    out.append(probe(s, "heungkuk_static",
                     "https://www.heungkukfire.co.kr/Upload/gongsi/goods/1796552054837899.pdf",
                     "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"))
    s.get("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do", timeout=45)
    r = s.post("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do",
               data={"page": "1", "mode": "go", "type": "1", "searchvalue": ""},
               headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
               timeout=45)
    # 목록 응답에서 첫 파일 3건을 그대로 다시 내려받아 본다
    found = re.findall(r"fn_filedownX\('([^']*)',\s*'([^']*)',\s*'([^']*)'", r.text)[:3]
    for i, (path, fname, save) in enumerate(found):
        rr = s.post("https://www.heungkukfire.co.kr/common/download.do",
                    data={"filePath": path, "fileRealName": fname, "fileSaveName": save,
                          "mode": "View", "desYn": "Y"},
                    headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                    timeout=60, stream=True)
        chunk = next(rr.iter_content(2048), b"")
        d = {"name": f"heungkuk_dl{i}", "status": rr.status_code,
             "ctype": (rr.headers.get("content-type") or "")[:50],
             "pdf": chunk[:5] == b"%PDF-",
             "disposition": (rr.headers.get("content-disposition") or "")[:120],
             "first": chunk[:40].decode("latin-1", "replace")}
        rr.close()
        out.append(d)
        print(f"  heungkuk_dl{i}: {d['status']} {d['ctype']} pdf={d['pdf']} cd={d['disposition'][:60]}")
    # 3) MG손보 — /ihp_nas 경로가 어느 호스트에서 열리는가
    mg_rel = ("/ihp_nas/atch/upload/ins_prdt_apdfl_info/"
              "(무)원더풀2030종합보험(25.04)_상품요약서20250411110112300.pdf")
    for host in ("https://www.mggeneralins.com", "https://www.yebyeol.co.kr"):
        out.append(probe(s, "mg_" + host.split("//")[1].split(".")[1],
                         host + quote(mg_rel, safe="/"),
                         "https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006"))
    (OUT / "docs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("docs probe done →", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

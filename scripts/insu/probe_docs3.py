#!/usr/bin/env python3
"""한국 IP 전용 — 문서 URL 최종 확인(현대해상 FileActionServlet· 흥국 여러 건·MG 경로)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
OUT = Path("data/insu/kr_raw/lab5")


def head_of(s: requests.Session, url: str, referer: str | None = None) -> dict:
    d = {"url": url[:220]}
    try:
        r = s.get(url, timeout=60, stream=True, headers={"Referer": referer} if referer else {})
        chunk = next(r.iter_content(2048), b"")
        d.update({"status": r.status_code, "ctype": (r.headers.get("content-type") or "")[:40],
                  "len": r.headers.get("content-length"), "pdf": chunk[:5] == b"%PDF-"})
        r.close()
    except Exception as e:  # noqa: BLE001
        d["error"] = str(e)[:120]
    print("   ", d)
    return d


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    out: dict = {}

    # 1) 현대해상 — FileActionServlet/preview|download/{0|1}{filePath}
    hp = "/data/202601/45da406dcc4fd5f3a1c49446cbe6d0ec.pdf"
    out["hyundai"] = [head_of(s, f"https://www.hi.co.kr/FileActionServlet/{t}/0{hp}",
                              "https://www.hi.co.kr/serviceAction.do?menuId=100932")
                      for t in ("preview", "download")]

    # 2) 흥국화재 — 여러 상품의 파일로 재시도(신상품 파일 미업로드 가능성)
    s.get("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do", timeout=45)
    tried = []
    for itype in ("1", "3"):
        r = s.post("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do",
                   data={"page": "1", "mode": "go", "type": itype, "searchvalue": ""},
                   headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                   timeout=45)
        found = re.findall(r"fn_filedownX\('([^']*)',\s*'([^']*)',\s*'([^']*)'", r.text)
        for path, fname, save in found[:4]:
            rr = s.post("https://www.heungkukfire.co.kr/common/download.do",
                        data={"filePath": path, "fileRealName": fname, "fileSaveName": save,
                              "mode": "View", "desYn": "Y"},
                        headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                        timeout=60, stream=True)
            chunk = next(rr.iter_content(2048), b"")
            rec = {"type": itype, "file": save, "name": fname[:40], "status": rr.status_code,
                   "ctype": (rr.headers.get("content-type") or "")[:40],
                   "pdf": chunk[:5] == b"%PDF-",
                   "disposition": (rr.headers.get("content-disposition") or "")[:100]}
            rr.close()
            tried.append(rec)
            print("   HK", rec)
    out["heungkuk"] = tried

    # 3) MG손보 — 경로 변형
    rel = ("/ihp_nas/atch/upload/ins_prdt_apdfl_info/"
           "(무)원더풀2030종합보험(25.04)_상품요약서20250411110112300.pdf")
    variants = [
        "https://www.mggeneralins.com" + requests.utils.quote(rel, safe="/"),
        "https://www.mggeneralins.com" + requests.utils.quote(rel.replace("/ihp_nas", ""), safe="/"),
        "https://www.yebyeol.co.kr" + requests.utils.quote(rel.replace("/ihp_nas", ""), safe="/"),
        "http://www.yebyeol.co.kr:8080" + requests.utils.quote(rel, safe="/"),
    ]
    out["mg"] = [head_of(s, u, "https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006") for u in variants]

    (OUT / "docs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("docs3 done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

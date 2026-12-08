#!/usr/bin/env python3
"""한국 IP 전용 — 문서 다운로드 경로 추적(현대해상·흥국화재·MG손보).

저장: data/insu/kr_raw/lab4/
 - js/<name>.js  (수집한 스크립트)
 - docs.json     (응답 관찰 결과)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
OUT = Path("data/insu/kr_raw/lab4")


def main() -> int:
    (OUT / "js").mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    out: dict = {}

    # 1) 현대해상 공통 스크립트에서 파일 열람/다운로드 URL 규칙 찾기
    for name, url in (("bizCommon", "https://www.hi.co.kr/js/common/bizCommon.js?v=20261208160614"),
                      ("ui_common", "https://www.hi.co.kr/assets/js/ui_common.js?v=20261208160614"),
                      ("common", "https://www.hi.co.kr/js/common/common.js?v=20261208160614")):
        try:
            r = s.get(url, timeout=40)
            (OUT / "js" / f"{name}.js").write_text(r.text, encoding="utf-8")
            hits = []
            for m in re.finditer(r"function\s+(goPdfFileView|doBizFileDownload|fnCFileDownload)\s*\([^)]*\)\s*\{", r.text):
                hits.append(re.sub(r"\s+", " ", r.text[m.start():m.start() + 600]))
            if not hits:
                for m in re.finditer(r"(goPdfFileView|doBizFileDownload)\s*=", r.text):
                    hits.append(re.sub(r"\s+", " ", r.text[m.start():m.start() + 400]))
            out[f"hyundai_{name}"] = {"status": r.status_code, "bytes": len(r.content), "hits": hits[:3]}
            print(f"  {name}: {r.status_code} {len(r.content)}B hits={len(hits)}")
        except Exception as e:  # noqa: BLE001
            out[f"hyundai_{name}"] = {"error": str(e)[:120]}

    # 2) 흥국화재 — 세션 후 다운로드 응답 본문 확인
    s.get("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do", timeout=45)
    r = s.post("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do",
               data={"page": "1", "mode": "go", "type": "1", "searchvalue": ""},
               headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
               timeout=45)
    found = re.findall(r"fn_filedownX\('([^']*)',\s*'([^']*)',\s*'([^']*)'", r.text)[:2]
    dl = []
    for path, fname, save in found:
        for method in ("POST", "GET"):
            try:
                if method == "POST":
                    rr = s.post("https://www.heungkukfire.co.kr/common/download.do",
                                data={"filePath": path, "fileRealName": fname, "fileSaveName": save,
                                      "mode": "View", "desYn": "Y"},
                                headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                                timeout=60)
                else:
                    rr = s.get("https://www.heungkukfire.co.kr/common/download.do",
                               params={"filePath": path, "fileRealName": fname, "fileSaveName": save,
                                       "mode": "View", "desYn": "Y"},
                               headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                               timeout=60)
                body = rr.content
                dl.append({"method": method, "file": save, "status": rr.status_code,
                           "ctype": (rr.headers.get("content-type") or "")[:50],
                           "disposition": (rr.headers.get("content-disposition") or "")[:120],
                           "bytes": len(body), "pdf": body[:5] == b"%PDF-",
                           "head": body[:300].decode("utf-8", "replace")})
                print(f"  heungkuk {method} {save}: {rr.status_code} "
                      f"{rr.headers.get('content-type')} pdf={body[:5] == b'%PDF-'}")
            except Exception as e:  # noqa: BLE001
                dl.append({"method": method, "file": save, "error": str(e)[:120]})
    out["heungkuk_download"] = dl

    # 3) MG손보 — 파일 경로가 어느 베이스에서 열리는지
    rel = ("/ihp_nas/atch/upload/ins_prdt_apdfl_info/"
           "(무)원더풀2030종합보험(25.04)_상품요약서20250411110112300.pdf")
    mg = []
    for base in ("https://www.mggeneralins.com", "https://mggeneralins.com",
                 "https://www.yebyeol.co.kr", "https://www.mggeneralins.com/mg",
                 "https://www.mggeneralins.com/PB031210DM", "http://www.mggeneralins.com"):
        url = base + requests.utils.quote(rel, safe="/")
        try:
            rr = s.get(url, timeout=30, headers={"Referer": "https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006"})
            mg.append({"base": base, "status": rr.status_code, "ctype": (rr.headers.get("content-type") or "")[:40],
                       "bytes": len(rr.content), "pdf": rr.content[:5] == b"%PDF-"})
            print(f"  mg {base}: {rr.status_code} {len(rr.content)}B")
        except Exception as e:  # noqa: BLE001
            mg.append({"base": base, "error": str(e)[:100]})
    out["mg_files"] = mg

    # MG 페이지에서 파일 경로가 어떻게 쓰이는지
    try:
        page = s.get("https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006", timeout=40)
        ctx = [re.sub(r"\s+", " ", page.text[max(0, m.start() - 200):m.start() + 200])
               for m in re.finditer("ihp_nas", page.text)][:3]
        out["mg_page_ctx"] = ctx
        print("  mg page ihp_nas ctx:", len(ctx))
    except Exception as e:  # noqa: BLE001
        out["mg_page_ctx"] = [str(e)[:100]]

    (OUT / "docs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("docs2 done →", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

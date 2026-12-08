#!/usr/bin/env python3
"""한국 IP 전용 — 자동차보험 종합포털(협회) 보험사별 약관 목록 + 흥국 다운로드 재시도."""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
OUT = Path("data/insu/kr_raw/lab6")


def brief(r: requests.Response) -> dict:
    text = r.content.decode("utf-8", "replace")
    return {"status": r.status_code, "ctype": (r.headers.get("content-type") or "")[:40],
            "bytes": len(r.content), "rows": len(re.findall(r"<tr", text)),
            "pdfs": sorted(set(re.findall(r"[^\"'\s<>]+\.pdf", text)))[:6],
            "head": re.sub(r"\s+", " ", text)[:200]}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    out: dict = {}
    url = "https://carinfo.knia.or.kr/lmxsrv/law/icnyLawList.do"
    s.get(url, timeout=40)
    variants = {
        "post_form": {"collection": "ALL", "requery": "", "page": "1"},
        "post_form2": {"collection": "ALL", "requery": "", "page": "1", "searchText": ""},
        "post_json": {"collection": "ALL", "page": 1},
    }
    for name, data in variants.items():
        try:
            if name == "post_json":
                r = s.post(url, json=data, headers={"Referer": url, "X-Requested-With": "XMLHttpRequest"}, timeout=40)
            else:
                r = s.post(url, data=data, headers={"Referer": url}, timeout=40)
            out[name] = brief(r)
            (OUT / f"carinfo_{name}.html").write_bytes(r.content)
            print(f"  carinfo {name}: {out[name]['status']} rows={out[name]['rows']} pdfs={len(out[name]['pdfs'])}")
        except Exception as e:  # noqa: BLE001
            out[name] = {"error": str(e)[:120]}
    # 보험사별 상세 목록 후보
    for name, u in (("dept", "https://carinfo.knia.or.kr/lmxsrv/law/lawDeptListManager.do?LAWGROUP=1"),
                    ("mgr", "https://carinfo.knia.or.kr/lmxsrv/law/lawListManager.do?LAWGROUP=1")):
        try:
            r = s.get(u, timeout=40)
            out[name] = brief(r)
            (OUT / f"carinfo_{name}.html").write_bytes(r.content)
            print(f"  carinfo {name}: {out[name]['status']} rows={out[name]['rows']} pdfs={len(out[name]['pdfs'])}")
        except Exception as e:  # noqa: BLE001
            out[name] = {"error": str(e)[:120]}

    # 흥국: temp 파라미터·다른 함수(fn_filedownX2) 재시도
    s.get("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do", timeout=45)
    r = s.post("https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do",
               data={"page": "1", "mode": "go", "type": "3", "searchvalue": ""},
               headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
               timeout=45)
    found = re.findall(r"fn_filedownX\('([^']*)',\s*'([^']*)',\s*'([^']*)'", r.text)[:2]
    hk = []
    for path, fname, save in found:
        for label, kwargs in (("temp", {"params": {"temp": "1796714514140"}}),
                              ("alt_param", {"data2": True})):
            try:
                if label == "alt_param":
                    rr = s.post("https://www.heungkukfire.co.kr/common/download.do",
                                data={"URL": "/common/download.do", "FILE_NAME": path + save,
                                      "TYPE": "filedownX", "FILE_EXT_NAME": fname},
                                headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                                timeout=60)
                else:
                    rr = s.post("https://www.heungkukfire.co.kr/common/download.do",
                                params=kwargs["params"],
                                data={"filePath": path, "fileRealName": fname, "fileSaveName": save,
                                      "mode": "View", "desYn": "Y"},
                                headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                                timeout=60)
                info = brief(rr)
                info["pdf"] = rr.content[:5] == b"%PDF-"
                hk.append({"label": label, "file": save, **info})
                print(f"  heungkuk {label} {save}: {info['status']} pdf={info['pdf']}")
            except Exception as e:  # noqa: BLE001
                hk.append({"label": label, "file": save, "error": str(e)[:100]})
    out["heungkuk"] = hk

    (OUT / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("lab6 done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

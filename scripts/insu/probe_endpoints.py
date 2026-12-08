#!/usr/bin/env python3
"""한국 IP 전용 — 2차 엔드포인트 확인(메리츠·한화·MG·NH·하나·협회·자동차포털).

1차(probe_disclosure --checks)에서 확정한 사실만 이어받아, 남은 원천의
데이터 엔드포인트를 1회씩 호출해 확인한다(수집 아님). 저장 위치 기본 data/insu/kr_raw/lab2.

사용:
    python3 scripts/insu/probe_endpoints.py
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
OUT = Path("data/insu/kr_raw/lab2")


def s_new() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    return s


def save(prefix: str, name: str, body: bytes) -> str:
    p = OUT / f"{prefix}_{name}.bin"
    p.write_bytes(body)
    return str(p)


def rec(kind: str, name: str, r=None, extra: dict | None = None) -> dict:
    d = {"kind": kind, "name": name, "at": datetime.now(KST).isoformat(timespec="seconds")}
    if r is not None:
        text = r.content.decode("utf-8", "replace")
        d.update({"status": r.status_code, "ctype": (r.headers.get("content-type") or "")[:50],
                  "bytes": len(r.content), "pdf": r.content[:5] == b"%PDF-",
                  "rows": text.count("<tr"), "tr_total": len(re.findall(r"<tr", text)),
                  "head": re.sub(r"\s+", " ", text)[:180]})
        for key in ("totalRowSize", "totalRecordCount", "totalCount", "totalRows"):
            m = re.search(rf'"{key}"\s*:\s*"?(\d+)', text)
            if m:
                d[key] = int(m.group(1))
        d["file"] = save(kind, name, r.content)
    if extra:
        d.update(extra)
    print(f"  {kind}/{name}: {d.get('status')} {d.get('ctype','')} {d.get('bytes')}B "
          f"rows={d.get('rows')} pdf={d.get('pdf')} {extra or ''}")
    return d


# ---------------------------------------------------------------- 흥국화재 첨부
def check_heungkuk(s: requests.Session) -> list[dict]:
    out = []
    for fname, save_name in (("무배당 흥Good 실손의료보험(계약재매입용(단독형)_26.11)(갱신형) 약관.pdf",
                              "1796552054837899.pdf"),):
        r = s.post("https://www.heungkukfire.co.kr/common/download.do",
                   data={"filePath": "/Upload/gongsi/goods/", "fileRealName": fname,
                         "fileSaveName": save_name, "mode": "View", "desYn": "Y"},
                   headers={"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"},
                   timeout=45)
        out.append(rec("heungkuk_post", "download", r))
    return out


# ---------------------------------------------------------------- MG손해보험(XPLATFORM ajax)
def check_mg(s: requests.Session) -> list[dict]:
    out = []
    page = s.get("https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006", timeout=40)
    m = re.search(r"comToken['\"]?\s*[:=]\s*['\"]([0-9A-Z]{16,})", page.text)
    if not m:
        m = re.search(r"name=['\"]comToken['\"]\s+value=['\"]([0-9A-Z]{16,})", page.text)
    tok = m.group(1) if m else ""
    out.append(rec("mg", "token", None, {"token": tok, "bytes": len(page.content)}))
    for sale_yn in ("0", "1"):
        for mccd in ("15", "10", "11"):
            data = {"comToken": tok, "devonTokenFieldSessionscope": "comToken",
                    "searchPrdtLccd": "L", "searchPrdtMccd": mccd, "searchPrdtSaleYn": sale_yn,
                    "searchText": ""}
            r = s.post("https://www.yebyeol.co.kr/PB031210_001.ajax", data=data,
                       headers={"Referer": "https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006",
                                "X-Requested-With": "XMLHttpRequest",
                                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"},
                       timeout=45)
            out.append(rec("mg", f"sale{sale_yn}_mccd{mccd}", r))
            time.sleep(0.5)
    return out


# ---------------------------------------------------------------- 한화손보
def check_hwgeneral(s: requests.Session) -> list[dict]:
    out = []
    base = "https://www.hwgeneralins.com/notice/ir/product-ing01.do"
    s.get(base, timeout=40)
    variants = [
        ("page2", {"pageNo": "2", "pageIndex": "2", "searchText": "", "saleYn": "Y"}),
        ("search", {"pageNo": "1", "searchText": "실손", "saleYn": "Y"}),
        ("stop", {"pageNo": "1", "searchText": "", "saleYn": "N"}),
    ]
    for name, data in variants:
        r = s.post(base, data=data, headers={"Referer": base}, timeout=45)
        out.append(rec("hwgeneral", name, r))
        time.sleep(0.5)
    # 목록이 별도 경로일 수 있다
    for name, url in (("ing02", "https://www.hwgeneralins.com/notice/ir/product-ing02.do"),
                      ("list", "https://www.hwgeneralins.com/notice/ir/product-ing01-list.do")):
        try:
            r = s.get(url, timeout=30)
            out.append(rec("hwgeneral", name, r))
        except Exception as e:  # noqa: BLE001
            out.append({"kind": "hwgeneral", "name": name, "error": str(e)[:120]})
    return out


# ---------------------------------------------------------------- 메리츠화재(앵귤러)
def check_meritz(s: requests.Session) -> list[dict]:
    out = []
    for name, url in (("run_js", "https://www.meritzfire.com/default/app/run.js"),
                      ("comm_js", "https://www.meritzfire.com/default/app/comm/comm.js"),
                      ("disclosure_js", "https://www.meritzfire.com/default/app/disclosure/disclosure.js")):
        try:
            r = s.get(url, timeout=40)
            d = rec("meritz", name, r)
            txt = r.content.decode("utf-8", "replace")
            d["do_endpoints"] = sorted(set(re.findall(r"['\"]([A-Za-z0-9_/\-]*\.do)['\"]", txt)))[:25]
            d["product_lines"] = [ln.strip()[:160] for ln in txt.splitlines() if "product" in ln.lower()][:12]
            out.append(d)
            print("     endpoints:", d["do_endpoints"][:10])
        except Exception as e:  # noqa: BLE001
            out.append({"kind": "meritz", "name": name, "error": str(e)[:120]})
    return out


# ---------------------------------------------------------------- 손해보험협회 공시실
def check_kpub(s: requests.Session) -> list[dict]:
    out = []
    cands = [
        ("POST", "https://kpub.knia.or.kr/productDisc/longTermGuarantee/longTermGuaranteeList.do",
         {"pageIndex": "1", "search_columnArea": "simple", "search_prodGroup": ""}),
        ("POST", "https://kpub.knia.or.kr/productDisc/longTermGuarantee/selectProductDiscList.do",
         {"pageIndex": "1"}),
        ("GET", "https://kpub.knia.or.kr/productDisc/longTermGuarantee/longTermGuaranteeList.do", None),
        ("POST", "https://kpub.knia.or.kr/productDisc/nonlife/nonlifeList.do", {"pageIndex": "1"}),
        ("POST", "https://kpub.knia.or.kr/summary/disclosureData/disclosureDataList.do", {"pageIndex": "1"}),
    ]
    for name, (meth, url, data) in enumerate(cands):
        try:
            if meth == "POST":
                r = s.post(url, data=data, headers={"Referer": "https://kpub.knia.or.kr/",
                                                    "X-Requested-With": "XMLHttpRequest"}, timeout=40)
            else:
                r = s.get(url, headers={"Referer": "https://kpub.knia.or.kr/"}, timeout=40)
            out.append(rec("kpub", f"c{name}", r))
        except Exception as e:  # noqa: BLE001
            out.append({"kind": "kpub", "name": f"c{name}", "error": str(e)[:100]})
        time.sleep(0.5)
    return out


# ---------------------------------------------------------------- 자동차보험 종합포털
def check_carinfo(s: requests.Session) -> list[dict]:
    out = []
    url = "https://carinfo.knia.or.kr/lmxsrv/law/icnyLawList.do"
    for name, data in (("post1", {"pageIndex": "1", "searchCode": "001", "searchText": ""}),
                       ("post2", {"pageIndex": "1"})):
        r = s.post(url, data=data, headers={"Referer": url}, timeout=40)
        out.append(rec("carinfo", name, r))
        time.sleep(0.4)
    return out


# ---------------------------------------------------------------- 하나손해보험(TLS)
def check_hana() -> list[dict]:
    out = []
    for cmd in (["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code} %{content_type} %{size_download}",
                 "--max-time", "25", "-A", UA, "https://www.hanainsure.co.kr/w/disclosure/product/saleProduct"],
                ["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code} %{content_type} %{size_download}",
                 "--max-time", "25", "-A", UA, "--http1.1", "-k",
                 "https://www.hanainsure.co.kr/w/disclosure/product/saleProduct"],
                ["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code} %{content_type} %{size_download}",
                 "--max-time", "25", "-A", UA, "https://m.hanainsure.co.kr/w/disclosure/product/saleProduct"]):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
            out.append({"kind": "hana", "name": "curl", "cmd": " ".join(cmd[-1:]),
                        "out": (p.stdout or "").strip()[:80], "err": (p.stderr or "").strip()[:120]})
            print("  hana curl:", (p.stdout or "").strip()[:60], (p.stderr or "").strip()[:80])
        except Exception as e:  # noqa: BLE001
            out.append({"kind": "hana", "name": "curl", "error": str(e)[:100]})
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    s = s_new()
    results: list[dict] = []
    for fn in (check_heungkuk, check_mg, check_hwgeneral, check_meritz, check_kpub, check_carinfo):
        try:
            results += fn(s)
        except Exception as e:  # noqa: BLE001
            print(f"! {fn.__name__} 실패: {e}")
            results.append({"kind": fn.__name__, "error": str(e)[:160]})
    results += check_hana()
    (OUT / "endpoints.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("endpoints done →", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

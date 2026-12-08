#!/usr/bin/env python3
"""렛츠인슈 한국 IP 전용 공시실 수집기 — 7개 손보사 + 보험다모아.

클라우드(해외 IP)는 이 사이트들에 접속할 수 없으므로, 한국 회선 맥에서 실행하는
`collect_kr_local.py` 가 이 모듈의 원천 함수를 호출한다.

각 원천 함수는 다음 형태의 결과를 돌려준다.

    {"source": "현대해상 상품공시", "source_url": "...", "insurer_id": "insurer-002",
     "insurer": "현대해상",
     "products": [
        {"code": "hyundai:...", "name": "상품명", "group": "장기", "kind": "종합",
         "channel": "", "versions": [
            {"sale_start": "2026-01-01", "sale_end": None, "status": "판매중",
             "docs": [{"kind": "policy_terms", "url": "https://..."}]}]}]}

문서 종류(kind)는 렛츠인슈 정본과 같다.
    policy_terms(보험약관) · business_method(사업방법서) ·
    product_summary(상품요약서) · product_description(상품설명서)

원칙
    - 공개 페이지만, 로그인·캡차·우회 없이. 요청 간 0.4초 이상, 호스트당 동시 2개 이하.
    - 파일(PDF)은 내려받지 않고 URL만 남긴다. 내려받기는 fetch_docs.py 담당.
    - 한 번 확인한 파일 경로는 `data/insu/source_cache/kr_<원천>_files.json` 에 남겨
      다음 실행에서 다시 묻지 않는다(멱등·재개 가능).

사용(직접 확인용)
    python3 scripts/insu/kr_disclosure.py --only hyundai --limit-products 20
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

import requests

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "insu" / "source_cache"

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"}

REQUEST_GAP = 0.4          # 요청 간 최소 간격(초)
DOC_KINDS = {"clau": "policy_terms", "userMthd": "business_method",
             "prodSmry": "product_summary", "prodNote": "product_description"}

_lock = threading.Lock()
_last_at = [0.0]


def log(msg: str) -> None:
    print(msg, flush=True)


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def polite_get(s: requests.Session, url: str, **kw):
    """호스트 부담을 낮추기 위해 모든 요청을 0.4초 이상 간격으로 보낸다(스레드 공용)."""
    with _lock:
        wait = REQUEST_GAP - (time.time() - _last_at[0])
        if wait > 0:
            time.sleep(wait)
        _last_at[0] = time.time()
    return s.get(url, timeout=45, **kw)


def polite_post(s: requests.Session, url: str, **kw):
    with _lock:
        wait = REQUEST_GAP - (time.time() - _last_at[0])
        if wait > 0:
            time.sleep(wait)
        _last_at[0] = time.time()
    return s.post(url, timeout=60, **kw)


def kst() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def ymd(v: str | None) -> str | None:
    if not v:
        return None
    d = re.sub(r"[^0-9]", "", str(v))
    if len(d) >= 8:
        y = int(d[:4])
        if y < 1950:            # 0001-01-01 / 00000000 같은 무효값
            return None
        return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
    return None


def is_open(end: str | None) -> bool:
    return end is None or end >= "2999-01-01"


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def save_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _hid(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]


# ================================================================ 현대해상
HYUNDAI_HOME = "https://www.hi.co.kr"
HYUNDAI_PAGE = "https://www.hi.co.kr/serviceAction.do?menuId=100932"
HYUNDAI_GROUPS = {"01": "장기보험", "02": "자동차보험", "03": "저축성보험",
                  "04": "일반보험", "05": "퇴직연금"}


def _hyundai_call(s: requests.Session, tran_id: str, request: dict) -> dict | None:
    body = {"header": {"gId": "".join(random.choice("0123456789") for _ in range(30)),
                       "tranId": tran_id, "channelId": "HI-HOME", "clientIp": "127.0.0.1",
                       "menuId": "100932", "loginId": None},
            "request": request}
    r = polite_post(s, HYUNDAI_HOME + "/ajax.xhi", json=body,
                    headers={"Referer": HYUNDAI_PAGE, "X-Requested-With": "XMLHttpRequest"})
    r.raise_for_status()
    return r.json()


def harvest_hyundai(s: requests.Session, limit_products: int | None = None,
                    max_resolve: int = 4000) -> dict:
    """현대해상 상품공시 — 상품목록 1회 호출(판매중+판매중지) + 첸부파일 id→실제 URL 확인."""
    cache_path = CACHE / "kr_hyundai_files.json"
    files: dict[str, dict] = load_json(cache_path, {})

    d = _hyundai_call(s, "HHCA0310M38S", {})
    data = (d or {}).get("data") or {}
    rows = [("판매중", x) for x in (data.get("slYProdList") or [])] + \
           [("판매중지", x) for x in (data.get("slNProdList") or [])]
    log(f"[현대해상] 상품공시 응답 {len(rows)}행 "
        f"(판매중 {len(data.get('slYProdList') or [])}·판매중지 {len(data.get('slNProdList') or [])})")

    doc_fields = (("clauApnflId", "policy_terms"), ("userMthdApnflId", "business_method"),
                  ("prodSmryApnflId", "product_summary"), ("prodNoteApnflId", "product_description"))
    products: dict[str, dict] = {}
    pending: list[str] = []
    for status, row in rows:
        name = re.sub(r"\s+", " ", (row.get("prodNm") or "")).strip()
        if not name:
            continue
        cat = (row.get("prodCatCd") or "").strip()
        code = f"hyundai:{_hid(name, cat)}"
        p = products.get(code)
        if p is None:
            p = products[code] = {"code": code, "name": name,
                                  "group": HYUNDAI_GROUPS.get(cat[:2], "기타"),
                                  "kind": cat, "channel": "", "versions": []}
        ids = []
        for field, kind in doc_fields:
            fid = (row.get(field) or "").strip()
            if fid:
                ids.append({"kind": kind, "id": fid})
                if fid not in files:
                    pending.append(fid)
        start, end = ymd(row.get("slStDt")), ymd(row.get("slEdDt"))
        p["versions"].append({"sale_start": start, "sale_end": end,
                              "status": status, "channel": "", "_docs": ids})

    # 중복 판매기간 정리
    for p in products.values():
        uniq: dict[tuple, dict] = {}
        for v in p["versions"]:
            uniq[(v["sale_start"], v["sale_end"], v["status"])] = v
        p["versions"] = sorted(uniq.values(), key=lambda v: (v["sale_start"] or ""))

    # 첸부파일 경로 확인 — "모든 상품의 최신 판매기간"을 먼저 한 바퀴 돌고, 그 다음 과거 판매기간으로
    # 내려간다(업그레이드 2026-12-08: 한 상품의 과거 버전에 몰려 상품 수가 적게 잡히던 문제).
    def _ver_key(v: dict) -> int:
        return int((v.get("sale_start") or "0000-00-00").replace("-", "") or 0)

    ordered_products = sorted(
        products.values(),
        key=lambda p: (0 if any(v["status"] == "판매중" for v in p["versions"]) else 1,
                       -max((_ver_key(v) for v in p["versions"]), default=0)))
    versions_desc = {p["code"]: sorted(p["versions"], key=_ver_key, reverse=True)
                     for p in ordered_products}
    queue: list[str] = []
    seen_ids: set[str] = set()
    depth = 0
    while True:
        added_this_round = False
        for p in ordered_products:
            vs = versions_desc[p["code"]]
            if depth >= len(vs):
                continue
            added_this_round = True
            for d0 in vs[depth]["_docs"]:
                if d0["id"] not in files and d0["id"] not in seen_ids:
                    queue.append(d0["id"])
                    seen_ids.add(d0["id"])
        if not added_this_round:
            break
        depth += 1
    todo = queue[:max_resolve]
    log(f"[현대해상] 파일 경로 확인 대상 {len(todo)}건 (캐시 {len(files)}건, 미확인 {len(queue)}) · 판매기간 깊이 {depth}")
    done = 0
    for fid in todo:
        try:
            r = _hyundai_call(s, "HHCA0310M26S", {"apnflId": fid})
            fd = (r or {}).get("data") or {}
            path, nm, ext = fd.get("savPath"), fd.get("savFileNm"), fd.get("flExts")
            if path and nm:
                # 실제 열람 URL: /FileActionServlet/preview/0{path}/{savFileNm}.{ext}
                # (bizCommon.js getRestDownloadUrl 규칙 — 2026-12-08 실측 application/pdf)
                files[fid] = {"url": f"{HYUNDAI_HOME}/FileActionServlet/preview/0{path}/{quote(str(nm))}.{ext or 'pdf'}",
                              "name": fd.get("originalFileNm"), "bytes": fd.get("fileSz")}
            else:
                files[fid] = {"url": None}
        except Exception as e:  # noqa: BLE001
            log(f"  ! 파일 경로 확인 실패 {fid[:8]}: {str(e)[:80]}")
        done += 1
        if done % 200 == 0:
            save_json(cache_path, files)
            log(f"  {done}/{len(todo)} 경로 확인 · 캐시 {len(files)}건")
        if done % 50 == 0 and limit_products and len(products) and done > max_resolve:
            break
    save_json(cache_path, files)

    out = []
    dropped_versions = 0
    for p in products.values():
        versions = []
        for v in p["versions"]:
            docs = []
            for d0 in v.pop("_docs"):
                u = (files.get(d0["id"]) or {}).get("url")
                if u:
                    docs.append({"kind": d0["kind"], "url": u})
            if not docs:
                dropped_versions += 1
                continue
            versions.append({**v, "docs": docs})
        if not versions:
            continue
        out.append({**p, "versions": versions})
    if limit_products:
        out = out[:limit_products]
    log(f"[현대해상] 문서 있는 상품 {len(out)}개 / 판매기간 "
        f"{sum(len(p['versions']) for p in out)}건 (문서 미확인으로 뺀 판매기간 {dropped_versions}건)")
    return {"source": "현대해상 상품공시", "source_url": HYUNDAI_PAGE,
            "insurer_id": "insurer-002", "insurer": "현대해상", "products": out,
            "stats": {"rows": len(rows), "file_cache": len(files),
                      "unresolved_files": len([x for x in pending if x not in files])}}


# ================================================================ 흥국화재
HK_BASE = "https://www.heungkukfire.co.kr"
HK_LIST = HK_BASE + "/FRW/announce/insGoodsGongsiSale.do"
HK_DOWNLOAD = HK_BASE + "/common/download.do"
HK_DOC_KIND = (("사업방법서", "business_method"), ("상품요약서", "product_summary"),
               ("상품설명서", "product_description"), ("약관", "policy_terms"))


def _hk_kind(label: str, fname: str) -> str | None:
    for word, kind in HK_DOC_KIND:
        if word in label or word in fname:
            return kind
    return None


def harvest_heungkuk(s: requests.Session, max_pages: int = 200) -> dict:
    """흥국화재 보험상품공시 — 판매/판매중지 × 장기/일반/자동차 탭, 페이지 POST."""
    rows: dict[tuple, dict] = {}
    for mode in ("go", "stop"):
        for itype in ("1", "2", "3"):
            for page in range(1, max_pages + 1):
                r = polite_post(s, HK_LIST, data={"page": str(page), "mode": mode,
                                                  "type": itype, "searchvalue": ""},
                                headers={"Referer": HK_LIST})
                r.encoding = "utf-8"
                found = 0
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S):
                    cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
                    if len(cells) < 4:
                        continue
                    name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cells[2])).strip()
                    if not name or len(name) < 4:
                        continue
                    date = re.search(r"(\d{4})-(\d{2})-(\d{2})", re.sub(r"<[^>]+>", " ", cells[3]))
                    docs = []
                    for path, fname, save in re.findall(
                            r"fn_filedownX\('([^']*)',\s*'([^']*)',\s*'([^']*)'", tr):
                        label = fname
                        kind = _hk_kind(label, fname)
                        if not kind:
                            continue
                        docs.append({"kind": kind, "url": HK_DOWNLOAD + "?" + urlencode(
                            {"URL": "/common/download.do", "FILE_NAME": path + save,
                             "TYPE": "filedownX", "FILE_EXT_NAME": fname}),
                                     "_save": save, "_path": path})
                    key = (name, date.group(0) if date else "")
                    if key in rows:
                        continue
                    rows[key] = {"name": name, "date": date.group(0) if date else None,
                                 "mode": mode, "type": itype,
                                 "category": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cells[0])).strip(),
                                 "docs": docs}
                    found += 1
                if not found:
                    break
            log(f"[흥국화재] mode={mode} type={itype} 완료 · 누적 {len(rows)}행")

    products: dict[str, dict] = {}
    for (name, date), row in rows.items():
        code = f"heungkuk:{_hid(name)}"
        p = products.setdefault(code, {"code": code, "name": name,
                                       "group": {"1": "장기보험", "2": "일반보험", "3": "자동차보험"}
                                                .get(row["type"], "기타"),
                                       "kind": row["category"], "channel": "", "versions": []})
        if not row["docs"]:
            continue
        p["versions"].append({"sale_start": date, "sale_end": None,
                              "status": "판매중" if row["mode"] == "go" else "판매중지",
                              "channel": "", "docs": [{"kind": d["kind"], "url": d["url"]}
                                                      for d in row["docs"]],
                              "download": [{"kind": d["kind"], "path": d["_path"],
                                            "save": d["_save"]} for d in row["docs"]]})
    out = []
    for p in products.values():
        if not p["versions"]:
            continue
        p["versions"].sort(key=lambda v: v["sale_start"] or "")
        out.append(p)
    log(f"[흥국화재] 문서 있는 상품 {len(out)}개 / 판매기간 "
        f"{sum(len(p['versions']) for p in out)}건")
    return {"source": "흥국화재 보험상품공시", "source_url": HK_LIST,
            "insurer_id": "insurer-008", "insurer": "흥국화재", "products": out,
            "stats": {"rows": len(rows)}}


# ================================================================ 보험다모아
IM_BASE = "https://www.e-insmarket.or.kr"
IM_LISTS = [
    ("/guaranteeIns/guaranteeInsList.knia?menuId=C001", "보장성·질병"),
    ("/guaranteeIns/guaranteeInsList.knia?menuId=C002", "보장성·암"),
    ("/guaranteeIns/guaranteeInsList.knia?menuId=C003", "보장성·상해"),
    ("/guaranteeIns/guaranteeInsList.knia?menuId=C004", "보장성·운전자"),
    ("/guaranteeIns/guaranteeInsList.knia?menuId=C005", "보장성·어린이"),
    ("/guaranteeIns/guaranteeInsList.knia?menuId=C008", "보장성·치아"),
    ("/mins/minsInsList.knia?prdtSmlClsCd=G004", "실손의료(5세대)"),
    ("/mins/minsInsList.knia?prdtSmlClsCd=G002", "실손의료(유병력자)"),
    ("/pensionIns/pensionInsList.knia?prdtSmlClsCd=B001", "연금저축"),
    ("/pensionIns/pensionInsList.knia?prdtSmlClsCd=B002", "연금보험"),
    ("/cancerIns/cancerInsList.knia", "암보험"),
    ("/tripIns/tripInsList.knia?prdtSmlClsCd=H001", "여행자(해외)"),
    ("/tripIns/tripInsList.knia?prdtSmlClsCd=H002", "여행자(국내)"),
]


def harvest_insmarket(s: requests.Session) -> dict:
    """보험다모아 상품비교 — 상품·보험료·가입경로. (약관 PDF는 공시하지 않는다)"""
    items = []
    for path, label in IM_LISTS:
        url = IM_BASE + path
        try:
            r = polite_get(s, url, headers={"Referer": IM_BASE + "/"})
            r.encoding = "utf-8"
        except Exception as e:  # noqa: BLE001
            log(f"[보험다모아] {label} 실패: {str(e)[:80]}")
            continue
        found = 0
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S):
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", tr))
            if "보험" not in txt or len(txt) < 60:
                continue
            cells = [c.strip() for c in txt.split("|") if c.strip()]
            if len(cells) < 4:
                continue
            items.append({"category": label, "url": url, "cells": cells[:8]})
            found += 1
        log(f"[보험다모아] {label}: {found}행")
    log(f"[보험다모아] 상품 행 {len(items)}건 (약관 파일 미제공 → 문서 링크 0)")
    return {"source": "보험다모아 상품비교", "source_url": IM_BASE + "/",
            "insurer_id": None, "insurer": "보험다모아", "items": items,
            "stats": {"rows": len(items), "documents": 0}}


# ================================================================ MG손해보험
MG_PAGE = "https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006"
MG_AJAX = "https://www.yebyeol.co.kr/PB031210_001.ajax"
MG_HOSTS = ("https://www.mggeneralins.com", "https://www.yebyeol.co.kr")
MG_DOC_FIELDS = (("doc1", "product_summary"), ("doc2", "policy_terms"),
                 ("doc3", "business_method"), ("doc4", "product_description"))


def harvest_mg(s: requests.Session, max_resolve: int = 0) -> dict:
    """MG손해보험(예별손해보험) 공시 — XPLATFORM ajax(PB031210_001) 상품목록.

    페이지의 comToken 을 먼저 받아야 응답한다. 상품군(L/G/A)×중분류×판매여부를 돌며
    dataIdno 기준으로 중복을 없앤다.
    """
    page = polite_get(s, MG_PAGE)
    m = re.search(r"comToken['\"]?\s*[:=]\s*['\"]([0-9A-Z]{16,})", page.text) or \
        re.search(r"name=['\"]comToken['\"]\s+value=['\"]([0-9A-Z]{16,})", page.text)
    token = m.group(1) if m else ""
    if not token:
        log("[MG손보] comToken 을 찾지 못해 중단")
        return {"source": "MG손해보험 공시", "source_url": MG_PAGE, "insurer_id": "insurer-009",
                "insurer": "MG손해보험", "products": [], "stats": {"error": "no_token"}}

    rows: dict[str, dict] = {}
    for lccd, label in (("L", "장기보험"), ("G", "일반보험"), ("A", "자동차보험"), ("E", "기타")):
        for mccd in [str(x) for x in range(10, 26)]:
            for sale in ("1", "0"):
                data = {"comToken": token, "devonTokenFieldSessionscope": "comToken",
                        "searchPrdtLccd": lccd, "searchPrdtMccd": mccd,
                        "searchPrdtSaleYn": sale, "searchText": ""}
                try:
                    r = polite_post(s, MG_AJAX, data=data,
                                    headers={"Referer": MG_PAGE, "X-Requested-With": "XMLHttpRequest",
                                             "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
                    got = ((r.json() or {}).get("list") or {}).get("rows") or []
                except Exception:  # noqa: BLE001
                    continue
                for row in got:
                    code = (row.get("dataIdno") or row.get("inskdCd") or "").strip()
                    if not code:
                        continue
                    key = f"{code}|{row.get('saleDate')}|{row.get('saleEnddt')}"
                    rows.setdefault(key, {**row, "_group": label})
    log(f"[MG손보] 상품공시 행 {len(rows)}건 (판매여부·상품군 순회)")

    products: dict[str, dict] = {}
    for row in rows.values():
        code = (row.get("dataIdno") or row.get("inskdCd") or "").strip()
        name = re.sub(r"\s+", " ", (row.get("inskdNm") or row.get("inskdAbbrNm") or "")).strip()
        if not name:
            continue
        pid = f"mg:{code}"
        p = products.setdefault(pid, {"code": pid, "name": name, "group": row.get("_group") or "기타",
                                      "kind": row.get("prdtMccd") or "", "channel": "", "versions": []})
        docs = []
        for fld, kind in MG_DOC_FIELDS:
            rel = (row.get(f"{fld}Act") or "").strip()
            if not rel:
                continue
            if not rel.startswith("/"):
                rel = "/" + rel
            docs.append({"kind": kind, "url": MG_HOSTS[0] + quote(rel, safe="/")})
        if not docs:
            continue
        end = ymd(row.get("saleEnddt"))
        p["versions"].append({"sale_start": ymd(row.get("saleDate")), "sale_end": end,
                              "status": "판매중" if (row.get("prdtSaleYn") == "1" and is_open(end)) else "판매중지",
                              "channel": "", "docs": docs})
    out = []
    for p in products.values():
        uniq = {(v["sale_start"], v["sale_end"], tuple(sorted(d["url"] for d in v["docs"]))): v
                for v in p["versions"]}
        p["versions"] = sorted(uniq.values(), key=lambda v: v["sale_start"] or "")
        if p["versions"]:
            out.append(p)
    log(f"[MG손보] 문서 있는 상품 {len(out)}개 / 판매기간 {sum(len(p['versions']) for p in out)}건")
    return {"source": "MG손해보험 상품공시", "source_url": MG_PAGE,
            "insurer_id": "insurer-009", "insurer": "MG손해보험", "products": out,
            "stats": {"rows": len(rows)}}


# ================================================================ main(직접 확인용)
SOURCES = {"hyundai": harvest_hyundai, "heungkuk": harvest_heungkuk,
           "mg": harvest_mg, "insmarket": harvest_insmarket}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="hyundai,heungkuk,insmarket")
    ap.add_argument("--limit-products", type=int, default=None)
    ap.add_argument("--max-resolve", type=int, default=4000)
    ap.add_argument("--out", default="data/insu/kr_collect_preview.json")
    args = ap.parse_args()
    s = session()
    wanted = {x.strip() for x in args.only.split(",") if x.strip()}
    out = {}
    for name in wanted:
        fn = SOURCES.get(name)
        if not fn:
            log(f"! 알 수 없는 원천 {name}")
            continue
        t0 = time.time()
        if name == "hyundai":
            out[name] = fn(s, limit_products=args.limit_products, max_resolve=args.max_resolve)
        else:
            out[name] = fn(s)
        log(f"  {name} {time.time()-t0:.0f}s")
    save_json(ROOT / args.out, {"at": kst(), "sources": {k: {"stats": v.get("stats"),
                                                            "products": len(v.get("products") or []),
                                                            "items": len(v.get("items") or [])}
                                                        for k, v in out.items()}})
    return 0


if __name__ == "__main__":
    sys.exit(main())

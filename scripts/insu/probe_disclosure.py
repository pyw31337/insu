#!/usr/bin/env python3
"""한국 IP 전용 — 보험사 공시실·보험다모아·협회 공시 화면 원본 덤프(맥 전용).

이 스크립트는 **수집기가 아니라 구조 조사기**다. 해외 IP에서는 접속이 끊기는
사이트(7개 손보사 공시실, 보험다모아, 손해보험협회 공시실)의 실제 진입 화면과
화면이 부르는 XHR/JSON API를 그대로 저장해, 클라우드에서 파서를 확정할 수 있게 한다.

저장물 (기본 data/insu/kr_raw/probe/<slug>/)
    robots.txt   해당 호스트 robots.txt 원문
    req.html     requests 로 받은 원본 HTML(서버 렌더링 확인용)
    dom.html     Playwright 로 렌더링(스크롤 포함)한 DOM
    net.json     XHR/fetch 목록(URL·메서드·상태·Content-Type·POST 본문)
    bodies/      XHR 응답 본문(JSON·HTML, 1.5MB 이하)
    links.json   렌더링 DOM 의 문서 후보 링크(href/onclick)

사용 (한국 회선에서)
    python3 scripts/insu/probe_disclosure.py --outdir data/insu/kr_raw/probe
    python3 scripts/insu/probe_disclosure.py --only hyundai_list,meritz_list --no-static
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# (slug, url, note)
TARGETS: list[tuple[str, str, str]] = [
    # ── 7개 손보사 공시실
    ("hyundai_list", "https://www.hi.co.kr/serviceAction.do?menuId=100932", "현대해상 보험상품공시(상품목록)"),
    ("hyundai_info", "https://www.hi.co.kr/serviceAction.do?menuId=100931", "현대해상 금융상품공시 안내"),
    ("meritz_list", "https://www.meritzfire.com/disclosure/product-announcement/product-list.do", "메리츠화재 상품목록"),
    ("hwgeneral_list", "https://www.hwgeneralins.com/notice/ir/product-ing01.do", "한화손보 상품공시실"),
    ("heungkuk_sale", "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do", "흥국화재 보험상품공시(판매)"),
    ("mg_list", "https://www.mggeneralins.com/PB031210DM.scp?menuId=MN0803006", "MG손보 상품공시"),
    ("nhfire_list", "https://www.nhfire.co.kr/announce/productAnnounce/retrieveInsuranceProductsAnnounce.nhfire",
     "NH농협손보 보험상품공시"),
    ("hana_sale", "https://www.hanainsure.co.kr/w/disclosure/product/saleProduct", "하나손보 판매상품 공시"),
    # ── 손해보험협회 공시실(비교공시)
    ("kpub_home", "https://kpub.knia.or.kr/", "손해보험협회 공시실 홈"),
    ("kpub_guarantee", "https://kpub.knia.or.kr/productDisc/longTermGuarantee/longTermGuaranteeInf.do",
     "협회 보장성보험 비교공시"),
    ("kpub_saving", "https://kpub.knia.or.kr/productDisc/longTermSaving/longTermSavingInf.do",
     "협회 저축성보험 비교공시"),
    ("kpub_guide", "https://kpub.knia.or.kr/productDisc/guide/productInf.do", "협회 상품비교공시 안내"),
    ("carinfo_law", "https://carinfo.knia.or.kr/lmxsrv/law/icnyLawList.do", "자동차보험 종합포털 약관 목록"),
    # ── 보험다모아
    ("insmarket_home", "https://www.e-insmarket.or.kr/", "보험다모아 홈"),
    ("insmarket_cim", "https://www.e-insmarket.or.kr/ciminfo/CIMInfo.knia", "보험다모아 운영안내"),
    ("insmarket_mins", "https://www.e-insmarket.or.kr/mins/minsInsList.knia?prdtSmlClsCd=G004", "보험다모아 실손 비교목록"),
    ("insmarket_guarantee", "https://www.e-insmarket.or.kr/guaranteeIns/guaranteeInsList.knia?menuId=C001",
     "보험다모아 보장성 비교목록"),
    # ── 흥국화재 첨부 다운로드 함수 정의(파일 URL 조립 규칙 확인)
    ("heungkuk_commonjs", "https://www.heungkukfire.co.kr/common/js/cyber_common.js", "흥국화재 공통 스크립트"),
]

DOC_HINT = re.compile(r"(pdf|hwp|hwpx|download|filedown|fileDown|file_down|attach|atch|\.zip|\.doc)", re.I)

# 실제 파서를 만들기 전에 "이 요청이 진짜 데이터를 준다"를 한 번에 확인하는 직접 호출 목록
# (slug, method, url, opts)  opts: params / data / json / headers
HX_HEADER = {"gId": "1a433acba55e153529373333887600", "channelId": "HI-HOME",
             "clientIp": "127.0.0.1", "menuId": "100932", "loginId": None}
CHECKS: list[tuple[str, str, str, dict]] = [
    ("hyundai_check_list", "POST", "https://www.hi.co.kr/ajax.xhi", {
        "json": {"header": {**HX_HEADER, "tranId": "HHCA0310M38S"}, "request": {}},
        "headers": {"Referer": "https://www.hi.co.kr/serviceAction.do?menuId=100932"}}),
    ("hyundai_check_resolve", "POST", "https://www.hi.co.kr/ajax.xhi", {
        "json": {"header": {**HX_HEADER, "tranId": "HHCA0310M26S"},
                 "request": {"apnflId": "c1b7b31f-26be-4b4e-b778-42b4423c01e0"}},
        "headers": {"Referer": "https://www.hi.co.kr/serviceAction.do?menuId=100932"}}),
    ("heungkuk_check_download", "GET", "https://www.heungkukfire.co.kr/common/download.do", {
        "params": {"filePath": "/Upload/gongsi/goods/",
                   "fileRealName": "무배당 흥Good 실손의료보험(계약재매입용(단독형)_26.11)(갱신형) 약관.pdf",
                   "fileSaveName": "1796552054837899.pdf", "desYn": "Y"},
        "headers": {"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"}}),
    ("heungkuk_check_page2", "POST", "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do", {
        "data": {"page": "2", "mode": "go", "type": "1", "searchvalue": ""},
        "headers": {"Referer": "https://www.heungkukfire.co.kr/FRW/announce/insGoodsGongsiSale.do"}}),
    ("meritz_check_post", "POST", "https://www.meritzfire.com/disclosure/product-announcement/product-list.do", {
        "data": {"pageIndex": "1", "pageUnit": "10", "saleYn": "Y"},
        "headers": {"Referer": "https://www.meritzfire.com/disclosure/product-announcement/product-list.do",
                    "X-Requested-With": "XMLHttpRequest"}}),
    ("meritz_check_mobile", "GET", "https://m.meritzfire.com/disclosure/product-announcement/product-list.do", {
        "headers": {"Referer": "https://m.meritzfire.com/"}}),
    ("hana_check_mobile", "GET", "https://m.hanainsure.co.kr/w/disclosure/product/saleProduct", {
        "headers": {"Referer": "https://m.hanainsure.co.kr/"}}),
    ("hana_check_download", "GET", "https://www.hanainsure.co.kr/download/prd", {
        "params": {"instype": "74800", "spctype": "0", "type": "agree"},
        "headers": {"Referer": "https://www.hanainsure.co.kr/w/disclosure/product/saleProduct"}}),
    ("nhfire_check_headers", "GET", "https://www.nhfire.co.kr/announce/productAnnounce/retrieveInsuranceProductsAnnounce.nhfire", {
        "headers": {"Referer": "https://www.nhfire.co.kr/", "Accept": "text/html,application/xhtml+xml"}}),
    ("nhfire_check_mobile", "GET", "https://m.nhfire.co.kr/announce/productAnnounce/retrieveInsuranceProductsAnnounce.nhfire", {
        "headers": {"Referer": "https://m.nhfire.co.kr/"}}),
    ("kpub_check_post", "POST", "https://kpub.knia.or.kr/productDisc/longTermGuarantee/longTermGuaranteeInf.do", {
        "data": {"pageIndex": "1", "search_prodGroup": "", "search_columnArea": "simple"},
        "headers": {"Referer": "https://kpub.knia.or.kr/productDisc/longTermGuarantee/longTermGuaranteeInf.do"}}),
    ("kpub_check_nonlife", "GET", "https://kpub.knia.or.kr/productDisc/nonlife/nonlifeDisclosure.do", {
        "headers": {"Referer": "https://kpub.knia.or.kr/"}}),
    ("carinfo_check_law", "GET", "https://carinfo.knia.or.kr/lmxsrv/law/icnyLawList.do", {
        "params": {"searchCode": "001", "pageIndex": "1"},
        "headers": {"Referer": "https://carinfo.knia.or.kr/lmxsrv/law/icnyLawList.do"}}),
]


def now() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def robots_for(s: requests.Session, url: str, out: Path) -> dict:
    """robots.txt 를 받아 저장하고, 이 경로가 허용인지 대략 판정한다(Disallow 접두 일치)."""
    parts = urlparse(url)
    base = f"{parts.scheme}://{parts.netloc}"
    rec = {"host": parts.netloc, "url": base + "/robots.txt", "status": None, "disallow": [], "allowed": None}
    try:
        r = s.get(base + "/robots.txt", timeout=20)
        rec["status"] = r.status_code
        (out / "robots.txt").write_text(r.text, encoding="utf-8")
        if r.status_code == 200:
            cur_agents: list[str] = []
            for line in r.text.splitlines():
                line = line.split("#", 1)[0].strip()
                if not line or ":" not in line:
                    continue
                k, v = [x.strip() for x in line.split(":", 1)]
                if k.lower() == "user-agent":
                    cur_agents = [v]
                elif k.lower() == "disallow" and v and any(
                        a in ("*", "Mozilla", "Googlebot", "Yeti") or a.startswith("Mozilla") for a in cur_agents):
                    rec["disallow"].append(v)
            path = parts.path or "/"
            rec["allowed"] = not any(path.startswith(d) for d in rec["disallow"] if d != "/")
    except Exception as e:  # noqa: BLE001
        rec["error"] = str(e)[:120]
    return rec


def probe_static(s: requests.Session, slug: str, url: str, out: Path) -> dict:
    rec = {"mode": "static", "status": None, "bytes": 0, "title": "", "pdf_anchors": 0,
           "js_onclick_files": 0, "forms": 0}
    try:
        r = s.get(url, timeout=40)
        r.encoding = r.apparent_encoding or r.encoding or "utf-8"
        (out / "req.html").write_text(r.text, encoding="utf-8")
        rec["status"] = r.status_code
        rec["bytes"] = len(r.content)
        t = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
        rec["title"] = re.sub(r"\s+", " ", t.group(1)).strip()[:80] if t else ""
        rec["pdf_anchors"] = len(re.findall(r'href=["\'][^"\']*(?:pdf|hwp|download|filedown)[^"\']*', r.text, re.I))
        rec["js_onclick_files"] = len(re.findall(r"onclick=[\"'][^\"']*(?:Down|down|File|file)[^\"']*", r.text))
        rec["forms"] = len(re.findall(r"<form", r.text, re.I))
    except Exception as e:  # noqa: BLE001
        rec["error"] = str(e)[:160]
    return rec


def probe_playwright(ctx, slug: str, url: str, out: Path, scrolls: int) -> dict:
    rec = {"mode": "playwright", "status": None, "bytes": 0, "title": "", "xhr": 0, "anchors": 0,
           "pdf_anchors": 0, "onclick_files": 0, "error": None}
    net: list[dict] = []
    bodies_dir = out / "bodies"
    bodies_dir.mkdir(parents=True, exist_ok=True)
    page = ctx.new_page()
    page.set_default_timeout(20000)

    def on_response(resp):
        try:
            req = resp.request
            rt = req.resource_type
            if rt not in ("xhr", "fetch"):
                # XPLATFORM·구형 프레임워크는 other 로 전문을 주고받는다
                if not (rt == "other" and re.search(r"\.(do|scp|json|action|nhfire)", resp.url)):
                    return
            ct = (resp.headers or {}).get("content-type", "")
            item = {"url": resp.url, "method": req.method, "status": resp.status,
                    "ctype": ct[:80], "post": (req.post_data or "")[:600], "body": None}
            try:
                body = resp.text()
            except Exception:  # noqa: BLE001
                body = ""
            if body and len(body) <= 6_000_000 and re.search(r"json|javascript|text|xml|plain", ct, re.I):
                fn = f"b{len(net):03d}.json" if "json" in ct.lower() else f"b{len(net):03d}.txt"
                (bodies_dir / fn).write_text(body, encoding="utf-8", errors="replace")
                item["body"] = fn
                item["body_bytes"] = len(body)
            net.append(item)
        except Exception:  # noqa: BLE001
            return

    page.on("response", on_response)
    try:
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:  # noqa: BLE001
            rec["error"] = f"goto: {str(e)[:120]}"
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:  # noqa: BLE001
            pass
        for _ in range(scrolls):
            try:
                page.mouse.wheel(0, 3000)
                page.wait_for_timeout(1200)
            except Exception:  # noqa: BLE001
                break
        try:
            page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:  # noqa: BLE001
            pass
        rec["title"] = page.title()[:80]
        html = page.content()
        (out / "dom.html").write_text(html, encoding="utf-8")
        rec["bytes"] = len(html)
        anchors = page.eval_on_selector_all("a", "els => els.map(e => [e.href, (e.innerText||'').trim().slice(0,100), e.getAttribute('onclick')||''])")
        rec["anchors"] = len(anchors)
        docs = [{"href": h, "text": t, "onclick": o[:300]}
                for h, t, o in anchors
                if (h and DOC_HINT.search(h)) or (o and DOC_HINT.search(o)) or (t and re.search(r"약관|요약서|사업방법서|다운로드", t))]
        rec["pdf_anchors"] = sum(1 for d in docs if d["href"] and DOC_HINT.search(d["href"]))
        rec["onclick_files"] = sum(1 for d in docs if d["onclick"] and DOC_HINT.search(d["onclick"]))
        (out / "links.json").write_text(json.dumps(docs[:400], ensure_ascii=False, indent=1), encoding="utf-8")
        rec["status"] = 200
    except Exception as e:  # noqa: BLE001
        rec["error"] = rec["error"] or str(e)[:160]
    finally:
        page.close()
        rec["xhr"] = len(net)
        (out / "net.json").write_text(json.dumps(net, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


def run_checks(s: requests.Session, out_root: Path) -> list[dict]:
    """직접 호출로 데이터 엔드포인트를 확인한다(수집 아님·확인용 1회씩)."""
    out_dir = out_root / "checks"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for slug, method, url, opts in CHECKS:
        rec = {"slug": slug, "method": method, "url": url, "status": None, "ctype": "", "bytes": 0}
        try:
            kw = {k: v for k, v in opts.items() if k in ("params", "data", "json", "headers")}
            r = s.request(method, url, timeout=45, allow_redirects=True, **kw)
            body = r.content
            rec["status"] = r.status_code
            rec["ctype"] = (r.headers.get("content-type") or "")[:60]
            rec["bytes"] = len(body)
            rec["pdf"] = body[:5] == b"%PDF-"
            if rec["pdf"] or len(body) <= 400_000:
                (out_dir / f"{slug}.bin").write_bytes(body)
            text = body.decode("utf-8", "replace")
            rec["head"] = re.sub(r"\s+", " ", text)[:220]
            rec["rows"] = text.count("<tr")
            rec["pdf_links"] = len(re.findall(r"pdf", text, re.I))
            for key in ("totalRowCount", "pageIndex", "page"):
                m = re.search(rf'"{key}"\s*:\s*"?(\d+)', text)
                if m:
                    rec[key] = int(m.group(1))
        except Exception as e:  # noqa: BLE001
            rec["error"] = str(e)[:160]
        rows.append(rec)
        print(f"  check {slug}: {rec.get('status')} {rec.get('ctype')} {rec.get('bytes')}B "
              f"rows={rec.get('rows')} pdf={rec.get('pdf')}"
              f" {'ERR:' + rec['error'] if rec.get('error') else ''}")
        time.sleep(0.6)
    (out_root / "checks.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="data/insu/kr_raw/probe")
    ap.add_argument("--only", default="")
    ap.add_argument("--scrolls", type=int, default=3)
    ap.add_argument("--checks", action="store_true", help="직접 호출 확인만 수행(CHECKS 목록)")
    ap.add_argument("--no-static", action="store_true")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    wanted = {x.strip() for x in args.only.split(",") if x.strip()}
    targets = [t for t in TARGETS if not wanted or t[0] in wanted]
    root = Path(args.outdir)
    root.mkdir(parents=True, exist_ok=True)

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})

    manifest = {"schema": "letsinsu.kr_disclosure_probe.v1", "probed_at": now(), "pages": []}
    if args.checks:
        run_checks(s, root)
        if not targets:
            return 0
    pw = None
    ctx = None
    try:
        if not args.no_browser:
            from playwright.sync_api import sync_playwright
            pw = sync_playwright().start()
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
            ctx = browser.new_context(user_agent=UA, locale="ko-KR",
                                      viewport={"width": 1440, "height": 1000},
                                      extra_http_headers={"Accept-Language": "ko-KR,ko;q=0.9"})
    except Exception as e:  # noqa: BLE001
        print(f"! playwright 사용 불가({str(e)[:80]}) — 정적 수집만")
        ctx = None

    for slug, url, note in targets:
        out = root / slug
        out.mkdir(parents=True, exist_ok=True)
        rec: dict = {"slug": slug, "url": url, "note": note, "at": now()}
        rec["robots"] = robots_for(s, url, out)
        if not args.no_static:
            rec["static"] = probe_static(s, slug, url, out)
            time.sleep(0.5)
        if ctx is not None:
            rec["playwright"] = probe_playwright(ctx, slug, url, out, args.scrolls)
            time.sleep(0.5)
        manifest["pages"].append(rec)
        st = rec.get("static") or {}
        pwr = rec.get("playwright") or {}
        print(f"{slug}: st={st.get('status')}/{st.get('bytes')}B pdf={st.get('pdf_anchors')} "
              f"| pw={pwr.get('status')} xhr={pwr.get('xhr')} anchors={pwr.get('anchors')} "
              f"pdflink={pwr.get('pdf_anchors')} onclick={pwr.get('onclick_files')} "
              f"{'ERR:' + str(pwr.get('error'))[:60] if pwr.get('error') else ''}")

    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if pw is not None:
        try:
            pw.stop()
        except Exception:  # noqa: BLE001
            pass
    print(f"probe done → {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

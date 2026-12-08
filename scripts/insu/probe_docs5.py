#!/usr/bin/env python3
"""한국 IP 전용 — 메리츠·한화 앱 번들/목록 경로 추적 + NH·하나 실브라우저(Chrome) 시도."""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
OUT = Path("data/insu/kr_raw/lab8")


def main() -> int:
    (OUT / "js").mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    out: dict = {}

    # 1) 메리츠 앵귤러 앱 번들
    for name, url in (("app_js", "https://www.meritzfire.com/common/app/app.js"),
                      ("comm_common_js", "https://www.meritzfire.com/default/app/comm/common.js?v=2.1.39"),
                      ("comm_js", "https://www.meritzfire.com/default/app/comm/comm.js?v=2.1.39"),
                      ("core_js", "https://www.meritzfire.com/common/app/core/core.js")):
        try:
            r = s.get(url, timeout=40)
            (OUT / "js" / f"meritz_{name}.js").write_text(r.text, encoding="utf-8")
            eps = sorted(set(re.findall(r"['\"]([A-Za-z0-9_/\-]*\.(?:do|json))['\"]", r.text)))
            prods = [ln.strip()[:120] for ln in r.text.splitlines() if "product" in ln.lower()][:6]
            out[f"meritz_{name}"] = {"status": r.status_code, "bytes": len(r.content),
                                     "endpoints": eps[:20], "product_hits": prods}
            print(f"  meritz {name}: {r.status_code} {len(r.content)}B eps={len(eps)}")
        except Exception as e:  # noqa: BLE001
            out[f"meritz_{name}"] = {"error": str(e)[:120]}

    # 2) 한화 JS에서 목록 호출 경로
    for name, url in (("biz_common", "https://www.hwgeneralins.com/js/biz-common.js?v=2026120816"),
                      ("common", "https://www.hwgeneralins.com/js/common.js"),
                      ("libs", "https://www.hwgeneralins.com/js/libs.js")):
        try:
            r = s.get(url, timeout=40)
            (OUT / "js" / f"hw_{name}.js").write_text(r.text, encoding="utf-8")
            eps = sorted(set(re.findall(r"['\"](/[A-Za-z0-9_/\-]*\.(?:do|json))['\"]", r.text)))
            prd = sorted(set(re.findall(r"['\"]([^'\"]*product[^'\"]*)['\"]", r.text, re.I)))[:10]
            out[f"hw_{name}"] = {"status": r.status_code, "bytes": len(r.content),
                                 "endpoints": eps[:25], "product_paths": prd}
            print(f"  hw {name}: {r.status_code} {len(r.content)}B eps={len(eps)}")
        except Exception as e:  # noqa: BLE001
            out[f"hw_{name}"] = {"error": str(e)[:120]}

    # 3) 실브라우저(설치된 Chrome)로 NH·하나·메리츠 시도
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True,
                                            args=["--disable-blink-features=AutomationControlled"])
                mode = "chrome"
            except Exception as e:  # noqa: BLE001
                print("  chrome 채널 실패:", str(e)[:80])
                browser = p.chromium.launch(headless=True,
                                            args=["--disable-blink-features=AutomationControlled"])
                mode = "chromium"
            ctx = browser.new_context(user_agent=UA, locale="ko-KR",
                                      viewport={"width": 1440, "height": 1000})
            ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
            targets = {
                "nhfire": "https://www.nhfire.co.kr/announce/productAnnounce/retrieveInsuranceProductsAnnounce.nhfire",
                "hana": "https://www.hanainsure.co.kr/w/disclosure/product/saleProduct",
                "meritz": "https://www.meritzfire.com/disclosure/product-announcement/product-list.do#!/",
            }
            for slug, url in targets.items():
                page = ctx.new_page()
                xhrs: list[dict] = []

                def on_resp(resp, bucket=xhrs):
                    try:
                        if resp.request.resource_type in ("xhr", "fetch"):
                            ct = (resp.headers or {}).get("content-type", "")[:50]
                            item = {"url": resp.url[:200], "status": resp.status,
                                    "ctype": ct, "method": resp.request.method,
                                    "post": (resp.request.post_data or "")[:200]}
                            if "json" in ct.lower():
                                try:
                                    item["len"] = len(resp.text())
                                except Exception:  # noqa: BLE001
                                    pass
                            bucket.append(item)
                    except Exception:  # noqa: BLE001
                        pass

                page.on("response", on_resp)
                rec = {"mode": mode, "url": url}
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=40000)
                    page.wait_for_timeout(6000)
                    for _ in range(2):
                        page.mouse.wheel(0, 2500)
                        page.wait_for_timeout(1500)
                    rec["title"] = page.title()[:60]
                    html = page.content()
                    rec["bytes"] = len(html)
                    rec["rows"] = html.count("<tr")
                    rec["pdf_links"] = len(re.findall(r"\.pdf", html, re.I))
                    (OUT / f"{slug}_dom.html").write_text(html, encoding="utf-8")
                    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))[:300]
                    rec["text"] = txt
                except Exception as e:  # noqa: BLE001
                    rec["error"] = str(e)[:140]
                rec["xhr"] = xhrs[:20]
                out[slug] = rec
                print(f"  {slug}({mode}): title={rec.get('title')} bytes={rec.get('bytes')} "
                      f"rows={rec.get('rows')} xhr={len(xhrs)} err={rec.get('error','')[:60]}")
                page.close()
            browser.close()
    except Exception as e:  # noqa: BLE001
        out["browser_error"] = str(e)[:140]
        print("! 브라우저 실패:", str(e)[:100])

    (OUT / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("lab8 done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

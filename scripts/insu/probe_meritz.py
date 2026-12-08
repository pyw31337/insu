#!/usr/bin/env python3
"""메리츠화재 상품목록 — 앵귤러 앱이 부르는 json.smart 요청 본문/응답과 pdfDown 규칙 수집."""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
OUT = Path("data/insu/kr_raw/lab10")


def main() -> int:
    (OUT / "resp").mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    out: dict = {}

    js_url = "https://www.meritzfire.com/default/app/biz/cu/ua/pdpban/salPdLst.js"
    try:
        r = s.get(js_url, timeout=40)
        (OUT / "salPdLst.js").write_text(r.text, encoding="utf-8")
        txt = r.text
        out["js"] = {"status": r.status_code, "bytes": len(r.content)}
        for key in ("pdfDown", "json.smart", "serviceId", "svcId", "DOWN", "file1"):
            idx = txt.find(key)
            if idx >= 0:
                out.setdefault("snippets", {})[key] = re.sub(r"\s+", " ", txt[max(0, idx - 120):idx + 320])[:420]
        print("  js:", r.status_code, len(r.content))
    except Exception as e:  # noqa: BLE001
        out["js"] = {"error": str(e)[:120]}

    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True)
            except Exception:  # noqa: BLE001
                browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(user_agent=UA, locale="ko-KR")
            page = ctx.new_page()
            captured = []

            def on_response(resp):
                try:
                    if "/json.smart" not in resp.url:
                        return
                    req = resp.request
                    body = (req.post_data or "")
                    try:
                        text = resp.text()
                    except Exception:  # noqa: BLE001
                        text = ""
                    idx = len(captured)
                    if text:
                        (OUT / "resp" / f"r{idx:02d}.json").write_text(text, encoding="utf-8")
                    captured.append({"i": idx, "post": body[:2000], "len": len(text),
                                     "head": text[:200]})
                except Exception:  # noqa: BLE001
                    pass

            page.on("response", on_response)
            page.goto("https://www.meritzfire.com/disclosure/product-announcement/product-list.do#!/",
                      wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(7000)
            for _ in range(3):
                page.mouse.wheel(0, 3000)
                page.wait_for_timeout(1200)
            out["page"] = {"title": page.title()[:60],
                           "rows": page.content().count("<tr"),
                           "captured": len(captured)}
            out["requests"] = captured
            print("  page rows:", out["page"]["rows"], "json.smart hits:", len(captured))
            browser.close()
    except Exception as e:  # noqa: BLE001
        out["browser"] = str(e)[:160]
        print("! browser", str(e)[:100])

    (OUT / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("lab10 done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

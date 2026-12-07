import asyncio, json, os, threading, functools, sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(os.path.dirname(os.path.dirname(ROOT)))  # repo root
OUT = "reports/insu-v3-2026-12-07"
BASE = "http://127.0.0.1:8765"


def serve():
    handler = functools.partial(SimpleHTTPRequestHandler, directory=os.getcwd())
    httpd = ThreadingHTTPServer(("127.0.0.1", 8765), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd

async def audit(page, label, errs, fails):
    sw = await page.evaluate("({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,bw:document.body.scrollWidth})")
    broken = await page.evaluate("[...document.images].filter(i=>i.complete&&i.naturalWidth===0).map(i=>i.currentSrc||i.src)")
    return {"page": label, "scrollWidth": sw["sw"], "clientWidth": sw["cw"], "overflow": max(0, sw["sw"] - sw["cw"]),
            "errors": errs[:8], "failed_requests": fails[:8], "broken_images": broken[:8]}

async def main():
    serve()
    report = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(1440, 900), (768, 1024), (390, 844), (320, 700)]:
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = await ctx.new_page()
            errs, fails = [], []
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
            page.on("requestfailed", lambda r: fails.append(r.url + " " + str(r.failure)))
            await page.goto(BASE + "/index.html", wait_until="networkidle")
            await page.screenshot(path=f"{OUT}/home-{w}.png", full_page=True)
            report.append(await audit(page, f"home-{w}", errs, fails))
            await page.goto(BASE + "/products.html?c=cancer", wait_until="networkidle")
            await page.screenshot(path=f"{OUT}/cat-cancer-{w}.png", full_page=True)
            report.append(await audit(page, f"cat-cancer-{w}", errs, fails))
            # click first product
            first = page.locator(".product-row__name").first
            href = await first.get_attribute("href")
            await page.goto(BASE + "/" + href, wait_until="networkidle")
            await page.screenshot(path=f"{OUT}/product-{w}.png", full_page=True)
            report.append(await audit(page, f"product-{w}", errs, fails))
            # compare via detail peers
            await page.click("#asideCompare")
            await page.wait_for_load_state("networkidle")
            await page.screenshot(path=f"{OUT}/compare-{w}.png", full_page=True)
            report.append(await audit(page, f"compare-{w}", errs, fails))
            await page.goto(BASE + "/news.html", wait_until="networkidle")
            await page.screenshot(path=f"{OUT}/news-{w}.png", full_page=True)
            report.append(await audit(page, f"news-{w}", errs, fails))
            await ctx.close()
        await b.close()
    print(json.dumps(report, ensure_ascii=False, indent=1))

asyncio.run(main())

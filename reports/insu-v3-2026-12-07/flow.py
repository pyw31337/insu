import asyncio, functools, os, threading, json
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.async_api import async_playwright

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(root)
handler = functools.partial(SimpleHTTPRequestHandler, directory=os.getcwd())
srv = ThreadingHTTPServer(("127.0.0.1", 8771), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
OUT = "reports/insu-v3-2026-12-07"
BASE = "http://127.0.0.1:8771"

async def main():
    result = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        errs, fails = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(r.url))
        await pg.goto(BASE + "/index.html", wait_until="networkidle")
        # 1) category tile
        cat_href = await pg.locator(".cat-card").first.get_attribute("href")
        await pg.locator(".cat-card").first.click()
        await pg.wait_for_load_state("networkidle")
        result["category_url"] = pg.url
        result["category_title"] = await pg.locator(".page-head h1").inner_text()
        result["category_rows"] = await pg.locator(".product-row").count()
        await pg.screenshot(path=f"{OUT}/flow-1-category.png", full_page=False)
        # 2) first product
        name = await pg.locator(".product-row__name").first.inner_text()
        href = await pg.locator(".product-row__name").first.get_attribute("href")
        await pg.locator(".product-row__name").first.click()
        await pg.wait_for_load_state("networkidle")
        result["product_h1"] = (await pg.locator(".pd-head h1").inner_text())[:80]
        result["product_doc_buttons"] = await pg.locator(".tl-docs .doc-btn").count()
        first_doc = pg.locator(".tl-docs a.doc-btn").first
        result["first_doc_href"] = (await first_doc.get_attribute("href") or "")[:120] if await first_doc.count() else ""
        result["periods"] = await pg.locator(".tl-row").count()
        await pg.screenshot(path=f"{OUT}/flow-2-product.png", full_page=False)
        # 3) compare from detail
        await pg.locator("#asideCompare").click()
        await pg.wait_for_load_state("networkidle")
        result["compare_url"] = pg.url
        result["compare_cols"] = await pg.locator(".cmp-table thead th").count()
        result["compare_rows"] = await pg.locator(".cmp-table tbody tr").count()
        result["compare_missing"] = await pg.locator(".cmp-missing").count()
        await pg.screenshot(path=f"{OUT}/flow-3-compare.png", full_page=False)
        # remove one column
        before = await pg.locator(".cmp-table thead th").count()
        if await pg.locator("[data-remove]").count():
            await pg.locator("[data-remove]").first.click()
            await pg.wait_for_timeout(400)
            result["remove_column"] = [before, await pg.locator(".cmp-table thead th").count()]
        # 4) search overlay
        await pg.goto(BASE + "/index.html", wait_until="networkidle")
        await pg.locator("[data-search-open]").first.click()
        await pg.locator("[data-search-input]").fill("실손")
        await pg.wait_for_timeout(500)
        result["search_hits"] = await pg.locator(".search-hit").count()
        result["search_first"] = (await pg.locator(".search-hit__name").first.inner_text())[:60] if await pg.locator(".search-hit").count() else ""
        await pg.screenshot(path=f"{OUT}/flow-4-search.png", full_page=False)
        if await pg.locator(".search-hit").count():
            await pg.locator(".search-hit").first.click()
            await pg.wait_for_load_state("networkidle")
            result["search_click_url"] = pg.url
            result["search_click_h1"] = (await pg.locator(".pd-head h1").inner_text())[:60]
        # 5) terms page
        await pg.goto(BASE + "/terms.html", wait_until="networkidle")
        await pg.wait_for_timeout(500)
        result["terms_h1"] = await pg.locator("h1").first.inner_text()
        result["terms_select_visible"] = await pg.locator("select#insurer").is_visible()
        await pg.screenshot(path=f"{OUT}/flow-5-terms.png", full_page=False)
        # 6) claim page
        await pg.goto(BASE + "/claim.html", wait_until="networkidle")
        await pg.wait_for_timeout(600)
        result["claim_title"] = await pg.title()
        await pg.screenshot(path=f"{OUT}/flow-6-claim.png", full_page=False)
        result["errors"] = errs[:10]
        result["failed"] = fails[:10]
        await ctx.close()

        # mobile flows
        ctx2 = await b.new_context(viewport={"width": 390, "height": 844})
        mp = await ctx2.new_page()
        merrs = []
        mp.on("pageerror", lambda e: merrs.append(str(e)))
        await mp.goto(BASE + "/index.html", wait_until="networkidle")
        await mp.locator("[data-nav-toggle]").click()
        result["mobile_menu_open"] = await mp.locator(".mobile-menu.is-open").count()
        await mp.screenshot(path=f"{OUT}/flow-7-mobile-menu.png", full_page=False)
        await mp.goto(BASE + "/products.html?c=dental", wait_until="networkidle")
        await mp.screenshot(path=f"{OUT}/flow-8-mobile-category.png", full_page=False)
        result["mobile_category_rows"] = await mp.locator(".product-row").count()
        await mp.goto(BASE + "/product.html?k=4e864c1bc1b6be", wait_until="networkidle")
        await mp.screenshot(path=f"{OUT}/flow-9-mobile-product.png", full_page=False)
        result["mobile_errors"] = merrs[:5]
        await ctx2.close()
        await b.close()
    print(json.dumps(result, ensure_ascii=False, indent=1))

asyncio.run(main())

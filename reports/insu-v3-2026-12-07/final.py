import asyncio, functools, os, threading, json, glob
from http.server import HTTPServer, SimpleHTTPRequestHandler
from playwright.async_api import async_playwright
root=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(root)
BASE=os.environ.get("AUDIT_BASE","http://127.0.0.1:8798"); OUT="reports/insu-v3-2026-12-07"
if not os.environ.get("AUDIT_NO_SERVE"):
    h=functools.partial(SimpleHTTPRequestHandler,directory=os.getcwd())
    srv=HTTPServer(("127.0.0.1",8798),h); threading.Thread(target=srv.serve_forever,daemon=True).start()
PAGES=[("home","index.html"),("category","products.html?c=cancer"),("product","product.html?k=f982d7167797f7"),("compare","compare.html?c=cancer"),("news","news.html")]
async def main():
    result=[]
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=glob.glob("/workspace/.cache/ms-playwright/chromium_headless_shell-1217/**/chrome-headless-shell", recursive=True)[0])
        for w,hgt in [(1440,900),(768,1024),(390,844),(320,700)]:
            ctx=await b.new_context(viewport={"width":w,"height":hgt})
            pg=await ctx.new_page(); errs=[]; fails=[]
            pg.on("console",lambda m: errs.append(m.text) if m.type=="error" else None)
            pg.on("pageerror",lambda e: errs.append("PAGEERROR "+str(e)))
            pg.on("requestfailed",lambda r: fails.append(r.url))
            for name,path in PAGES:
                await pg.goto(f"{BASE}/{path}",wait_until="networkidle")
                await pg.wait_for_timeout(300)
                sw=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
                broken=await pg.evaluate("[...document.images].filter(i=>i.complete&&i.naturalWidth===0).length")
                result.append({"page":name,"w":w,"overflow":sw,"errors":errs[:5],"failed":fails[:5],"broken":broken})
                errs.clear(); fails.clear()
                await pg.screenshot(path=f"{OUT}/final-{name}-{w}.png", full_page=(name in ("home","category")))
            await ctx.close()
        await b.close()
    json.dump(result,open(f"{OUT}/audit.json","w"),ensure_ascii=False,indent=1)
    bad=[r for r in result if r["overflow"] or r["errors"] or r["broken"]]
    print("checked",len(result),"bad",len(bad))
    for r in bad[:10]: print(r)
asyncio.run(main())

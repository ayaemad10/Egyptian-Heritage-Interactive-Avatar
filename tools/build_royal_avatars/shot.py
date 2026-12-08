import sys,asyncio
from playwright.async_api import async_playwright
async def main(urls,out,w=520,h=640,visemes=None):
    async with async_playwright() as p:
        b=await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
        pg=await b.new_page(viewport={'width':w,'height':h})
        pg.on('console',lambda m:print('console:',m.text[:200]) if m.type in('error','warning') else None)
        pg.on('pageerror',lambda e:print('pageerror',e))
        await pg.goto('http://127.0.0.1:5173/harness.html')
        await pg.evaluate(f"load('{urls}')")
        await pg.wait_for_function("window.ready===true",timeout=60000)
        if visemes: await pg.evaluate(f"window.V={visemes}")
        await pg.wait_for_timeout(1500)
        await pg.screenshot(path=out,timeout=120000)
        await b.close()
a=sys.argv
asyncio.run(main(a[1],a[2],visemes=a[3] if len(a)>3 else None))

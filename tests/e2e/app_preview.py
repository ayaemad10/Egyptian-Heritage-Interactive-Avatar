"""Previews of the two edited characters through the REAL project renderer (AvatarRenderer + registry expression profile), exactly as the app frames them."""
import sys, threading, http.server, socketserver
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; DIST = ROOT / "tests/e2e/dist"; PUB = ROOT / "frontend/public"; OUT = ROOT / "tests/models"
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, p):
        p = p.split("?")[0]; return str(DIST / p.lstrip("/")) if p in ("/gaze.html", "/gaze.js") else str(PUB / p.lstrip("/"))
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    for cid in ("egyptian_craftsman", "egyptian_historian"):
        pg = b.new_page(viewport={"width": 360, "height": 450}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{port}/gaze.html?id={cid}&url=/avatars/characters/{cid}/assets/standin.glb")
        pg.wait_for_function("window.__ready === true", timeout=90000); pg.wait_for_timeout(4000)
        pg.screenshot(path=str(OUT / f"app_renderer_{cid}.png"), timeout=150000); print(cid, "errors:", errs)
        pg.close()
    b.close()

"""Render a GLB with the offline harness. usage: shot.py <glb path under frontend/public> <out.png> [view] [yaw] [morph]"""
import sys, threading, http.server, socketserver, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend/public"))
HARN = os.path.join(os.path.dirname(__file__), "dist")
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = path.split("?")[0]
        if p.startswith("/h/"): return os.path.join(HARN, p[3:])
        return os.path.join(ROOT, p.lstrip("/"))
    def log_message(self, *a): pass
def serve():
    srv = socketserver.TCPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv
def render(glb, out, view="bust", yaw="0", morph="", w=640, h=640, bg="#16264a"):
    srv = serve(); port = srv.server_address[1]
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        pg = b.new_page(viewport={"width": w, "height": h})
        errs = []; pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{port}/h/index.html?url=/{glb}&view={view}&yaw={yaw}&morph={morph}&w={w}&h={h}&bg={bg.replace('#','%23')}")
        pg.wait_for_function("document.title==='done' || document.title.startsWith('error')", timeout=60000)
        t = pg.title()
        if t != "done": print("ERR", t, errs[:3]); sys.exit(1)
        pg.screenshot(path=out); b.close()
    srv.shutdown()
if __name__ == "__main__":
    a = sys.argv; render(a[1], a[2], *(a[3:6] if len(a) > 3 else []))

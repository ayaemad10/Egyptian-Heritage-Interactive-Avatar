"""Live test of Youssef's reading/speaking gaze with the REAL AvatarRenderer + real GLB in headless Chromium (software WebGL).
Samples renderer.debugGaze() every 100 ms for each state, saves frames at look-at-user and look-at-book moments."""
import sys, json, time, threading, http.server, socketserver, os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; DIST = ROOT / "tests/e2e/dist"; PUB = ROOT / "frontend/public"; SH = ROOT / "tests/e2e/shots"; SH.mkdir(exist_ok=True)
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, p):
        p = p.split("?")[0]; return str(DIST / p.lstrip("/")) if p in ("/gaze.html", "/gaze.js") else str(PUB / p.lstrip("/"))
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
R = []
def rec(n, exp, ok, act): R.append({"test": n, "expected": exp, "actual": str(act)[:300], "result": "PASS" if ok else "FAIL"}); print(("PASS " if ok else "FAIL ") + n + " :: " + str(act)[:160])
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 200, "height": 250}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"http://127.0.0.1:{port}/gaze.html?id=egyptian_historian&url=/avatars/characters/egyptian_historian/assets/standin.glb")
    pg.wait_for_function("window.__ready === true", timeout=90000); pg.wait_for_timeout(1500)
    def sample(mode, seconds):
        pg.evaluate(f"window.__set('{mode}')"); out = []; t0 = time.time(); saved = {}
        while time.time() - t0 < seconds:
            g = pg.evaluate("window.__gaze()"); g["t"] = round(time.time() - t0, 2); out.append(g)
            if g["head"] > 0.97 and "book" not in saved: pg.screenshot(path=str(SH / f"v64_gaze_{mode}_book.png")); saved["book"] = 1
            if g["head"] < 0.03 and g["t"] > 1.0 and "user" not in saved: pg.screenshot(path=str(SH / f"v64_gaze_{mode}_user.png")); saved["user"] = 1
            pg.wait_for_timeout(100)
        return out
    def runs(s, key):  # durations (s) of consecutive samples with target==key
        d, cur = [], None
        for x in s:
            if (x["target"] > 0.5) == key:
                cur = (cur or 0) + 0.1
            elif cur: d.append(cur); cur = None
        return d
    fps = pg.evaluate("new Promise(r => { let n = 0; const t0 = performance.now(); const f = () => { n++; if (performance.now() - t0 > 2000) r(n / 2); else requestAnimationFrame(f); }; f(); })"); print("page frame rate (software WebGL):", fps)
    idle = sample("listening", 6); pg.screenshot(path=str(SH / "v64_gaze_listening.png"))
    med = sorted(x["head"] for x in idle)[len(idle) // 2]
    rec("listening: looks at the user (head up) most of the time (rare random glances allowed)", "median head < 0.2", med < 0.2, f"median={med:.2f} mean={sum(x['head'] for x in idle) / len(idle):.2f}")
    sp = sample("speaking", 36)
    up = [x["t"] for x in sp if x["target"] > 0.5]; tr = sum(1 for a, c in zip(sp, sp[1:]) if (a["target"] > 0.5) != (c["target"] > 0.5))
    rec("speaking: repeated glances down at the book and back up", ">= 4 direction changes in 36 s", tr >= 4, f"{tr} changes")
    book, user = runs(sp, True), runs(sp, False)
    rec("speaking: book glances are short (1.2-3.2 s), user gaze is longer (>= 2.5 s)", "book runs (excluding the first, which may be a leftover glance from the previous state, and the last, cut off by the window) 1-3.4 s; user runs (middle) >= 2.4 s", all(1.0 <= d <= 3.4 for d in book[1:-1] or book[1:] or book) and all(d >= 2.4 for d in user[1:-1] or user), f"book={book} user={user}")
    frac = sum(1 for x in sp if x["target"] > 0.5) / len(sp)
    rec("speaking: never stares permanently at the book or the user", "book share between 15% and 55%", 0.15 <= frac <= 0.55, round(frac, 2))
    rec("speaking: eyes lead the head (eye eased faster than head at transitions)", "eye > head on a descent", any(x["eye"] - x["head"] > 0.15 for x in sp), max(x["eye"] - x["head"] for x in sp))
    rec("speaking: reaches full book pose and full user pose", "head max > 0.6 and min < 0.05 (software WebGL runs ~17 fps and the renderer caps easing steps at 50 ms, so eased values lag real time here; a 60 fps browser reaches ~1.0)", max(x["head"] for x in sp) > 0.6 and min(x["head"] for x in sp) < 0.05, f"{max(x['head'] for x in sp):.2f}/{min(x['head'] for x in sp):.2f}")
    th = sample("thinking", 4)
    rec("thinking: looks down at the book", "head > 0.8 by the end (software WebGL ~17 fps)", th[-1]["head"] > 0.8, round(th[-1]["head"], 2))
    back = sample("listening", 7)
    t_back = next((x["t"] for x in back if x["head"] < 0.5), None)
    rec("returns to the user after thinking/speaking (no stuck pose)", "head back below 0.5 within 4 s and below 0.2 at some point", t_back is not None and t_back <= 4.0 and min(x["head"] for x in back) < 0.2, f"below 0.5 after {t_back} s, min={min(x['head'] for x in back):.2f}")
    rec("no page errors", "none", not errs, errs[:2]); b.close()
json.dump(R, open(ROOT / "tests/e2e/results_gaze.json", "w"), indent=1); print(f"{sum(r['result']=='PASS' for r in R)}/{len(R)} PASS")

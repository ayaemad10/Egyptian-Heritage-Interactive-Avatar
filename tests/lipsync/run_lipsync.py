"""Lip-sync pipeline test on REAL synthesized English speech (ffmpeg/flite, 3 different voices). Needs ffmpeg with libflite.
It exercises the real viseme model + coarticulation code (the code TalkingAvatar.speak() uses). It does NOT prove Arabic: no Arabic voice exists offline."""
import json, subprocess, sys, threading, http.server, socketserver, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; HERE = Path(__file__).parent; TMP = Path(tempfile.mkdtemp())
subprocess.run(["node", "-e", f"""const {{createRequire}}=require('module');const r=createRequire('{ROOT}/frontend/node_modules/');
r('esbuild').buildSync({{entryPoints:['{HERE}/entry.ts'],bundle:true,outfile:'{TMP}/b.js',format:'iife',target:'es2022',logLevel:'warning'}})"""], check=True)
TEXT = "Welcome. Pottery is made from river clay, shaped on a wheel, dried slowly, and then fired in a kiln. Every village has its own patterns."
for v in ("awb", "rms", "slt"):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", f"flite=text='{TEXT}':voice={v}", "-ar", "22050", "-ac", "1", str(TMP / f"{v}.wav"), "-y"], check=True)
(TMP / "index.html").write_text('<!doctype html><script src="b.js"></script>')
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=str(TMP), **k)
    def translate_path(s, p):
        p = p.split("?")[0]
        return str(ROOT / "frontend/public" / p.lstrip("/")) if p.startswith("/model/") else super().translate_path(p)
    def log_message(s, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
out = {}
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"]); p = b.new_page()
    p.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html")
    for v in ("awb", "rms", "slt"):
        out[v] = p.evaluate("([w,m]) => window.analyse(w, m)", [f"/{v}.wav", "/model/viseme-model.bin"]); print(v, json.dumps(out[v]))
    b.close()
bad = [v for v, r in out.items() if not (r["activeFraction"] > 0.25 and len(r["distinctVisemes"]) >= 4 and r["mouthAtRestAfterClip"])]
(HERE / "results.json").write_text(json.dumps({"clips": out, "note": "synthetic English speech only; Arabic NOT tested", "failed": bad}, indent=1))
print("FAIL" if bad else "PASS", bad); sys.exit(1 if bad else 0)

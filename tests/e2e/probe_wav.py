"""Lip-sync probe: pushes ANY wav through the real TalkingAvatar pipeline in Chromium (renderer mocked) and prints how the
English-trained viseme model behaves on it. Use it to compare an Arabic clip with an English one:
    python tests/e2e/probe_wav.py path/to/arabic.wav
It reports model behaviour (how much the mouth moves, which shapes, how often it changes). It does NOT measure whether
the mouth shapes are *correct* for Arabic phonemes: that needs human review in a real browser (docs/MANUAL_TEST_CHECKLIST.md)."""
import json, os, subprocess, sys, wave
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
wav = Path(sys.argv[1]).resolve(); os.environ["PROBE_WAV"] = str(wav)
sys.path.insert(0, str(ROOT / "tests" / "support"))
from load_apps import load
import http_shim
subprocess.run(["node", str(ROOT / "tests/e2e/build.mjs")], check=True)
zk = load("backend-zakera", "zakera_app", {"WATCH_DATA": "0"}); tts = load("tts-service", "tts_app", {"TTS_PROVIDERS": ""})
from registry import Registry
from fixture_provider import FixtureProvider
tts.registry = Registry([FixtureProvider()]); zk.startup()
DIST = ROOT / "tests/e2e/dist"; page = DIST / "index.html"
page.write_text('<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/entry.css"></head><body><div id="root"></div><script src="/entry.js"></script></body></html>')
web = type("W", (), {"routes": [], "middleware": []})()
http_shim.make_server(zk.app, 8000); http_shim.make_server(tts.app, 8001)
http_shim.make_server(web, 5173, static={"/": (page, "text/html"), "/entry.js": (DIST / "entry.js", "text/javascript"), "/entry.css": (DIST / "entry.css", "text/css")},
                      static_dirs={"/avatars/": ROOT / "frontend/public/avatars", "/model/": ROOT / "frontend/public/model"})
INIT = """const A = window.__a = {starts: []}; const os = AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start = function (...a) { A.starts.push({wall: performance.now(), when: a[0], ctx: this.context.currentTime, dur: this.buffer.duration}); return os.apply(this, a); };"""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"]); p = b.new_page(); p.add_init_script(INIT)
    p.goto("http://127.0.0.1:5173/"); p.wait_for_function("window.__mock && window.__mock.loads.length")
    p.fill("textarea", "ازاي بيعملوا المشبك الدمياطي؟"); p.click(".btn-send")
    p.wait_for_function("window.__a.starts.length >= 1", timeout=60000)
    st = p.evaluate("window.__a.starts[0]"); p.wait_for_timeout(st["dur"] * 1000 + 1500)
    fr = p.evaluate("window.__mock.frames"); b.close()
t0 = st["wall"] + (st["when"] - st["ctx"]) * 1000; win = [f for f in fr if t0 <= f["t"] <= t0 + st["dur"] * 1000]
act = [f for f in win if f["top"]]; tops = Counter(f["top"] for f in act)
changes = sum(1 for x, y in zip(win, win[1:]) if x["top"] != y["top"])
print(f"clip: {wav.name}  duration {st['dur']:.2f}s  frames {len(win)}")
print(f"mouth active in {100*len(act)/max(1,len(win)):.0f}% of frames; shape changes/second: {changes/st['dur']:.1f}")
print("viseme share of active frames:", {k: f"{100*v/len(act):.0f}%" for k, v in tops.most_common()} if act else "none")

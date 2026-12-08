"""Real-Chromium end-to-end test of the actual frontend code (bundled with esbuild, 3D renderer mocked).
Real: Chromium, Web Audio, the app's React code, the vendored talking-avatar library incl. the viseme neural net,
      the real GLB/model files served over HTTP, the real RAG engine and index, the real TTS handler logic.
Mocked: three.js renderer (nothing is drawn), speech recognition and speechSynthesis (injected fakes where noted),
        FastAPI (stdlib shim around the real handler functions). Run from the project root:
        python tests/e2e/run_e2e.py                                                                         """
import json, sys, time, subprocess, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "support"))
from load_apps import load  # noqa: E402
import fake_fastapi as ff   # noqa: E402
import http_shim            # noqa: E402

subprocess.run(["node", str(ROOT / "tests/e2e/build.mjs")], check=True)
zk = load("backend-zakera", "zakera_app", {"WATCH_DATA": "0", "ADMIN_TOKEN": ""})
tts = load("tts-service", "tts_app", {"TTS_PROVIDERS": "", "TTS_ENABLE_TEST_PROVIDER": "0"})
from registry import Registry              # noqa: E402
from providers.testtone import TestToneProvider  # noqa: E402
from fixture_provider import FixtureProvider      # noqa: E402
zk.startup()

DIST = ROOT / "tests/e2e/dist"
PAGE = ROOT / "tests/e2e/dist/index.html"
PAGE.write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                '<link rel="stylesheet" href="/entry.css"></head><body><div id="root"></div><script src="/entry.js"></script></body></html>')
web = type("W", (), {"routes": [], "middleware": []})()
http_shim.make_server(zk.app, 8000)
http_shim.make_server(tts.app, 8001)
http_shim.make_server(web, 5173, static={"/": (PAGE, "text/html"), "/entry.js": (DIST / "entry.js", "text/javascript"), "/entry.css": (DIST / "entry.css", "text/css")},
                      static_dirs={"/avatars/": ROOT / "frontend/public/avatars", "/model/": ROOT / "frontend/public/model"})
URL = "http://127.0.0.1:5173/"
Q_AR = "ازاي بيعملوا المشبك الدمياطي؟"

INIT = r"""
window.__cfg = %s;
const A = window.__audio = {contexts: [], gains: [], starts: [], stops: 0, active: 0, maxActive: 0, decodes: []};
const AC = window.AudioContext;
window.AudioContext = class extends AC { constructor(...a) { super(...a); A.contexts.push(this); } };
const og = BaseAudioContext.prototype.createGain;
BaseAudioContext.prototype.createGain = function () { const g = og.call(this); A.gains.push(g); return g; };
const od = BaseAudioContext.prototype.decodeAudioData;
BaseAudioContext.prototype.decodeAudioData = function (buf, ...r) {
  crypto.subtle.digest('SHA-256', buf.slice(0)).then(h => A.decodes.push([...new Uint8Array(h)].map(b => b.toString(16).padStart(2, '0')).join('')));
  return od.call(this, buf, ...r);
};
const os = AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start = function (...a) {
  A.starts.push({wall: performance.now(), when: a[0], ctxTime: this.context.currentTime, dur: this.buffer.duration});
  A.active++; A.maxActive = Math.max(A.maxActive, A.active);
  this.addEventListener('ended', () => { A.active--; });
  return os.apply(this, a);
};
const ost = AudioBufferSourceNode.prototype.stop;
AudioBufferSourceNode.prototype.stop = function (...a) { A.stops++; return ost.apply(this, a); };

window.__sr = {starts: [], stops: 0};
if (window.__cfg.nosr) { delete window.SpeechRecognition; delete window.webkitSpeechRecognition; Object.defineProperty(window, 'webkitSpeechRecognition', {value: undefined, configurable: true}); }
if (window.__cfg.sr) {
  window.SpeechRecognition = class {
    start() { window.__sr.starts.push(this.lang); const m = window.__cfg.sr; this._t = [];
      const res = (final, text) => ({resultIndex: 0, results: [{isFinal: final, length: 1, 0: {transcript: text, confidence: .9}}], length: 1});
      if (m === 'denied') this._t.push(setTimeout(() => { this.onerror && this.onerror({error: 'not-allowed'}); this.onend && this.onend(); }, 50));
      if (m === 'hold') this._t.push(setTimeout(() => this.onresult && this.onresult(res(false, 'ازاي بيع')), 80));
    }
    stop() { window.__sr.stops++; this.onresult && this.onresult({resultIndex: 0, results: [{isFinal: true, length: 1, 0: {transcript: window.__cfg.say, confidence: .9}}]}); this.onend && this.onend(); }
    abort() { (this._t || []).forEach(clearTimeout); }
  };
}
if (window.__cfg.synth) {
  let cur = null, timer = null;
  const fake = { getVoices: () => window.__cfg.synth === 'ar' ? [{lang: 'ar-EG', name: 'Fake Arabic'}] : [], addEventListener() {},
    cancel() { clearTimeout(timer); if (cur) { const u = cur; cur = null; u.onend && u.onend(); } },
    speak(u) { cur = u; window.__synthSpoken = (window.__synthSpoken || 0) + 1; setTimeout(() => u.onstart && u.onstart(), 40);
      timer = setTimeout(() => { cur = null; u.onend && u.onend(); }, 2500); } };
  window.SpeechSynthesisUtterance = class { constructor(t) { this.text = t; } };
  Object.defineProperty(window, 'speechSynthesis', {value: fake, configurable: true});
}
"""

R = []
def rec(name, expected, ok, actual, note=""):
    R.append({"test": name, "expected": expected, "actual": str(actual)[:400], "result": "PASS" if ok else "FAIL", "note": note})
    print(("PASS " if ok else "FAIL ") + name + " :: " + str(actual)[:160])

def page_for(browser, cfg=None, viewport=None):
    ctx = browser.new_context(viewport=viewport or {"width": 1280, "height": 820}, locale="en-US")
    p = ctx.new_page()
    p.errors = []
    p.on("console", lambda m: p.errors.append(m.text) if m.type == "error" else None)
    p.on("pageerror", lambda e: p.errors.append("pageerror: " + str(e)))
    p.add_init_script(INIT % json.dumps(cfg or {}))
    return ctx, p

def js(p, expr): return p.evaluate(expr)
def wait_state(p, s, t=20000): p.wait_for_selector(f'.state[data-state="{s}"]', timeout=t)
def load_page(p): p.goto(URL); p.wait_for_selector("textarea"); p.wait_for_function("window.__mock && window.__mock.loads.length >= 1", timeout=15000); p.wait_for_timeout(300)

def scenario(fn):
    try:
        fn()
    except Exception as e:  # a crashed scenario is a FAIL, never silently skipped
        rec(fn.__name__, "scenario completes", False, f"{type(e).__name__}: {e}", traceback.format_exc()[-300:])
    return fn

from playwright.sync_api import sync_playwright
pw = sync_playwright().start()
browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
print("Chromium", browser.version)

# ---------------------------------------------------------------- A. real-speech pipeline (fixture audio)
@scenario
def s_main_flow():
    tts.registry = Registry([FixtureProvider()])
    ctx, p = page_for(browser); load_page(p)
    m = js(p, "window.__mock")
    rec("load: both StrictMode mounts balanced, 1 live renderer", "created - disposed == 1", m["created"] - m["disposed"] == 1, f"created={m['created']} disposed={m['disposed']}")
    rec("load: queen.glb fetched and is a valid GLB", "a GLB >0.8 MB loaded", any("queen.glb" in l["url"] and l["bytes"] > 800000 for l in m["loads"]), m["loads"])
    foot = p.inner_text(".foot")
    rec("footer shows knowledge online + local voice", "Knowledge: online / Voice: local voice", "Knowledge: online" in foot and "local voice" in foot, foot.replace("\n", " | "))
    p.screenshot(path=str(ROOT / "tests/e2e/shots/desktop_ltr_empty.png"))

    expected = zk.app.routes and [fn for m_, pth, fn in zk.app.routes if pth == "/chat"][0](zk.ChatRequest(question=Q_AR, session_id="direct"))
    p.fill("textarea", Q_AR); p.click(".btn-send")
    p.wait_for_selector(".msg-assistant", timeout=15000)
    shown = p.inner_text(".msg-assistant .msg-text")
    rec("Arabic Q&A: displayed answer == real Zakera answer", "identical text", shown.strip() == expected["answer"].strip(), f"{len(shown)} chars vs {len(expected['answer'])}")
    n_src = p.locator(".msg-assistant details.sources li").count()
    rec("sources rendered from Zakera response", f"{len(expected['sources'])} sources", n_src == len(expected["sources"]), n_src)
    wait_state(p, "speaking")
    p.screenshot(path=str(ROOT / "tests/e2e/shots/desktop_speaking.png"))
    wait_state(p, "idle", 25000); p.wait_for_timeout(1200)
    A = js(p, "window.__audio"); wav = http_shim.WAV_LOG[-1]
    rec("exactly one audio source started for one answer", "starts == 1, maxActive == 1", len(A["starts"]) == 1 and A["maxActive"] == 1, f"starts={len(A['starts'])} maxActive={A['maxActive']}")
    rec("bytes decoded by the avatar == bytes returned by /tts", "same SHA-256", A["decodes"] == [wav["sha256"]], f"decoded={A['decodes'][:1]} served={wav['sha256'][:16]}")
    rec("audio goes through exactly one master GainNode", "1 gain node", len(A["gains"]) == 1, len(A["gains"]))
    # lip-sync stream vs playback window
    st = A["starts"][0]; start_wall = st["wall"] + (st["when"] - st["ctxTime"]) * 1000; end_wall = start_wall + st["dur"] * 1000
    fr = js(p, "window.__mock.frames")
    win = [f for f in fr if start_wall <= f["t"] <= end_wall + 300]; act = [f for f in win if f["top"]]
    tops = sorted({f["top"] for f in act})
    first = (act[0]["t"] - start_wall) if act else None; last = (end_wall - act[-1]["t"]) if act else None
    after = [f for f in fr if f["t"] > end_wall + 600]
    rec("mouth stream moves while the clip plays (English speech fixture; renderer mocked)", ">=15 active frames, >=4 distinct visemes",
        len(act) >= 15 and len(tops) >= 4, f"frames_in_window={len(win)} active={len(act)} visemes={tops}")
    rec("mouth starts near audio start and stops near its end", "first active <= 600 ms after start; last active <= 600 ms before end",
        first is not None and first <= 600 and last is not None and last <= 600, f"first_after_start_ms={first and round(first)} last_before_end_ms={last and round(last)}")
    rec("mouth returns to rest after the clip", "all frames >600 ms after end are silent", bool(after) and all(not f["top"] for f in after), f"{len(after)} frames, active={sum(1 for f in after if f['top'])}")
    rec("no console/page errors during the flow", "none", not p.errors, p.errors[:3])
    ctx.close()

@scenario
def s_overlap_stop_mute_switch_cleanup():
    tts.registry = Registry([FixtureProvider()])
    ctx, p = page_for(browser); load_page(p)
    p.fill("textarea", Q_AR); p.click(".btn-send"); wait_state(p, "speaking")
    p.wait_for_timeout(600)
    p.fill("textarea", "ايه الحرف اللي في دمياط؟"); p.click(".btn-send")      # second question while the first is speaking
    p.wait_for_function("window.__audio.starts.length >= 2", timeout=20000)
    A = js(p, "window.__audio")
    rec("new question while speaking: previous audio stopped, never overlapped", "maxActive == 1 and stop() called", A["maxActive"] == 1 and A["stops"] >= 1, f"maxActive={A['maxActive']} stops={A['stops']}")
    # mute / volume while speaking
    p.get_by_role("button", name="Mute", exact=True).click(); p.wait_for_timeout(250)
    g = js(p, "window.__audio.gains[0].gain.value")
    rec("mute drives master gain to 0", "gain ~ 0", g < 0.02, round(g, 3))
    p.get_by_role("button", name="Unmute", exact=True).click(); p.wait_for_timeout(250)
    g = js(p, "window.__audio.gains[0].gain.value")
    rec("unmute restores the volume", "gain ~ 0.9", abs(g - 0.9) < 0.03, round(g, 3))
    p.locator("input[type=range]").fill("0.3"); p.wait_for_timeout(250)
    g = js(p, "window.__audio.gains[0].gain.value")
    rec("volume slider sets the gain", "gain ~ 0.3", abs(g - 0.3) < 0.03, round(g, 3))
    # avatar switch mid-speech
    ctx_n = js(p, "window.__audio.contexts.length"); created = js(p, "window.__mock.created")
    p.click("label.pick:has(input[value=king])"); p.wait_for_function("window.__mock.loads.some(l => l.url.includes('king.glb'))", timeout=10000); p.wait_for_timeout(400)
    A = js(p, "window.__audio"); m = js(p, "window.__mock")
    rec("avatar switch loads king.glb inside the same renderer/AudioContext", "no new renderer or AudioContext", m["created"] == created and len(A["contexts"]) == ctx_n == 1, f"renderers created={m['created']} (was {created}) contexts={len(A['contexts'])}")
    rec("avatar switch stops current speech", "no active source", A["active"] == 0, A["active"])
    # replay x2 quickly, stop button
    p.locator(".replay").first.click(); p.locator(".replay").first.click(); wait_state(p, "speaking")
    A = js(p, "window.__audio")
    rec("double 'Listen' click never plays two sources at once", "maxActive == 1", A["maxActive"] == 1, A["maxActive"])
    p.get_by_role("button", name="Stop speaking", exact=True).click(); p.wait_for_timeout(500)
    A = js(p, "window.__audio"); fr = js(p, "window.__mock.frames.slice(-5)")
    rec("Stop button: idle, audio stopped, mouth at rest", "state idle, active 0, last frames silent",
        p.get_attribute(".state", "data-state") == "idle" and A["active"] == 0 and all(not f["top"] for f in fr), f"state={p.get_attribute('.state','data-state')} active={A['active']}")
    # cleanup
    p.fill("textarea", Q_AR); p.click(".btn-send"); wait_state(p, "speaking"); p.wait_for_timeout(300)
    js(p, "window.__unmount()"); p.wait_for_timeout(800)
    A = js(p, "() => ({states: window.__audio.contexts.map(c => c.state), active: window.__audio.active})"); m = js(p, "window.__mock")
    rec("unmount while speaking releases everything", "all renderers disposed, all AudioContexts closed",
        m["disposed"] == m["created"] and all(s == "closed" for s in A["states"]), f"disposed={m['disposed']}/{m['created']} contexts={A['states']}",
        "A closed AudioContext cannot play; the 'active' counter is not used because browsers do not fire 'ended' on teardown")
    rec("no console/page errors (overlap, mute, switch, stop, unmount)", "none", not p.errors, p.errors[:3])
    ctx.close()

@scenario
def s_mute_before_speaking():
    tts.registry = Registry([FixtureProvider()])
    ctx, p = page_for(browser); load_page(p)
    p.get_by_role("button", name="Mute", exact=True).click()
    p.fill("textarea", Q_AR); p.click(".btn-send"); wait_state(p, "speaking"); p.wait_for_function("window.__audio.starts.length >= 1"); p.wait_for_timeout(600)
    g = js(p, "window.__audio.gains[0].gain.value"); fr = js(p, "window.__mock.frames.filter(f => f.top).length")
    rec("muted before speaking: gain 0 but mouth still animates", "gain ~ 0, active frames > 0", g < 0.02 and fr > 0, f"gain={round(g,3)} active_frames={fr}")
    ctx.close()

# ---------------------------------------------------------------- B. fallbacks
@scenario
def s_browser_fallback():
    tts.registry = Registry([])
    ctx, p = page_for(browser, {"synth": "ar"}); load_page(p)
    p.fill("textarea", Q_AR); p.click(".btn-send"); wait_state(p, "speaking")
    note = p.inner_text(".note")
    rec("browser-voice fallback is labelled approximate", "note says mouth movement is approximate / not synchronised", "approximate" in note.lower() and "not synchronised" in note.lower(), note)
    p.wait_for_timeout(1200)
    act = js(p, "window.__mock.frames.filter(f => f.top).length"); A = js(p, "window.__audio")
    rec("fallback: no Web Audio clip is started (no real-audio claim), mouth animated approximately", "starts == 0, active frames > 0", len(A["starts"]) == 0 and act > 0, f"starts={len(A['starts'])} active_frames={act}")
    wait_state(p, "idle", 8000); p.wait_for_timeout(300)
    rec("fallback: speaks once, returns to idle", "speak() called once, idle", js(p, "window.__synthSpoken") == 1, js(p, "window.__synthSpoken"))
    ctx.close()

@scenario
def s_no_voice():
    tts.registry = Registry([])
    ctx, p = page_for(browser, {"synth": "none"}); load_page(p)
    p.fill("textarea", Q_AR); p.click(".btn-send"); p.wait_for_selector(".note", timeout=15000)
    rec("no voice anywhere: text shown, clear notice, idle", "answer visible + 'no Arabic voice' note + idle",
        p.locator(".msg-assistant").count() == 1 and "no arabic voice" in p.inner_text(".note").lower() and p.get_attribute(".state", "data-state") == "idle", p.inner_text(".note")[:90])
    ctx.close()

@scenario
def s_backend_errors():
    tts.registry = Registry([FixtureProvider()])
    ctx, p = page_for(browser); load_page(p)
    p.route("**/chat", lambda r: r.abort()); p.fill("textarea", Q_AR); p.click(".btn-send"); p.wait_for_selector(".msg-error", timeout=8000)
    rec("backend unreachable -> clear error, nothing spoken", "error text mentions port 8000; idle", "8000" in p.inner_text(".msg-error") and p.get_attribute(".state", "data-state") == "idle", p.inner_text(".msg-error"))
    p.unroute("**/chat"); p.route("**/chat", lambda r: r.fulfill(status=503, body="{}", content_type="application/json"))
    p.fill("textarea", Q_AR); p.click(".btn-send"); p.wait_for_function("document.querySelectorAll('.msg-error').length >= 2", timeout=8000)
    rec("HTTP 503 (index not ready) -> specific message", "mentions ingest.py", "ingest.py" in p.locator(".msg-error").nth(1).inner_text(), p.locator(".msg-error").nth(1).inner_text())
    p.unroute("**/chat"); p.fill("textarea", "سعر الذهب النهاردة"); p.click(".btn-send"); p.wait_for_selector(".msg-assistant", timeout=8000)
    rec("off-topic question: 'not documented' flag, no sources list", "flag shown, 0 sources", "No documented answer" in p.inner_text(".msg-flag") and p.locator("details.sources").count() == 0, p.inner_text(".msg-flag"))
    ctx.close()

# ---------------------------------------------------------------- C. microphone UI (recognizer is a FAKE)
@scenario
def s_mic_ui_with_fake_recognizer():
    tts.registry = Registry([FixtureProvider()])
    ctx, p = page_for(browser, {"sr": "hold", "say": Q_AR}); load_page(p)
    before = len([r for r in http_shim.LOG if r["path"] == "/chat"])
    p.select_option(".composer-meta select", "ar"); p.click(".btn-mic"); p.wait_for_selector(".mic-live", timeout=3000)
    p.wait_for_function("document.querySelector('.mic-live').textContent.includes('ازاي')", timeout=3000)
    rec("mic start uses ar-EG for Arabic and shows live interim text", "recognizer.lang == ar-EG; interim visible", js(p, "window.__sr.starts[0]") == "ar-EG" and "ازاي" in p.inner_text(".mic-live"), js(p, "window.__sr.starts"))
    p.click(".btn-mic"); p.wait_for_function("document.querySelector('textarea').value.length > 0", timeout=3000)
    val = p.input_value("textarea")
    rec("recognised text lands in the editable box and is NOT auto-sent", "textarea == transcript; no /chat request", val == Q_AR and len([r for r in http_shim.LOG if r["path"] == "/chat"]) == before, val)
    p.fill("textarea", val + " وايه خاماته؟"); p.click(".btn-send"); p.wait_for_selector(".msg-user", timeout=3000)
    rec("edited transcript is what gets sent", "user bubble contains the edit", "وايه خاماته" in p.inner_text(".msg-user"), p.inner_text(".msg-user"))
    ctx.close()
    ctx, p = page_for(browser, {"sr": "hold", "say": "how is it made"}); load_page(p)
    p.select_option(".composer-meta select", "en"); p.click(".btn-mic"); p.wait_for_selector(".mic-live")
    rec("mic start uses en-US for English", "recognizer.lang == en-US", js(p, "window.__sr.starts[0]") == "en-US", js(p, "window.__sr.starts"))
    ctx.close()
    ctx, p = page_for(browser, {"sr": "denied"}); load_page(p); p.click(".btn-mic"); p.wait_for_selector(".mic-error", timeout=3000)
    rec("permission denied -> specific message, typing still works", "denied message", "permission was denied" in p.inner_text(".mic-error").lower(), p.inner_text(".mic-error"))
    ctx.close()
    ctx, p = page_for(browser, {"nosr": True}); load_page(p)
    p.click(".btn-mic"); p.wait_for_selector(".mic-error", timeout=3000)
    rec("browser without speech recognition -> clear message", "unsupported message", "no speech recognition" in p.inner_text(".mic-error").lower(), p.inner_text(".mic-error"))
    ctx.close()

# ---------------------------------------------------------------- D. RTL / LTR + responsive (visual files saved)
@scenario
def s_direction_and_screens():
    tts.registry = Registry([FixtureProvider()])
    ctx, p = page_for(browser); load_page(p)
    rec("English UI is LTR", "html dir=ltr", p.get_attribute("html", "dir") == "ltr", p.get_attribute("html", "dir"))
    p.click(".top .btn-quiet"); p.wait_for_timeout(200)
    rec("Arabic UI is RTL", "html dir=rtl, lang=ar", p.get_attribute("html", "dir") == "rtl" and p.get_attribute("html", "lang") == "ar", p.get_attribute("html", "dir"))
    p.fill("textarea", Q_AR); p.click(".btn-send"); wait_state(p, "speaking"); p.wait_for_timeout(500)
    p.screenshot(path=str(ROOT / "tests/e2e/shots/desktop_rtl_answer.png"))
    ow = js(p, "document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    rec("desktop: no horizontal overflow", "scrollWidth <= clientWidth", ow, ow)
    ctx.close()
    ctx, p = page_for(browser, viewport={"width": 390, "height": 844}); load_page(p)
    p.fill("textarea", Q_AR); p.click(".btn-send"); wait_state(p, "speaking"); p.wait_for_timeout(500)
    p.screenshot(path=str(ROOT / "tests/e2e/shots/mobile_ltr_answer.png"), full_page=True)
    ow = js(p, "document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    rec("mobile 390px: no horizontal overflow", "scrollWidth <= clientWidth", ow, ow)
    ctx.close()

browser.close(); pw.stop()
out = ROOT / "tests/e2e/results.json"; out.write_text(json.dumps(R, ensure_ascii=False, indent=1))
p_ = sum(r["result"] == "PASS" for r in R); print(f"\n{p_}/{len(R)} PASS  ->  {out}")
sys.exit(0 if p_ == len(R) else 1)

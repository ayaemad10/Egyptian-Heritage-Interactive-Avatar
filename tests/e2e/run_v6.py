"""V6 end-to-end test (real Chromium, real app code, real vendored TalkingAvatar incl. viseme network, real /chat and /tts handlers).
MOCKED: the three.js renderer (mouth weights recorded, nothing drawn), FastAPI (stdlib shim), the TTS ENGINE (synthetic speech-like audio per voice,
see support/character_fixture_provider.py). NOT covered: real Arabic speech, audible output, pixels of a moving mouth. python tests/e2e/run_v6.py"""
import json, re, sys, subprocess, traceback
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "support")); sys.path.insert(0, str(ROOT / "tts-service"))
from load_apps import load; import fake_fastapi as ff; import http_shim  # noqa
subprocess.run(["node", str(ROOT / "tests/e2e/build.mjs")], check=True)
zk = load("backend-zakera", "zakera_app", {"WATCH_DATA": "0", "ADMIN_TOKEN": ""})
tts = load("tts-service", "tts_app", {"TTS_PROVIDERS": "", "TTS_ENABLE_TEST_PROVIDER": "0"})
from registry import Registry; from character_fixture_provider import CharacterFixtureProvider  # noqa
zk.startup()
DIST = ROOT / "tests/e2e/dist"; PAGE = DIST / "index.html"
PAGE.write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/entry.css"></head><body><div id="root"></div><script src="/entry.js"></script></body></html>')
URL = "http://127.0.0.1:5173/"; Q1 = "ازاي بيعملوا المشبك الدمياطي؟"; Q2 = "ايه الحرف اللي في دمياط؟"
chat = [fn for m_, pth, fn in zk.app.routes if pth == "/chat"][0]
ZK_CHAT_DIRECT = chat
ID = {"A": "egyptian_craftsman", "B": "egyptian_craftswoman", "C": "egyptian_historian"}

# capture every /tts and /chat request body the browser sends (the shim does not log bodies); wrap BEFORE the servers are created
import functools
TTS_REQ, CHAT_REQ = [], []
def wrap(app, path, store):
    for i, (m_, pth, fn) in enumerate(app.routes):
        if pth == path:
            @functools.wraps(fn)
            def w(req, _fn=fn):
                store.append(dict(getattr(req, "__dict__", {}))); return _fn(req)
            app.routes[i] = (m_, pth, w)
wrap(tts.app, "/tts", TTS_REQ); wrap(zk.app, "/chat", CHAT_REQ)
web = type("W", (), {"routes": [], "middleware": []})()
http_shim.make_server(zk.app, 8000); http_shim.make_server(tts.app, 8001)
http_shim.make_server(web, 5173, static={"/": (PAGE, "text/html"), "/entry.js": (DIST / "entry.js", "text/javascript"), "/entry.css": (DIST / "entry.css", "text/css")},
                      static_dirs={"/avatars/": ROOT / "frontend/public/avatars", "/model/": ROOT / "frontend/public/model"})

R = []
def is_subseq(a, b):
    it = iter(b); return all(any(x == y for y in it) for x in a)
def rec(name, expected, ok, actual):
    R.append({"test": name, "expected": expected, "actual": str(actual)[:400], "result": "PASS" if ok else "FAIL"}); print(("PASS " if ok else "FAIL ") + name + " :: " + str(actual)[:170])
INIT = r"""
const A = window.__audio = {starts: [], stops: 0, active: 0, maxActive: 0, overlap: 0, live: []};
const os = AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start = function (...a) { const now = this.context.currentTime, w = Math.max(a[0] || 0, now); A.live = A.live.filter(e => e.end > now); if (A.live.some(e => e.end > w + 0.005)) A.overlap++; A.live.push({end: w + this.buffer.duration, node: this}); A.starts.push({when: a[0], dur: this.buffer.duration, ctx: now, wall: performance.now()}); A.active++; A.maxActive = Math.max(A.maxActive, A.active); this.addEventListener('ended', () => { A.active--; }); return os.apply(this, a); };
const ost = AudioBufferSourceNode.prototype.stop; AudioBufferSourceNode.prototype.stop = function (...a) { A.stops++; A.live = A.live.filter(e => e.node !== this); return ost.apply(this, a); };
window.__synthCalls = 0; try { Object.defineProperty(window, 'speechSynthesis', {value: {getVoices: () => [{lang:'ar-EG',name:'x'}], addEventListener(){}, cancel(){}, speak(){ window.__synthCalls++; }}, configurable: true}); window.SpeechSynthesisUtterance = class { constructor(t){this.text=t;} }; } catch (e) {}
"""
def page_for(b, locale="en-US", viewport=None):
    ctx = b.new_context(viewport=viewport or {"width": 1280, "height": 860}, locale=locale); p = ctx.new_page(); p.errors = []
    p.on("response", lambda r: p.errors.append(f"HTTP {r.status} {r.url}") if r.status >= 400 and not r.url.endswith("/model.glb") else None); p.on("pageerror", lambda e: p.errors.append(str(e)))
    p.add_init_script(INIT); return ctx, p
js = lambda p, e: p.evaluate(e)
def load_page(p): p.goto(URL); p.wait_for_selector("textarea"); p.wait_for_function("window.__mock && window.__mock.loads.length >= 1", timeout=15000); p.wait_for_timeout(300)
def state(p, s, t=25000): p.wait_for_selector(f'.state[data-state="{s}"]', timeout=t)
def pick(p, k): p.click(f'label.speaker[data-character="{ID[k]}"]'); p.wait_for_timeout(500)
def scenario(fn):
    try: fn()
    except Exception as e: rec(fn.__name__, "scenario completes", False, f"{type(e).__name__}: {e} {traceback.format_exc()[-300:]}")
    return fn
from playwright.sync_api import sync_playwright
pw = sync_playwright().start(); br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"]); print("Chromium", br.version)
SHOTS = ROOT / "tests/e2e/shots"; SHOTS.mkdir(exist_ok=True)

@scenario
def s1_chat_first_and_selector():
    tts.registry = Registry([CharacterFixtureProvider()]); ctx, p = page_for(br); load_page(p)
    rec("opens directly into the chat (textarea + Send + mic visible)", "textarea, .btn-send, .btn-mic visible", p.is_visible("textarea") and p.is_visible(".btn-send") and p.is_visible(".btn-mic"), "ok")
    rec("no mandatory character gate", "no .gate / .cards", p.locator(".gate, .cards").count() == 0, p.locator(".gate, .cards").count())
    n = p.locator("label.speaker").count(); imgs = p.locator("label.speaker img").count()
    rec("selector inside the chat shows exactly the 3 characters with thumbnails", "3 radios, 3 images", n == 3 and imgs == 3, f"{n}/{imgs}")
    ok_img = js(p, "Promise.all([...document.querySelectorAll('label.speaker img')].map(i => i.complete && i.naturalWidth > 0 ? true : new Promise(r => { i.onload = () => r(true); i.onerror = () => r(false); })))")
    names = p.locator(".speaker-name").all_inner_texts(); titles = p.locator(".speaker-title").all_inner_texts()
    rec("English names and subtitles on the cards", "Uncle Abdelrahman / Hajja Fatma / Youssef", names == ["Uncle Abdelrahman", "Hajja Fatma", "Youssef"] and titles == ["The Traditional Egyptian Craftsman", "The Egyptian Craftswoman", "Egyptian Heritage Researcher"], f"{names} {titles}")
    hh = js(p, "[...document.querySelectorAll('label.speaker')].map(e => Math.round(e.getBoundingClientRect().height))"); ih = js(p, "[...document.querySelectorAll('label.speaker img')].map(e => e.width + 'x' + e.height)")
    rec("three cards have equal height and identical portrait size", "equal", len(set(hh)) == 1 and len(set(ih)) == 1, f"{hh} {ih}")
    p.locator(".speakers").screenshot(path=str(SHOTS / "v6_cards_en.png"))
    rec("all three thumbnails load", "naturalWidth > 0", all(ok_img), ok_img)
    rec("stop / mute / volume present", "buttons present", p.get_by_role("button", name="Mute", exact=True).count() == 1 and p.locator("input[type=range]").count() == 1, "ok")
    p.screenshot(path=str(SHOTS / "v6_chat_first_en.png"))
    for k in "ABC":
        pick(p, k); dc = p.get_attribute(".niche", "data-character")
        rec(f"select character {k} inside chat updates the avatar immediately", ID[k], dc == ID[k], dc)
    loads = [l["url"] for l in js(p, "window.__mock.loads")]
    rec("each selection loads that character's own model", "3 distinct GLBs", len({u for u in loads if "/characters/" in u}) == 3, loads)
    pick(p, "C"); p.screenshot(path=str(SHOTS / "v6_selected_researcher.png"))
    rec("no console errors", "none", not p.errors, p.errors[:3]); ctx.close()

@scenario
def s2_flow_voice_history_no_overlap():
    tts.registry = Registry([CharacterFixtureProvider()]); ctx, p = page_for(br); load_page(p)
    exp = chat(zk.ChatRequest(question=Q1, session_id="direct"))["answer"]
    pick(p, "A"); CHAT_REQ.clear(); TTS_REQ.clear()
    p.fill("textarea", Q1); p.click(".btn-send"); p.wait_for_selector(".msg-assistant"); state(p, "speaking"); p.screenshot(path=str(SHOTS / "v6_answer_craftsman.png")); state(p, "idle", 60000)
    shown = p.inner_text(".msg-assistant .msg-text")
    rec("displayed answer == Zakera's own answer (character does not alter it)", "identical", shown.strip() == exp.strip(), f"{len(shown)} vs {len(exp)}")
    rec("/chat body carries no character (answer is character-independent)", "no 'character' key", all("character" not in (r or {}) or r.get("character") is None for r in CHAT_REQ), CHAT_REQ[:1])
    v_a = {r.get("character") for r in TTS_REQ}
    rec("/tts requests name the selected character (no voice ids in the page)", "{craftsman}, voice_id null", v_a == {ID["A"]} and all(r.get("voice_id") is None for r in TTS_REQ), v_a)
    texts = [r["text"] for r in TTS_REQ]; words = lambda s: re.findall(r"\w+", s)
    spoken = [w for t in texts for w in words(t)]; shown_w = [w for w in words(re.sub(r"\[\s*\d+\s*\]", "", shown))]
    rec("every chunk requested exactly once; spoken words are a subset of the displayed words (nothing repeated or invented, citation labels dropped). Playback order is by chunk index; /tts arrival order is not asserted because up to 3 chunks are synthesised concurrently", "no duplicate chunk, no extra words, >= 97% covered", len(set(texts)) == len(texts) and not (Counter(spoken) - Counter(shown_w)) and len(spoken) >= 0.97 * len(shown_w), f"chunks={len(texts)} spoken={len(spoken)} shown={len(shown_w)}")
    A = js(p, "window.__audio"); st = A["starts"]
    gaps = [round((st[i]["when"] - (st[i-1]["when"] + st[i-1]["dur"])) * 1000, 1) for i in range(1, len(st))]
    rec("audio chunks are scheduled gapless on the audio clock", "each chunk starts <= 20 ms after the previous ends; zero audible overlaps", len(st) == len(texts) and all(-1 <= g <= 20 for g in gaps) and A["overlap"] == 0, f"chunks={len(st)} gaps_ms={gaps} audible_overlaps={A['overlap']}")
    p.wait_for_timeout(1500); fr = js(p, "window.__mock.frames"); tail = [f for f in fr if f["t"] > st[-1]["wall"] + (st[-1]["when"] - st[-1]["ctx"] + st[-1]["dur"]) * 1000 + 700]
    act = [f for f in fr if f["top"]]
    rec("mouth moves during playback and is neutral after the last chunk", "active frames > 0; all frames 700 ms after the end silent", len(act) > 20 and bool(tail) and all(not f["top"] for f in tail), f"active={len(act)} tail={len(tail)} tail_active={sum(1 for f in tail if f['top'])}")
    # character B for the next question: other voice, same history/session
    pick(p, "B"); TTS_REQ.clear(); CHAT_REQ.clear(); hdr_before = len(http_shim.WAV_LOG)
    p.fill("textarea", Q2); p.click(".btn-send"); state(p, "speaking"); state(p, "idle", 60000)
    rec("changing character changes the requested voice profile", "all /tts for B name craftswoman", {r.get("character") for r in TTS_REQ} == {ID["B"]}, {r.get("character") for r in TTS_REQ})
    rec("history kept after switching (2 questions + 2 answers)", "2 user, 2 assistant", p.locator(".msg-user").count() == 2 and p.locator(".msg-assistant").count() == 2, f"{p.locator('.msg-user').count()}/{p.locator('.msg-assistant').count()}")
    rec("same RAG session id across the character change", "one session id", len({r.get("session_id") for r in CHAT_REQ}) == 1, CHAT_REQ[:1])
    rec("no browser speechSynthesis used", "0 calls", js(p, "window.__synthCalls") == 0, js(p, "window.__synthCalls"))
    rec("no console errors", "none", not p.errors, p.errors[:3]); ctx.close()

@scenario
def s3_stop_switch_replay_stale():
    tts.registry = Registry([CharacterFixtureProvider()]); ctx, p = page_for(br); load_page(p); pick(p, "A")
    p.fill("textarea", Q1); p.click(".btn-send"); state(p, "speaking"); p.wait_for_timeout(700)
    n0 = len(js(p, "window.__audio.starts")); p.get_by_role("button", name="Stop speaking", exact=True).click(); p.wait_for_timeout(1500)
    A = js(p, "window.__audio"); fr = js(p, "window.__mock.frames.slice(-6)")
    rec("Stop: idle, no active source, no later chunk plays, mouth neutral", "idle, active 0, starts unchanged, last frames silent", p.get_attribute(".state", "data-state") == "idle" and A["active"] == 0 and len(A["starts"]) == n0 and all(not f["top"] for f in fr), f"active={A['active']} starts={len(A['starts'])}/{n0}")
    p.locator(".replay").first.click(); state(p, "speaking"); p.wait_for_timeout(500); p.locator(".replay").first.click(); p.wait_for_timeout(700)
    A = js(p, "window.__audio"); rec("double replay never overlaps audibly", "0 audible overlaps", A["overlap"] == 0, A["overlap"])
    state(p, "speaking", 30000); n1 = len(js(p, "window.__audio.starts")); T0 = len(TTS_REQ)
    pick(p, "C"); n1 = len(js(p, "window.__audio.starts")); p.wait_for_timeout(2500); A = js(p, "window.__audio")
    rec("switching character mid-speech stops audio and no stale chunk of the old voice plays afterwards", "active 0, no new starts after the switch", A["active"] == 0 and len(A["starts"]) == n1, f"active={A['active']} starts={len(A['starts'])}/{n1}")
    TTS_REQ.clear(); p.locator(".replay").first.click(); state(p, "speaking"); state(p, "idle", 60000)
    rec("replay after the switch uses the NEW character's voice", "craftsman -> historian", {r.get("character") for r in TTS_REQ} == {ID["C"]}, {r.get("character") for r in TTS_REQ})
    ctx.close()

@scenario
def s4_voice_failure_is_honest():
    tts.registry = Registry([]); ctx, p = page_for(br); load_page(p)
    p.fill("textarea", Q1); p.click(".btn-send"); p.wait_for_selector(".msg-assistant"); p.wait_for_selector(".note-error", timeout=20000); p.wait_for_timeout(800)
    fr = js(p, "window.__mock.frames"); A = js(p, "window.__audio")
    rec("TTS down: answer text shown, failure announced, Retry voice offered", "msg + .note-error + retry button", p.locator(".msg-assistant .msg-text").count() == 1 and p.locator(".note-error button").count() == 1, p.inner_text(".note-error"))
    rec("TTS down: NO approximate mouth animation, NO browser voice, no audio clip", "0 active frames, 0 synth calls, 0 clips", not any(f["top"] for f in fr) and js(p, "window.__synthCalls") == 0 and not A["starts"], f"active={sum(1 for f in fr if f['top'])} synth={js(p, 'window.__synthCalls')}")
    tts.registry = Registry([CharacterFixtureProvider()]); js(p, "localStorage.clear()")
    p.reload(); p.wait_for_selector("textarea"); ctx.close()
    ctx, p = page_for(br); load_page(p); tts.registry = Registry([]); p.fill("textarea", Q1); p.click(".btn-send"); p.wait_for_selector(".note-error", timeout=20000)
    tts.registry = Registry([CharacterFixtureProvider()]); p.wait_for_timeout(16000)   # the page caches the voice list for 15 s
    p.locator(".note-error button").click(); state(p, "speaking", 30000)
    rec("Retry voice speaks the same answer once the service is back", "state speaking", True, "speaking"); ctx.close()

@scenario
def s5_rtl_ltr_persistence_mobile():
    tts.registry = Registry([CharacterFixtureProvider()])
    ctx, p = page_for(br, "ar-EG"); load_page(p)
    d = js(p, "[document.documentElement.dir, document.documentElement.lang]"); rec("Arabic UI is RTL", "rtl/ar", d == ["rtl", "ar"], d); p.screenshot(path=str(SHOTS / "v6_chat_first_ar_rtl.png"))
    names = p.locator(".speaker-name").all_inner_texts(); titles = p.locator(".speaker-title").all_inner_texts()
    rec("Arabic names and subtitles on the cards", "عم عبد الرحمن / الحاجة فاطمة / يوسف", names == ["عم عبد الرحمن", "الحاجة فاطمة", "يوسف"] and titles == ["الحرفي المصري الأصيل", "الحرفية المصرية", "الباحث الجامعي في التراث المصري"], f"{names} {titles}")
    pick(p, "A"); p.locator(".speakers").screenshot(path=str(SHOTS / "v6_cards_ar_selected_A.png")); p.screenshot(path=str(SHOTS / "v6_chat_first_ar_rtl.png"))
    pick(p, "C"); p.reload(); p.wait_for_selector("textarea"); p.wait_for_function("window.__mock && window.__mock.loads.length >= 1"); p.wait_for_timeout(500)
    rec("saved character survives a reload (no selection screen)", ID["C"], p.get_attribute(".niche", "data-character") == ID["C"], p.get_attribute(".niche", "data-character"))
    p.click(".top-actions button:has-text('English')"); d = js(p, "document.documentElement.dir"); rec("English UI is LTR", "ltr", d == "ltr", d); ctx.close()
    ctx, p = page_for(br, "en-US", {"width": 390, "height": 800}); load_page(p)
    ov = js(p, "document.documentElement.scrollWidth <= window.innerWidth + 2"); rec("mobile: no horizontal overflow, chat + selector reachable", "true", ov and p.locator("label.speaker").count() == 3, ov)
    p.screenshot(path=str(SHOTS / "v6_chat_first_mobile.png"), full_page=True); ctx.close()

json.dump(R, open(ROOT / "tests/e2e/results_v6.json", "w"), ensure_ascii=False, indent=1)
print(f"\n{sum(r['result']=='PASS' for r in R)}/{len(R)} PASS"); br.close(); pw.stop(); sys.exit(0 if all(r["result"] == "PASS" for r in R) else 1)

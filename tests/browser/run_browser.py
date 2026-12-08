"""Real-stack browser test: uvicorn (RAG, LLM=none) + uvicorn (TTS, TEST-TONE provider) + the built frontend (vite preview) + real Chromium/WebGL.
Run from the project root:  python tests/browser/run_browser.py      (needs: npm run build, pip install playwright fastapi uvicorn ...)
NOT covered, and said so in results.json: real Arabic/English speech audio (needs a TTS engine + network), a real microphone, a real LLM."""
import json, os, re, signal, socket, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent
FRONT = ROOT / "frontend"
Q_AR = "احكيلي عن صناعة الفخار في مصر"
Q_EN = "How is Damietta lattice work made?"
RESULTS = []


def rec(name, ok, detail=""):
    RESULTS.append({"test": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))


def wait_port(port, timeout=40):
    t = time.time()
    while time.time() - t < timeout:
        with socket.socket() as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.3)
    raise RuntimeError(f"port {port} did not open")


procs = []
def spawn(cmd, cwd, env=None):
    p = subprocess.Popen(cmd, cwd=cwd, env={**os.environ, **(env or {})}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    procs.append(p); return p


def main():
    spawn([sys.executable, "-m", "uvicorn", "app:app", "--port", "8000"], ROOT / "backend-zakera", {"LLM_PROVIDER": "none", "WATCH_DATA": "0", "ADMIN_TOKEN": ""})
    spawn([sys.executable, "-m", "uvicorn", "app:app", "--port", "8001"], ROOT / "tts-service", {"TTS_PROVIDERS": "", "TTS_ENABLE_TEST_PROVIDER": "1"})
    spawn(["npx", "vite", "preview", "--host", "127.0.0.1", "--port", "5173", "--strictPort"], FRONT)
    for port in (8000, 8001, 5173): wait_port(port)
    h = json.load(urllib.request.urlopen("http://127.0.0.1:8000/health")); rec("backend: real index loaded", h["status"] == "ok" and h["chunks"] == 540, h)
    h = json.load(urllib.request.urlopen("http://127.0.0.1:8001/health")); rec("tts: service up with the TEST-TONE provider only (not speech)", [p["id"] for p in h["providers"]] == ["testtone"], h["providers"])

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--mute-audio", "--autoplay-policy=no-user-gesture-required"])
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        p = ctx.new_page()
        errors, tts_reqs, chat_reqs = [], [], []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text and "Failed to load resource" not in m.text else None)
        def on_req(r):
            if r.url.endswith("/tts") and r.method == "POST": tts_reqs.append(json.loads(r.post_data))
            if r.url.endswith("/chat") and r.method == "POST": chat_reqs.append(json.loads(r.post_data))
        p.on("request", on_req)
        if ONLY_MOBILE:
            RESP(ctx, b)
            return
        p.goto("http://127.0.0.1:5173/"); p.wait_for_selector(".card")

        # ---- gate
        names = p.locator(".card-name").all_inner_texts()
        rec("gate: exactly three character cards (EN names)", names == ["The Egyptian Craftsman", "The Egyptian Craftswoman", "The Egyptian Historian"], names)
        ids = p.locator(".card").evaluate_all("els => els.map(e => e.dataset.character)")
        rec("gate: character ids", ids == ["egyptian_craftsman", "egyptian_craftswoman", "egyptian_historian"], ids)
        p.wait_for_selector(".badge")
        badges = p.locator(".badge").all_inner_texts()
        rec("gate: models not delivered -> every card says 'stand-in' (no false 'original')", len(badges) == 3 and all("stand-in" in x.lower() for x in badges), badges)
        rec("gate: each card has portrait, arabic alt name, specialty, personality, voice line, select button",
            all(p.locator(f".card:nth-child({i}) {s}").count() >= 1 for i in (1, 2, 3) for s in (".card-img", ".card-alt", ".card-facts", ".card-btn")), "")
        rec("gate: no Pharaoh / Queen anywhere", "Pharaoh" not in p.inner_text("body") and "Queen" not in p.inner_text("body") and "الفرعون" not in p.inner_text("body"), "")
        p.screenshot(path=str(OUT / "shots/desktop_gate_en.png"))
        p.click(".top-actions .btn-quiet:last-child")     # toggle UI language
        p.wait_for_function("document.documentElement.dir === 'rtl'")
        names_ar = p.locator(".card-name").all_inner_texts()
        rec("gate: Arabic UI is RTL with the Arabic names", names_ar == ["عم الحرفي", "الحرفية المصرية", "الباحث المصري"], names_ar)
        p.screenshot(path=str(OUT / "shots/desktop_gate_ar.png"))
        p.click(".top-actions .btn-quiet:last-child"); p.wait_for_function("document.documentElement.dir === 'ltr'")

        # ---- select the craftsman
        p.click(".card:nth-child(1) .card-btn"); p.wait_for_selector(".niche[data-character='egyptian_craftsman']")
        p.wait_for_selector(".niche-glass canvas", timeout=60000)
        p.wait_for_function("!document.querySelector('.niche-note')", timeout=60000)
        rec("stage: craftsman selected, one WebGL canvas, stand-in warning visible", p.locator("canvas").count() == 1 and p.locator(".niche-standin").count() == 1, p.locator("canvas").count())
        p.screenshot(path=str(OUT / "shots/desktop_stage_craftsman.png"))

        # ---- Arabic question
        p.fill("textarea", Q_AR); p.click(".composer .btn-send")
        p.wait_for_selector(".msg-assistant", timeout=30000)
        txt = p.inner_text(".msg-assistant .msg-text")
        rec("chat: Arabic answer from the real index", len(txt) > 50 and "الفخار" in txt, txt[:80])
        src = p.locator("details.sources").count()
        rec("chat: sources attached to the answer", src == 1, src)
        p.click("details.sources > summary")
        rec("sources: expandable, shows title/publisher/date", p.locator(".src-meta dt").count() >= 1, p.inner_text("details.sources")[:160])
        rec("chat: answer presented by the selected character", "The Egyptian Craftsman" in p.inner_text(".msg-by"), p.inner_text(".msg-by"))
        p.wait_for_function("document.querySelector('.state').dataset.state === 'idle'", timeout=60000)
        rec("tts: request carries character + language, no provider voice id from the page", bool(tts_reqs) and tts_reqs[0].get("character") == "egyptian_craftsman" and tts_reqs[0].get("language") == "ar" and tts_reqs[0].get("voice_id") is None, tts_reqs[:1])
        rec("chat: request carries character + language policy", chat_reqs[0].get("character") == "egyptian_craftsman" and chat_reqs[0].get("language") == "auto", chat_reqs[0])
        store = json.loads(p.evaluate("localStorage.getItem('zakera.conversations.v2')"))
        conv_id = store["activeId"]; conv = store["list"][0]
        rec("history: conversation persisted (title from first question, 2 messages, sources kept)", conv["title"].startswith("احكيلي") and len(conv["messages"]) == 2 and len(conv["messages"][1]["sources"]) >= 1, conv["title"])

        # ---- switch character: same conversation
        n_chat = len(chat_reqs); n_msg = p.locator(".msg-user, .msg-assistant").count()
        p.click(".pick:has(input[value='egyptian_historian'])"); p.wait_for_selector(".niche[data-character='egyptian_historian']")
        p.wait_for_function("!document.querySelector('.niche-note')", timeout=60000)
        store2 = json.loads(p.evaluate("localStorage.getItem('zakera.conversations.v2')"))
        rec("switch: same conversation id, messages preserved, none duplicated, no new /chat call",
            store2["activeId"] == conv_id and len(store2["list"]) == 1 and len(store2["list"][0]["messages"]) == 2 and p.locator(".msg-user, .msg-assistant").count() == n_msg == 2 and len(chat_reqs) == n_chat, "")
        rec("switch: still a single WebGL canvas (one renderer, old model disposed by the engine)", p.locator("canvas").count() == 1, p.locator("canvas").count())
        rec("switch: state is idle (previous audio stopped)", p.get_attribute(".state", "data-state") == "idle", "")
        p.screenshot(path=str(OUT / "shots/desktop_stage_historian.png"))

        # ---- English question to the historian
        p.fill("textarea", Q_EN); p.click(".composer .btn-send")
        p.wait_for_function("document.querySelectorAll('.msg-assistant').length === 2", timeout=30000)
        last = p.locator(".msg-assistant").nth(1)
        rec("english: no LLM configured -> honest limitation in English, no sources, nothing invented",
            "No language model is configured" in last.inner_text() and last.locator("details.sources").count() == 0 and chat_reqs[-1]["character"] == "egyptian_historian", last.inner_text()[:100])
        rec("english: flagged as a limitation (not 'documented')", "not available in this language" in last.locator(".msg-flag").inner_text(), "")
        p.wait_for_function("document.querySelector('.state').dataset.state === 'idle'", timeout=60000)
        rec("english: TTS asked for the English voice of the historian", any(r.get("language") == "en" and r.get("character") == "egyptian_historian" for r in tts_reqs), tts_reqs[-1:])

        # ---- answer language selector is independent of UI language and character
        p.select_option(".composer-meta select >> nth=1", "ar")
        p.fill("textarea", "ما هي الحرف الموجودة في دمياط؟"); p.click(".composer .btn-send")
        p.wait_for_function("document.querySelectorAll('.msg-assistant').length === 3", timeout=30000)
        rec("language: explicit answer language is sent and UI language/conversation are unchanged", chat_reqs[-1]["language"] == "ar" and json.loads(p.evaluate("localStorage.getItem('zakera.conversations.v2')"))["activeId"] == conv_id, chat_reqs[-1])
        p.wait_for_function("document.querySelector('.state').dataset.state === 'idle'", timeout=60000)

        # ---- reload restores
        p.reload(); p.wait_for_selector(".card"); p.click(".card:nth-child(2) .card-btn"); p.wait_for_selector(".msg-user")
        rec("reload: conversation restored with all messages (6) after choosing another character", p.locator(".msg-user, .msg-assistant").count() == 6, p.locator(".msg-user, .msg-assistant").count())

        # ---- new conversation / restore previous
        p.click(".history summary"); p.click(".history .btn-quiet >> nth=0")
        p.wait_for_function("document.querySelectorAll('.msg-user').length === 0")
        rec("history: new conversation starts empty; previous one stays in the list", p.locator(".history li").count() == 2, p.locator(".history li").count())
        p.click(".history li:not(.is-active) .hist-open"); p.wait_for_function("document.querySelectorAll('.msg-user').length === 3")
        rec("history: previous conversation can be restored", p.locator(".msg-user").count() == 3, "")

        # ---- TTS failure keeps text chat working; backend failure -> retry without duplicating
        p.route("**/tts", lambda r: r.abort())
        p.fill("textarea", "ايه خامات الفخار؟"); p.click(".composer .btn-send")
        p.wait_for_function("document.querySelectorAll('.msg-assistant').length === 4", timeout=30000)
        p.wait_for_function("document.querySelector('.note') !== null", timeout=30000)
        rec("tts down: the answer is still shown as text and an honest note appears (no silent substitute)", "text" in p.inner_text(".note").lower(), p.inner_text(".note"))
        p.unroute("**/tts")
        p.route("**/chat", lambda r: r.abort())
        before_users = p.locator(".msg-user").count()
        p.fill("textarea", "سؤال بعد انقطاع"); p.click(".composer .btn-send")
        p.wait_for_selector(".msg-error", timeout=30000)
        rec("backend down: error message with a retry button", p.locator(".msg-error button").count() == 1, p.inner_text(".msg-error"))
        p.unroute("**/chat")
        p.click(".msg-error button"); p.wait_for_function("document.querySelectorAll('.msg-error').length === 0", timeout=30000)
        p.wait_for_function("document.querySelectorAll('.msg-assistant').length === 5", timeout=30000)
        rec("retry: question is not duplicated", p.locator(".msg-user").count() == before_users + 1, p.locator(".msg-user").count())

        # ---- unsafe source url never becomes a link
        conv = json.loads(p.evaluate("localStorage.getItem('zakera.conversations.v2')"))
        rec("security: no javascript: links in the DOM", p.locator("a[href^='javascript:']").count() == 0, "")
        p.wait_for_function("document.querySelector('.state').dataset.state === 'idle'", timeout=60000)

        # ---- corrupted storage does not break the app
        p.evaluate("localStorage.setItem('zakera.conversations.v2', '{broken')"); p.reload(); p.wait_for_selector(".card")
        p.click(".card:nth-child(3) .card-btn"); p.wait_for_selector(".niche[data-character='egyptian_historian']")
        rec("storage: corrupted LocalStorage -> app starts with a fresh conversation", p.locator(".msg-user").count() == 0 and p.locator(".log .empty").count() == 1, "")

        # ---- console
        real_errors = [e for e in errors if "THREE.Clock" not in e and "GPU stall" not in e and "WebGL" not in e]
        rec("console: no page errors", not real_errors, real_errors[:3])

        RESP(ctx, b)


def RESP(ctx, b):
    if True:
        for label, (w, hh) in ({"mobile": (390, 844)} if ONLY_MOBILE else {"desktop": (1280, 900), "tablet": (820, 1180), "mobile": (390, 844)}).items():
            q = ctx.new_page(); q.set_viewport_size({"width": w, "height": hh}); q.goto("http://127.0.0.1:5173/"); q.wait_for_selector(".card")
            ov = q.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            rec(f"responsive/{label}: gate has no horizontal overflow", ov <= 1, ov)
            q.screenshot(path=str(OUT / f"shots/{label}_gate.png"), full_page=True)
            q.click(".card:nth-child(3) .card-btn"); q.wait_for_selector(".niche-glass canvas", timeout=60000)
            q.wait_for_function("!document.querySelector('.niche-note')", timeout=60000)
            q.fill("textarea", Q_AR); q.click(".composer .btn-send"); q.wait_for_selector(".msg-assistant", timeout=30000)
            ov = q.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            vis = q.locator(".composer textarea").is_visible() and q.locator(".btn-mic").is_visible()
            rec(f"responsive/{label}: stage + chat + composer + mic usable, no horizontal overflow", ov <= 1 and vis, (ov, vis))
            q.wait_for_function("document.querySelector('.state').dataset.state === 'idle'", timeout=60000)
            q.screenshot(path=str(OUT / f"shots/{label}_stage.png"), timeout=90000)
            q.close()
        b.close()


def run(only_mobile=False):
    global ONLY_MOBILE
    ONLY_MOBILE = only_mobile
    try:
        main()
    finally:
        finish()


def finish():
    for pr in procs:
        try: os.killpg(pr.pid, signal.SIGTERM)
        except Exception: pass
    (OUT / ("results_mobile.json" if ONLY_MOBILE else "results.json")).write_text(json.dumps({"results": RESULTS, "not_covered": ["real speech audio (Arabic/English)", "real microphone", "real LLM", "original character GLBs"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [r for r in RESULTS if r["result"] == "FAIL"]
    print(f"\n{len(RESULTS) - len(bad)}/{len(RESULTS)} passed")
    return 1 if bad else 0


ONLY_MOBILE = False
if __name__ == "__main__":
    sys.exit(run("--mobile" in sys.argv))

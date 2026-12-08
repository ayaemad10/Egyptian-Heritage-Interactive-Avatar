import test from "node:test";
import assert from "node:assert/strict";
import { LocalTtsProvider, TtsError, getLastSynthesis, linkSignal, resetSynthesisReport, sniffAudio } from "./tts.ts";

const MP3 = new Uint8Array([0x49, 0x44, 0x33, 0x03, ...new Array(600).fill(0)]);
const AR = "مرحبا بك، أنا ذكرة، مساعدتك الذكية.";
const realFetch = globalThis.fetch;
type Handler = (url: string, init: RequestInit) => Promise<Response> | Response;
function mock(h: Handler) { globalThis.fetch = ((u: string, i: RequestInit) => Promise.resolve(h(String(u), i ?? {}))) as typeof fetch; }
function reset() { globalThis.fetch = realFetch; resetSynthesisReport(); }
const audioRes = (headers: Record<string, string> = {}) => new Response(MP3, { status: 200, headers: { "Content-Type": "audio/mpeg", ...headers } });
const jsonRes = (status: number, detail: unknown) => new Response(JSON.stringify({ detail }), { status, headers: { "Content-Type": "application/json" } });

test("sniffAudio recognises WAV, MP3 (ID3 and frame sync) and rejects other bytes", () => {
  assert.equal(sniffAudio(new Uint8Array([0x52, 0x49, 0x46, 0x46])), "wav");
  assert.equal(sniffAudio(new Uint8Array([0x49, 0x44, 0x33, 3])), "mp3");
  assert.equal(sniffAudio(new Uint8Array([0xff, 0xfb, 0x90, 0])), "mp3");
  assert.equal(sniffAudio(new Uint8Array([0x3c, 0x68, 0x74, 0x6d])), null);
});

test("Arabic text is sent as UTF-8 JSON with an explicit charset, unchanged", async () => {
  let seen: { headers: Record<string, string>; body: string } | null = null;
  mock((_u, init) => { seen = { headers: init.headers as Record<string, string>, body: init.body as string }; return audioRes(); });
  try {
    await new LocalTtsProvider().synthesize(AR, "ar", "edge:ar-EG-SalmaNeural", "female");
    assert.match(seen!.headers["Content-Type"], /^application\/json; charset=utf-8$/);
    assert.equal(JSON.parse(seen!.body).text, AR);                    // real Unicode, no '?', not URL-encoded
    assert.ok(!seen!.body.includes("?"));
    assert.equal(new TextDecoder().decode(new TextEncoder().encode(seen!.body)), seen!.body); // survives a UTF-8 round trip
    assert.deepEqual(JSON.parse(seen!.body), { text: AR, language: "ar", voice_id: "edge:ar-EG-SalmaNeural", gender: "female" });
  } finally { reset(); }
});

test("success returns the audio and records which voice REALLY spoke (fallback is visible)", async () => {
  mock(() => audioRes({ "X-TTS-Voice": "edge:ar-SA-ZariyahNeural", "X-TTS-Provider": "edge", "X-TTS-Locale": "ar_SA", "X-TTS-Fallback": "1", "X-TTS-Failed-Attempts": "1" }));
  try {
    const blob = await new LocalTtsProvider().synthesize(AR, "ar", "edge:ar-EG-SalmaNeural", "female");
    assert.equal(blob.size, MP3.length);
    const r = getLastSynthesis()!;
    assert.equal(r.ok, true); assert.equal(r.requestedVoice, "edge:ar-EG-SalmaNeural"); assert.equal(r.actualVoice, "edge:ar-SA-ZariyahNeural");
    assert.equal(r.fallback, true); assert.equal(r.failedAttempts, 1); assert.equal(r.chars, AR.length);
    assert.ok(!JSON.stringify(r).includes("مرحبا"));                  // the spoken text is never stored
  } finally { reset(); }
});

test("service error JSON becomes a TtsError with code, category and attempts; the failure is reported", async () => {
  const attempts = [{ voice: "edge:ar-EG-SalmaNeural", provider: "edge", category: "empty_audio", message: "x" }];
  mock(() => jsonRes(502, { code: "synthesis_failed", message: "all 1 candidate voice(s) failed", category: "empty_audio", attempts }));
  try {
    await assert.rejects(() => new LocalTtsProvider().synthesize(AR, "ar", undefined, undefined), (e: unknown) => {
      assert.ok(e instanceof TtsError); assert.equal(e.code, "synthesis_failed"); assert.equal(e.category, "empty_audio");
      assert.equal(e.status, 502); assert.equal(e.attempts?.length, 1); return true;
    });
    const r = getLastSynthesis()!; assert.equal(r.ok, false); assert.equal(r.errorCode, "synthesis_failed");
  } finally { reset(); }
});

test("an empty audio file is an error, not silent success", async () => {
  mock(() => new Response(new Uint8Array(10), { status: 200, headers: { "Content-Type": "audio/mpeg" } }));
  try { await assert.rejects(() => new LocalTtsProvider().synthesize(AR, "ar", undefined, undefined), (e: unknown) => (e as TtsError).code === "empty_audio"); assert.equal(getLastSynthesis()!.ok, false); }
  finally { reset(); }
});

test("non-audio bytes are rejected as bad_audio", async () => {
  mock(() => new Response(new TextEncoder().encode("<html>" + "x".repeat(300)), { status: 200, headers: { "Content-Type": "audio/mpeg" } }));
  try { await assert.rejects(() => new LocalTtsProvider().synthesize(AR, "ar", undefined, undefined), (e: unknown) => (e as TtsError).code === "bad_audio"); }
  finally { reset(); }
});

test("network failure -> 'unreachable', and the voice cache is dropped so the next check is real", async () => {
  const p = new LocalTtsProvider();
  mock((u) => (u.endsWith("/voices") ? new Response(JSON.stringify([{ id: "edge:ar-EG-SalmaNeural", name: "x", language: "ar", provider: "edge" }]), { status: 200 }) : (() => { throw new TypeError("fetch failed"); })()));
  try {
    assert.equal(await p.state("ar"), "ready");
    await assert.rejects(() => p.synthesize(AR, "ar", undefined, undefined), (e: unknown) => (e as TtsError).code === "unreachable");
    globalThis.fetch = (() => Promise.reject(new TypeError("down"))) as typeof fetch;
    assert.equal(await p.state("ar"), "unavailable");                 // not the stale cached "ready"
  } finally { reset(); }
});

test("cancelling a request rejects with AbortError and is NOT reported as a failure", async () => {
  globalThis.fetch = ((_u: string, init: RequestInit) => new Promise((_res, rej) => {
    init.signal!.addEventListener("abort", () => rej(new DOMException("aborted", "AbortError")), { once: true });
  })) as typeof fetch;
  try {
    const ctrl = new AbortController();
    const pending = new LocalTtsProvider().synthesize(AR, "ar", undefined, undefined, ctrl.signal);
    ctrl.abort();
    await assert.rejects(pending, (e: unknown) => (e as Error).name === "AbortError");
    assert.equal(getLastSynthesis(), null);
  } finally { reset(); }
});

test("a hung request times out instead of leaving the UI loading forever", async () => {
  globalThis.fetch = ((_u: string, init: RequestInit) => new Promise((_res, rej) => {
    init.signal!.addEventListener("abort", () => rej(new DOMException("aborted", "AbortError")), { once: true });
  })) as typeof fetch;
  try {
    await assert.rejects(() => new LocalTtsProvider(40).synthesize(AR, "ar", undefined, undefined), (e: unknown) => (e as TtsError).code === "client_timeout" && (e as TtsError).category === "timeout");
    assert.equal(getLastSynthesis()!.ok, false);
  } finally { reset(); }
});

test("linkSignal follows the parent and its timer is disposable", () => {
  const parent = new AbortController(); const l = linkSignal(parent.signal, 10_000);
  assert.equal(l.signal.aborted, false); parent.abort(); assert.equal(l.signal.aborted, true); l.dispose();
});

test("voice availability is reported accurately: listed voices are 'ready' but never claimed as tested", async () => {
  const voices = [{ id: "edge:ar-EG-SalmaNeural", name: "ar-EG-SalmaNeural", language: "ar", provider: "edge", synthesis: "untested" }];
  mock(() => new Response(JSON.stringify(voices), { status: 200 }));
  try {
    const p = new LocalTtsProvider();
    assert.equal(await p.state("ar"), "ready"); assert.equal(await p.state("en"), "no_voice");
    assert.equal((await p.voices())[0].synthesis, "untested");
  } finally { reset(); }
  mock(() => new Response("nope", { status: 500 }));
  try { assert.equal(await new LocalTtsProvider().state("ar"), "unavailable"); } finally { reset(); }
});

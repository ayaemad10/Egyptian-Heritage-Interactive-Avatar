import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { safeHref } from "./safeUrl.ts";
import { askZakera } from "./zakeraApi.ts";
import { LocalTtsProvider } from "./tts.ts";

const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });
const capture = (resp: unknown) => { const seen: { url: string; body: Record<string, unknown> }[] = []; globalThis.fetch = (async (u: string, init: RequestInit) => { seen.push({ url: String(u), body: JSON.parse(String(init.body)) }); return resp as Response; }) as typeof fetch; return seen; };
const okJson = (d: unknown) => ({ ok: true, status: 200, json: async () => d }) as unknown as Response;

test("/chat request carries the answer language and the character; an older server's response still parses", async () => {
  const seen = capture(okJson({ answer: "a", found: true, sources: [], references: [] }));
  const r = await askZakera("q", "conv-1", undefined, { language: "en", character: "egyptian_historian" });
  assert.deepEqual(seen[0].body, { question: "q", session_id: "conv-1", language: "en", character: "egyptian_historian" });
  assert.equal(r.language, undefined); assert.equal(r.found, true);
});

test("/chat without options keeps the original fields (+ language auto), no character key", async () => {
  const seen = capture(okJson({ answer: "a", found: false, sources: [], references: [], limitation: "translation_unavailable", answer_language: "en" }));
  const r = await askZakera("q", "s");
  assert.deepEqual(seen[0].body, { question: "q", session_id: "s", language: "auto" });
  assert.equal(r.limitation, "translation_unavailable"); assert.equal(r.answer_language, "en");
});

test("/tts sends the character (server resolves the voice) and never a provider voice id of its own", async () => {
  const seen = capture({ ok: true, status: 200, headers: new Headers({ "content-type": "audio/mpeg" }), blob: async () => new Blob([new Uint8Array(400).fill(255)], { type: "audio/mpeg" }) });
  await new LocalTtsProvider().synthesize("Hello there, welcome.", "en", undefined, "male", undefined, "egyptian_craftsman").catch(() => {});
  assert.equal(seen[0].body.character, "egyptian_craftsman"); assert.equal(seen[0].body.voice_id, null); assert.equal(seen[0].body.language, "en");
  assert.match(seen[0].url, /\/tts$/);
});

test("source links: only http(s) are links", () => {
  assert.equal(safeHref("https://example.org/a"), "https://example.org/a");
  assert.equal(safeHref("javascript:alert(1)"), null); assert.equal(safeHref("data:text/html,<script>"), null); assert.equal(safeHref("not a url"), null);
});

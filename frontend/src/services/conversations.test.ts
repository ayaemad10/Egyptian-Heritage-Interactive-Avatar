import assert from "node:assert/strict";
import { test } from "node:test";
import {
  MAX_CONVERSATIONS, MAX_MESSAGES, STORAGE_KEY, activeOf, appendMessage, deleteConversation, initialState, listRecent, loadState, removeMessage,
  saveState, selectConversation, startConversation, titleFrom, type StorageLike,
} from "./conversations.ts";
import type { ChatMessage } from "../types.ts";

const mem = (init: Record<string, string> = {}): StorageLike & { data: Record<string, string> } => ({ data: { ...init }, getItem(k) { return this.data[k] ?? null; }, setItem(k, v) { this.data[k] = v; } });
const user = (id: string, text: string): ChatMessage => ({ id, role: "user", text });
const bot = (id: string, text: string, extra: Partial<ChatMessage> = {}): ChatMessage => ({ id, role: "assistant", text, found: true, sources: [{ n: 1, id: "S1", title: "مصدر", publisher: "ناشر", date: "2024", url: "https://x.example" }], ...extra });

test("title comes from the first question and is truncated", () => {
  let s = initialState("c1", 1);
  s = appendMessage(s, "c1", user("m1", "  ازاي بيعملوا   المشبك الدمياطي؟ "), 2);
  s = appendMessage(s, "c1", user("m2", "سؤال تاني"), 3);
  assert.equal(activeOf(s).title, "ازاي بيعملوا المشبك الدمياطي؟");
  assert.ok(titleFrom("x".repeat(200)).length <= 60);
});

test("same conversation id, history and sources survive a character switch and a language switch (the store knows neither)", () => {
  let s = initialState("c1", 1);
  s = appendMessage(s, "c1", user("m1", "q"), 2);
  s = appendMessage(s, "c1", bot("m2", "a", { character: "egyptian_craftsman", answerLanguage: "ar" }), 3);
  const before = JSON.stringify(s);
  // switching character/language does not touch the store; a following message from another character joins the SAME conversation
  s = appendMessage(s, "c1", bot("m3", "b", { character: "egyptian_historian", answerLanguage: "en" }), 4);
  assert.equal(s.list.length, 1); assert.equal(activeOf(s).id, "c1");
  assert.deepEqual(activeOf(s).messages.slice(0, 2), JSON.parse(before).list[0].messages);
  assert.equal(activeOf(s).messages[1].sources?.[0].title, "مصدر");               // source stays attached to its answer
  assert.deepEqual(activeOf(s).messages.map((m) => m.character), [undefined, "egyptian_craftsman", "egyptian_historian"]);
});

test("a message id is appended once (no duplicated messages)", () => {
  let s = initialState("c1", 1);
  s = appendMessage(s, "c1", user("m1", "q"), 2); s = appendMessage(s, "c1", user("m1", "q"), 3);
  assert.equal(activeOf(s).messages.length, 1);
});

test("restore: save then load returns the same conversations; the active one is kept", () => {
  const st = mem(); let s = initialState("c1", 1);
  s = appendMessage(s, "c1", user("m1", "سؤال"), 2); s = appendMessage(s, "c1", bot("m2", "جواب"), 3);
  s = startConversation(s, "c2", 4); s = appendMessage(s, "c2", user("m3", "second"), 5);
  assert.equal(saveState(st, s), true);
  const back = loadState(st, "fresh", 9);
  assert.equal(back.activeId, "c2"); assert.equal(back.list.length, 2);
  assert.equal(selectConversation(back, "c1").activeId, "c1");
  assert.equal(back.list.find((c) => c.id === "c1")!.messages[1].sources?.length, 1);
  assert.deepEqual(listRecent(back).map((c) => c.id), ["c2", "c1"]);
});

test("new conversation: reuses an empty one, otherwise adds and activates (old one stays)", () => {
  let s = initialState("c1", 1);
  assert.equal(startConversation(s, "c2", 2).list.length, 1);
  s = appendMessage(s, "c1", user("m1", "q"), 2);
  const s2 = startConversation(s, "c2", 3);
  assert.deepEqual([s2.activeId, s2.list.length], ["c2", 2]);
});

test("corrupted or hostile storage never throws and falls back to a fresh conversation", () => {
  for (const raw of ["not json", "null", "[]", '{"list":"x"}', '{"list":[{"id":5}]}', '{"list":[]}', "{"]) {
    const s = loadState(mem({ [STORAGE_KEY]: raw }), "fresh", 1);
    assert.equal(s.list.length, 1, raw); assert.equal(s.activeId, "fresh", raw);
  }
  const bad = JSON.stringify({ activeId: "ghost", list: [{ id: "a", messages: [{ id: "1", role: "user", text: "ok" }, { id: 2 }, "junk", { id: "1", role: "user", text: "dup" }, { id: "3", role: "hacker", text: "x" }] }, { id: "a", messages: [] }, null] });
  const s = loadState(mem({ [STORAGE_KEY]: bad }), "fresh", 1);
  assert.deepEqual(s.list.map((c) => c.id), ["a"]); assert.equal(s.activeId, "a");
  assert.deepEqual(s.list[0].messages.map((m) => m.id), ["1"]);                    // junk, duplicate and unknown-role entries dropped
  assert.equal(loadState(null, "fresh", 1).activeId, "fresh");                      // storage unavailable
});

test("a storage that refuses writes (quota / private mode) is reported, not thrown", () => {
  const full: StorageLike = { getItem: () => null, setItem: () => { throw new Error("QuotaExceededError"); } };
  assert.equal(saveState(full, initialState("c1", 1)), false);
  assert.equal(saveState(null, initialState("c1", 1)), false);
});

test("remove (retry) and delete", () => {
  let s = initialState("c1", 1);
  s = appendMessage(s, "c1", user("m1", "q"), 2); s = appendMessage(s, "c1", { id: "e1", role: "error", text: "err", retryQuestion: "q" }, 3);
  s = removeMessage(s, "c1", "e1", 4); assert.deepEqual(activeOf(s).messages.map((m) => m.id), ["m1"]);
  s = startConversation(s, "c2", 5);
  s = deleteConversation(s, "c2", "n", 6); assert.equal(s.activeId, "c1");
  s = deleteConversation(s, "c1", "n", 7); assert.deepEqual([s.list.length, s.activeId], [1, "n"]);
});

test("caps: conversations and messages per conversation", () => {
  let s = initialState("c0", 0);
  for (let i = 1; i <= MAX_CONVERSATIONS + 5; i++) { s = appendMessage(s, activeOf(s).id, user(`m${i}`, "q"), i); s = startConversation(s, `c${i}`, i); }
  assert.ok(s.list.length <= MAX_CONVERSATIONS);
  let t = initialState("c", 0);
  for (let i = 0; i < MAX_MESSAGES + 10; i++) t = appendMessage(t, "c", user(`x${i}`, "q"), i);
  assert.equal(activeOf(t).messages.length, MAX_MESSAGES);
});

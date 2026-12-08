import test from "node:test";
import assert from "node:assert/strict";
import { cleanForSpeech, detectLanguage, estimateSpeechMs, splitIntoChunks } from "./speechText.ts";

// Shape copied from a real extractive answer produced by backend-zakera (rag/pipeline.py::_extractive_answer).
const SAMPLE = `أقرب ما وُجد في قاعدة البيانات:

[1] صناعة المشبك الدمياطي — خطوات الصناعة
[خطوات الصناعة]
- الخطوات التي تتطلب خبرة خاصة: ضبط مقادير العجين [1][2].
- مدة التخمير تختلف حسب الطقس

[2] الفخار — الخامات والأدوات
- الطين النيلي **الناعم**`;

test("removes citation markers, bullets, label-only lines and markdown", () => {
  const { text } = cleanForSpeech(SAMPLE);
  assert.ok(!/\[\s*\d+\s*\]/.test(text), text);
  assert.ok(!text.includes("[خطوات الصناعة]"));
  assert.ok(!text.includes("**"));
  assert.ok(!/^-|\s-\s/.test(text));
  assert.ok(text.includes("ضبط مقادير العجين"));
  assert.ok(text.includes("صناعة المشبك الدمياطي"));
});

test("does not change the meaning: every content word survives", () => {
  const { text } = cleanForSpeech(SAMPLE);
  for (const w of ["الطين", "النيلي", "الناعم", "التخمير", "الطقس"]) assert.ok(text.includes(w), w);
});

test("long answers are never truncated", () => {
  const long = Array.from({ length: 60 }, (_, i) => `الجملة رقم ${i} عن الحرفة.`).join("\n");
  const { text } = cleanForSpeech(long);
  assert.ok(text.includes("الجملة رقم 59"));
  assert.ok(text.length > 700);
});

test("chunks are sentence based, bounded, and lose no words", () => {
  const answer = "أهلًا بيك! صناعة الفخار من أقدم الحرف المصرية. وكان المصري القديم بيستخدم الفخار في حياته اليومية لصناعة الأواني والأباريق والتماثيل الصغيرة.";
  const { text } = cleanForSpeech(answer);
  const chunks = splitIntoChunks(text, 60);
  assert.ok(chunks.length >= 2);
  assert.ok(chunks.every((c) => c.length <= 60 || !c.includes(" ")), JSON.stringify(chunks));
  assert.equal(chunks.join(" "), text);
});

test("an overlong sentence without punctuation is still fully covered", () => {
  const text = Array.from({ length: 200 }, (_, i) => `كلمة${i}`).join(" ") + ".";
  const chunks = splitIntoChunks(text, 100);
  assert.ok(chunks.every((c) => c.length <= 100));
  assert.equal(chunks.join(" "), text);
});

test("the whole of a long answer survives clean + chunk", () => {
  const long = Array.from({ length: 80 }, (_, i) => `الجملة رقم ${i} عن الحرفة.`).join("\n");
  const { text } = cleanForSpeech(long);
  assert.equal(splitIntoChunks(text, 220).join(" "), text);
});

test("strips links", () => {
  assert.ok(!cleanForSpeech("المصدر https://example.org/a?b=1 مهم").text.includes("http"));
});

test("language detection", () => {
  assert.equal(detectLanguage("ازاي بيعملوا المشبك؟"), "ar");
  assert.equal(detectLanguage("How is it made?"), "en");
});

test("speech duration estimate is positive and grows with length", () => {
  assert.ok(estimateSpeechMs("a b") >= 800);
  assert.ok(estimateSpeechMs("word ".repeat(100)) > estimateSpeechMs("word ".repeat(10)));
});

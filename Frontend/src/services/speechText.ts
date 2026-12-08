// Turns Zakera's written answer into text that is pleasant to hear. The chat keeps the original answer untouched.
// No imports on purpose: this file is unit-tested directly by Node (see speechText.test.ts).

const END_PUNCT = /[.!?؟:،؛,…]$/;

export interface SpeechText { text: string }

/** Cleans the whole answer for speech. NOTHING is dropped or shortened: long answers are split by splitIntoChunks instead. */
export function cleanForSpeech(answer: string): SpeechText {
  let t = answer.replace(/\r/g, "");
  t = t.replace(/https?:\/\/\S+/g, "");                    // links
  t = t.replace(/\*\*|__|`/g, "").replace(/^\s*#{1,6}\s*/gm, ""); // markdown
  t = t.replace(/^\s*\[[^\]\d٠-٩][^\]]*\]\s*$/gm, "");   // label-only lines such as "[خطوات الصناعة]"
  t = t.replace(/\[\s*[\d٠-٩]+\s*\]/g, "");               // citation markers [1] [٢]
  t = t.replace(/^\s*[-•*–]\s+/gm, "");                   // bullets
  t = t.replace(/\s+[—–]\s+/g, "، ");                     // "craft — section" -> short pause

  const lines = t.split("\n").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean);
  const text = lines.map((l) => (END_PUNCT.test(l) ? l : `${l}.`)).join(" ").replace(/\s+([.!?؟،؛,])/g, "$1");
  return { text };
}

const SENTENCE_END = /(?<=[.!?؟؛…])\s+/u;

/**
 * Splits text into sentence-based chunks of at most `maxChars` (a sentence longer than that is cut at a comma, then at a space).
 * Short neighbouring sentences are merged so the voice does not stutter. Concatenating the chunks with single spaces gives
 * back exactly the same words in the same order, so the spoken text always equals the displayed text.
 */
export function splitIntoChunks(text: string, maxChars = 220): string[] {
  const pieces: string[] = [];
  for (const sentence of text.split(SENTENCE_END).map((x) => x.trim()).filter(Boolean)) {
    let rest = sentence;
    while (rest.length > maxChars) {
      const head = rest.slice(0, maxChars + 1);          // +1 so a word that ends exactly at the limit is not split
      const at = Math.max(head.lastIndexOf("،", maxChars - 1), head.lastIndexOf(",", maxChars - 1), head.lastIndexOf(":", maxChars - 1));
      const space = head.lastIndexOf(" ");
      const cut = at > maxChars * 0.4 ? at + 1 : space > 0 ? space : maxChars;   // never cut inside a word unless it is longer than the limit
      pieces.push(rest.slice(0, cut).trim());
      rest = rest.slice(cut).trim();
    }
    if (rest) pieces.push(rest);
  }
  const chunks: string[] = [];
  for (const piece of pieces) {
    const last = chunks[chunks.length - 1];
    if (last !== undefined && last.length + 1 + piece.length <= maxChars) chunks[chunks.length - 1] = `${last} ${piece}`;
    else chunks.push(piece);
  }
  return chunks;
}

/** "ar" when Arabic letters dominate, otherwise "en". */
export function detectLanguage(text: string): "ar" | "en" {
  const arabic = (text.match(/[\u0600-\u06FF]/g) ?? []).length;
  const latin = (text.match(/[A-Za-z]/g) ?? []).length;
  return arabic >= latin ? "ar" : "en";
}

/** Rough speaking time, used only for the approximate (non-audio) mouth animation fallback. */
export function estimateSpeechMs(text: string): number {
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(800, Math.round((words / 2.4) * 1000)); // ~145 words per minute
}

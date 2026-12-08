import { useEffect, useState } from "react";
import type { CharacterConfig, ModelStatus } from "../../data/characters";
import { TTS_URL, ZAKERA_URL } from "../../services/config";
import type { ZakeraHealth } from "../../services/zakeraApi";
import { getLastSynthesis, localTts, subscribeSynthesis, type LocalVoice, type SynthesisReport, type TtsHealth } from "../../services/tts";

interface Props {
  zakera: ZakeraHealth | null;
  tts: TtsHealth | null;
  browserArabic: boolean;
  uiLang: "ar" | "en";
  character?: CharacterConfig | null;
  modelStatus?: ModelStatus | "checking" | null;
  answerLang?: "ar" | "en" | "auto";
  onRefresh: () => void;
}

/** Connection diagnostic. A voice that is merely listed is never shown as working: only a real synthesis marks it. */
export function Diagnostics({ zakera, tts, browserArabic, uiLang, character = null, modelStatus = null, answerLang = "auto", onRefresh }: Props) {
  const ar = uiLang === "ar";
  const L = ar
    ? { title: "تشخيص الاتصال", backend: "خادم المعرفة", index: "فهرس المعرفة", tts: "خدمة الصوت", voice: "صوت عربي",
        origin: "عنوان هذه الصفحة", on: "يعمل", off: "لا يعمل", unknown: "جارٍ الفحص…", chunks: "مقطع", local: "صوت الخادم متاح (لم يُختبر بعد)",
        browser: "صوت المتصفح فقط (الشفاه غير متزامنة)", none: "لا يوجد صوت عربي", refresh: "إعادة الفحص", providers: "المزودون",
        arVoices: "الأصوات العربية", selected: "الصوت المطلوب", actual: "الصوت المستخدم فعليًا", lastErr: "آخر خطأ توليد", audioOk: "توليد الصوت",
        untested: "لم يُختبر", ok: "نجح", failed: "فشل", yes: "نجح", no: "فشل", notYet: "لم يحدث بعد", fallback: "صوت بديل", none2: "—",
        listedNote: "الظهور في القائمة لا يعني أن الصوت يعمل.",
        char: "الشخصية الحالية", model: "النموذج ثلاثي الأبعاد", modelOriginal: "أصلي", modelStandin: "بديل مؤقت (النموذج الأصلي لم يُسلَّم)", profile: "ملف الصوت المطلوب", lang: "لغة الإجابة" }
    : { title: "Connection diagnostics", backend: "Knowledge server", index: "Knowledge index", tts: "Voice service", voice: "Arabic voice",
        origin: "This page's origin", on: "online", off: "offline", unknown: "checking…", chunks: "chunks", local: "server voice listed (not tested yet)",
        browser: "browser voice only (lips not synchronised)", none: "no Arabic voice", refresh: "Re-check", providers: "Providers",
        arVoices: "Arabic voices", selected: "Requested voice", actual: "Voice actually used", lastErr: "Last synthesis error", audioOk: "Audio generation",
        untested: "not tested", ok: "worked", failed: "failed", yes: "succeeded", no: "failed", notYet: "not run yet", fallback: "fallback voice", none2: "—",
        listedNote: "Being listed does not mean a voice works.",
        char: "Current character", model: "3D model", modelOriginal: "original", modelStandin: "temporary stand-in (original model not delivered)", profile: "Requested voice profile", lang: "Answer language" };

  const [voices, setVoices] = useState<LocalVoice[]>([]);
  const [last, setLast] = useState<SynthesisReport | null>(getLastSynthesis());
  useEffect(() => subscribeSynthesis(setLast), []);
  useEffect(() => {                                   // refresh the voice list (with per-voice test status) after each health check / synthesis
    const c = new AbortController();
    localTts.forgetCache();
    localTts.voices(c.signal).then(setVoices).catch(() => {});
    return () => c.abort();
  }, [tts, last]);

  const state = (h: { ok: boolean } | null) => (h === null ? L.unknown : h.ok ? L.on : L.off);
  const arVoices = voices.filter((v) => v.language === "ar");
  const localAr = !!tts?.languages.includes("ar");
  const voice = localAr ? L.local : browserArabic ? L.browser : L.none;
  const status = (v: LocalVoice) => (v.synthesis === "ok" ? L.ok : v.synthesis === "failed" ? `${L.failed}${v.last_error ? ` (${v.last_error})` : ""}` : L.untested);

  return (
    <details className="diag">
      <summary>{L.title}</summary>
      <dl>
        <dt>{L.backend}</dt><dd><code>{ZAKERA_URL}</code> — {state(zakera)}</dd>
        <dt>{L.index}</dt><dd>{zakera?.ok ? `${zakera.chunks ?? "?"} ${L.chunks} · ${zakera.embeddings ?? "?"} · LLM: ${zakera.llm ?? "?"}` : "—"}</dd>
        <dt>{L.tts}</dt><dd><code>{TTS_URL}</code> — {state(tts)}</dd>
        <dt>{L.providers}</dt><dd>{tts?.providers.length ? tts.providers.map((p) => `${p.id}: ${p.available ? "✓" : "✗"}`).join(" · ") : "—"}</dd>
        <dt>{L.voice}</dt><dd>{voice}</dd>
        <dt>{L.arVoices}</dt>
        <dd>
          {arVoices.length === 0 ? L.none2 : (
            <ul className="diag-voices">
              {arVoices.map((v) => <li key={v.id}><code>{v.id}</code> · {v.gender || "?"} · {v.locale || "?"} — {status(v)}</li>)}
            </ul>
          )}
          <small>{L.listedNote}</small>
        </dd>
        <dt>{L.char}</dt><dd>{character ? character.name[uiLang] : L.none2}</dd>
        <dt>{L.model}</dt><dd>{modelStatus === "original" ? L.modelOriginal : modelStatus === "standin" ? L.modelStandin : L.unknown}</dd>
        <dt>{L.lang}</dt><dd>{answerLang}</dd>
        <dt>{L.selected}</dt><dd><code>{character ? `${character.voiceProfiles.ar} / ${character.voiceProfiles.en}` : L.none2}</code> <small>{L.profile}</small></dd>
        <dt>{L.actual}</dt>
        <dd>{last?.ok && last.actualVoice ? <><code>{last.actualVoice}</code>{last.fallback ? ` — ${L.fallback}` : ""}</> : L.none2}</dd>
        <dt>{L.audioOk}</dt><dd>{last === null ? L.notYet : last.ok ? L.yes : L.no}</dd>
        <dt>{L.lastErr}</dt><dd>{last && !last.ok ? <code>{last.errorCode}{last.errorCategory ? ` / ${last.errorCategory}` : ""}</code> : L.none2}{last && !last.ok && last.message ? ` — ${last.message}` : ""}</dd>
        <dt>{L.origin}</dt><dd><code>{location.origin}</code></dd>
      </dl>
      <button type="button" className="btn-quiet" onClick={onRefresh}>{L.refresh}</button>
    </details>
  );
}

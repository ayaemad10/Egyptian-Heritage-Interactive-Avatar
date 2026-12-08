import { useCallback, useEffect, useRef, useState } from "react";
import type { Lang } from "../types";

export type MicError = "unsupported" | "denied" | "no-speech" | "no-device" | "network" | "other";

const LOCALE: Record<Lang, string> = { ar: "ar-EG", en: "en-US" };

/**
 * Browser speech recognition (Web Speech API). In Chrome and Edge the audio is sent to the browser vendor's
 * speech service, so it is NOT processed locally and needs an internet connection.
 * The recognised text is handed back through onFinal so the caller can let the user edit it before sending.
 */
export function useSpeechRecognition(onFinal: (text: string) => void) {
  const Ctor = typeof window === "undefined" ? undefined : window.SpeechRecognition ?? window.webkitSpeechRecognition;
  const supported = Ctor !== undefined;
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState<MicError | null>(null);
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const finalRef = useRef("");
  const onFinalRef = useRef(onFinal);
  onFinalRef.current = onFinal;

  const stop = useCallback(() => recRef.current?.stop(), []);

  const start = useCallback((lang: Lang) => {
    if (!Ctor) { setError("unsupported"); return; }
    recRef.current?.abort();
    const rec = new Ctor();
    rec.lang = LOCALE[lang];
    rec.continuous = false;
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    finalRef.current = "";
    setError(null);
    setInterim("");

    rec.onresult = (e) => {
      let interimText = "";
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const r = e.results[i];
        if (r.isFinal) finalRef.current += r[0].transcript;
        else interimText += r[0].transcript;
      }
      setInterim(interimText);
    };
    rec.onerror = (e) => {
      const map: Record<string, MicError> = {
        "not-allowed": "denied", "service-not-allowed": "denied", "no-speech": "no-speech",
        "audio-capture": "no-device", "network": "network",
      };
      if (e.error !== "aborted") setError(map[e.error] ?? "other");
    };
    rec.onend = () => {
      setListening(false);
      setInterim("");
      const text = finalRef.current.trim();
      finalRef.current = "";
      if (recRef.current === rec) recRef.current = null;
      if (text) onFinalRef.current(text);
    };
    recRef.current = rec;
    try {
      rec.start();
      setListening(true);
    } catch {
      setError("other");
      setListening(false);
    }
  }, [Ctor]);

  useEffect(() => () => { recRef.current?.abort(); recRef.current = null; }, []);

  return { supported, listening, interim, error, start, stop, clearError: () => setError(null) };
}

import { useCallback, useEffect, useState } from "react";
import { zakeraHealth, type ZakeraHealth } from "../services/zakeraApi";
import { ttsHealth, type TtsHealth } from "../services/tts";

export function useServiceHealth() {
  const [zakera, setZakera] = useState<ZakeraHealth | null>(null);
  const [tts, setTts] = useState<TtsHealth | null>(null);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    const [z, t] = await Promise.all([zakeraHealth(signal), ttsHealth(signal)]);
    if (signal?.aborted) return;
    setZakera(z);
    setTts(t);
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    void refresh(ctrl.signal);
    return () => ctrl.abort();
  }, [refresh]);

  return { zakera, tts, refresh: () => refresh() };
}

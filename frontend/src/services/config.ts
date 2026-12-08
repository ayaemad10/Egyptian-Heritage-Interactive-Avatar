const env = (import.meta.env ?? {}) as Record<string, string | undefined>;
export const ZAKERA_URL = (env.VITE_ZAKERA_URL ?? "/api/zakera").replace(/\/$/, "");
export const TTS_URL = (env.VITE_TTS_URL ?? "/api/tts").replace(/\/$/, "");
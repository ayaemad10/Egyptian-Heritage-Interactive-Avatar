const env = (import.meta.env ?? {}) as Record<string, string | undefined>;   // `?? {}`: lets Node unit tests import this file

export const ZAKERA_URL = (env.VITE_ZAKERA_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
export const TTS_URL = (env.VITE_TTS_URL ?? "http://127.0.0.1:8001").replace(/\/$/, "");

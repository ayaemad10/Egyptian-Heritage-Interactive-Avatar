import type { AnswerLanguage, ZakeraResponse } from "../types.ts";
import { ZAKERA_URL } from "./config.ts";

export type ApiErrorKind = "unreachable" | "cors" | "not_ready" | "http" | "invalid" | "aborted";

export class ApiError extends Error {
  kind: ApiErrorKind;
  constructor(kind: ApiErrorKind, message: string) {   // explicit field (no parameter property) so Node can run this file in strip-only mode in tests
    super(message);
    this.kind = kind;
  }
}

/** POST /chat  { question, session_id }  (+ optional language/character, see backend-zakera/app.py::ChatRequest). */
export interface AskOptions { language?: AnswerLanguage; character?: string }

export async function askZakera(question: string, sessionId: string, signal?: AbortSignal, opts: AskOptions = {}): Promise<ZakeraResponse> {
  let res: Response;
  try {
    res = await fetch(`${ZAKERA_URL}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, session_id: sessionId, language: opts.language ?? "auto", ...(opts.character ? { character: opts.character } : {}) }),
      signal,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw new ApiError("aborted", "aborted");
    // fetch() throws the same TypeError for "server down" and "blocked by CORS". An opaque no-cors probe tells them apart:
    // if it succeeds the server is running and the browser refused the response because this page's origin is not allowed.
    const up = await fetch(`${ZAKERA_URL}/health`, { mode: "no-cors" }).then(() => true, () => false);
    throw new ApiError(up ? "cors" : "unreachable",
      up ? `Backend at ${ZAKERA_URL} is running but blocks origin ${location.origin} (CORS)` : `Cannot reach the Zakera backend at ${ZAKERA_URL}`);
  }
  if (res.status === 503) throw new ApiError("not_ready", "The knowledge index is not ready yet");
  if (!res.ok) throw new ApiError("http", `Zakera returned HTTP ${res.status}`);

  const data: unknown = await res.json().catch(() => null);
  const d = data as Partial<ZakeraResponse> | null;
  if (!d || typeof d.answer !== "string" || typeof d.found !== "boolean") {
    throw new ApiError("invalid", "Unexpected response shape from Zakera");
  }
  return { answer: d.answer, found: d.found, sources: Array.isArray(d.sources) ? d.sources : [],
           references: Array.isArray(d.references) ? d.references : [], mode: d.mode,
           language: d.language, answer_language: d.answer_language, character: d.character, translated_query: d.translated_query, limitation: d.limitation };
}

export interface ZakeraHealth { ok: boolean; chunks?: number; llm?: string; embeddings?: string }

export async function zakeraHealth(signal?: AbortSignal): Promise<ZakeraHealth> {
  try {
    const res = await fetch(`${ZAKERA_URL}/health`, { signal });
    if (!res.ok) return { ok: false };
    const d = await res.json();
    return { ok: d.status === "ok", chunks: d.chunks, llm: d.llm, embeddings: d.embeddings };
  } catch {
    return { ok: false };
  }
}

export type Lang = "ar" | "en";

/** Exactly what backend-zakera/app.py returns from POST /chat (see rag/pipeline.py). */
export interface ZakeraSource { n: number; id: string; title: string; publisher: string; date: string; url: string }
export interface ZakeraReference {
  n: number; craft: string; governorate: string; section: string; record_id: string | null; score: number; source_ids: string[];
}
export type AnswerLanguage = Lang | "auto";

export interface ZakeraResponse {
  answer: string;
  sources: ZakeraSource[];
  references: ZakeraReference[];
  found: boolean;
  mode?: string; // only present when found === true
  /** Backward-compatible extensions (absent on an older server): language of the question / of the answer, the presenting character,
   *  the Arabic search query an English question was translated to, and why an answer could not be produced. */
  language?: Lang;
  answer_language?: Lang;
  character?: string;
  translated_query?: string;
  limitation?: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "error";
  text: string;
  sources?: ZakeraSource[];
  references?: ZakeraReference[];
  found?: boolean;
  mode?: string;
  createdAt?: number;
  /** assistant: who presented it and in which language; error: the question to retry. */
  character?: string;
  answerLanguage?: Lang;
  translatedQuery?: string;
  limitation?: string;
  retryQuestion?: string;
}

/** idle -> thinking (waiting for Zakera) -> preparing (generating audio) -> speaking -> idle */
export type AssistantStatus = "idle" | "thinking" | "preparing" | "speaking";

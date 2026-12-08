import type { ChatMessage } from "../types.ts";

/** Local-only persistence (this browser, this device). There is no account system, so nothing is synchronised anywhere. */
export interface Conversation { id: string; title: string; createdAt: number; updatedAt: number; messages: ChatMessage[] }
export interface ConversationState { activeId: string; list: Conversation[] }
export interface StorageLike { getItem(k: string): string | null; setItem(k: string, v: string): void }

export const STORAGE_KEY = "zakera.conversations.v2";
export const MAX_CONVERSATIONS = 30;
export const MAX_MESSAGES = 200;
export const TITLE_MAX = 60;

export const titleFrom = (question: string): string => {
  const t = question.replace(/\s+/g, " ").trim();
  return t.length > TITLE_MAX ? `${t.slice(0, TITLE_MAX - 1)}…` : t;
};

export function emptyConversation(id: string, now: number): Conversation {
  return { id, title: "", createdAt: now, updatedAt: now, messages: [] };
}

export function initialState(id: string, now: number): ConversationState {
  return { activeId: id, list: [emptyConversation(id, now)] };
}

const isMessage = (m: unknown): m is ChatMessage => {
  const x = m as ChatMessage | null;
  return !!x && typeof x === "object" && typeof x.id === "string" && typeof x.text === "string" && (x.role === "user" || x.role === "assistant" || x.role === "error");
};

/** Reads the stored state. Anything malformed is dropped (never thrown): a corrupted LocalStorage must not break the app. */
export function loadState(storage: StorageLike | null, freshId: string, now: number): ConversationState {
  try {
    const raw = storage?.getItem(STORAGE_KEY);
    if (!raw) return initialState(freshId, now);
    const data = JSON.parse(raw) as { activeId?: unknown; list?: unknown };
    if (!Array.isArray(data.list)) return initialState(freshId, now);
    const list: Conversation[] = [];
    const ids = new Set<string>();
    for (const c of data.list as Partial<Conversation>[]) {
      if (!c || typeof c.id !== "string" || ids.has(c.id) || !Array.isArray(c.messages)) continue;
      ids.add(c.id);
      const seen = new Set<string>();
      const messages = c.messages.filter(isMessage).filter((m) => (seen.has(m.id) ? false : (seen.add(m.id), true))).slice(-MAX_MESSAGES);
      list.push({ id: c.id, title: typeof c.title === "string" ? c.title : "", createdAt: Number(c.createdAt) || now, updatedAt: Number(c.updatedAt) || now, messages });
    }
    if (!list.length) return initialState(freshId, now);
    const activeId = typeof data.activeId === "string" && ids.has(data.activeId) ? data.activeId : list[0].id;
    return { activeId, list: list.slice(0, MAX_CONVERSATIONS) };
  } catch {
    return initialState(freshId, now);
  }
}

/** Returns false when the browser refused to store (quota / private mode): the app keeps working in memory. */
export function saveState(storage: StorageLike | null, state: ConversationState): boolean {
  try {
    storage?.setItem(STORAGE_KEY, JSON.stringify(state));
    return !!storage;
  } catch {
    return false;
  }
}

const touch = (c: Conversation, now: number, patch: Partial<Conversation>): Conversation => ({ ...c, ...patch, updatedAt: now });
const sortRecent = (list: Conversation[]) => [...list].sort((a, b) => b.updatedAt - a.updatedAt);

export const activeOf = (s: ConversationState): Conversation => s.list.find((c) => c.id === s.activeId) ?? s.list[0];

/** Starts a new conversation. An already-empty active conversation is reused instead of piling up blank entries. */
export function startConversation(s: ConversationState, id: string, now: number): ConversationState {
  if (activeOf(s).messages.length === 0) return s;
  const list = [emptyConversation(id, now), ...s.list].slice(0, MAX_CONVERSATIONS);
  return { activeId: id, list };
}

export function selectConversation(s: ConversationState, id: string): ConversationState {
  return s.list.some((c) => c.id === id) ? { ...s, activeId: id } : s;
}

/** Appends once: a message id that is already present is ignored (no duplicated messages). */
export function appendMessage(s: ConversationState, convId: string, msg: ChatMessage, now: number): ConversationState {
  return {
    ...s,
    list: s.list.map((c) => {
      if (c.id !== convId || c.messages.some((m) => m.id === msg.id)) return c;
      const title = c.title || (msg.role === "user" ? titleFrom(msg.text) : "");
      return touch(c, now, { title, messages: [...c.messages, { createdAt: now, ...msg }].slice(-MAX_MESSAGES) });
    }),
  };
}

export function removeMessage(s: ConversationState, convId: string, msgId: string, now: number): ConversationState {
  return { ...s, list: s.list.map((c) => (c.id === convId ? touch(c, now, { messages: c.messages.filter((m) => m.id !== msgId) }) : c)) };
}

export function deleteConversation(s: ConversationState, id: string, freshId: string, now: number): ConversationState {
  const list = s.list.filter((c) => c.id !== id);
  if (!list.length) return initialState(freshId, now);
  return { activeId: s.activeId === id ? sortRecent(list)[0].id : s.activeId, list };
}

export const listRecent = (s: ConversationState): Conversation[] => sortRecent(s.list);

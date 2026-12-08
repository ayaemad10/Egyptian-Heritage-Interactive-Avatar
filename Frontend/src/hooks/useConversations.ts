import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  activeOf, appendMessage, deleteConversation, listRecent, loadState, removeMessage, saveState, selectConversation, startConversation,
  type ConversationState, type StorageLike,
} from "../services/conversations";
import type { ChatMessage } from "../types";

const uid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);
const browserStorage = (): StorageLike | null => { try { return window.localStorage; } catch { return null; } };   // access itself can throw (blocked cookies)

/** Conversation list + active conversation, persisted in this browser. Independent of the selected character and language. */
export function useConversations() {
  const storage = useRef(browserStorage());
  const [state, setState] = useState<ConversationState>(() => loadState(storage.current, uid(), Date.now()));
  const [persisted, setPersisted] = useState(true);

  useEffect(() => { setPersisted(saveState(storage.current, state)); }, [state]);

  const active = activeOf(state);
  const append = useCallback((convId: string, m: ChatMessage) => setState((s) => appendMessage(s, convId, m, Date.now())), []);
  const remove = useCallback((convId: string, id: string) => setState((s) => removeMessage(s, convId, id, Date.now())), []);
  const create = useCallback(() => setState((s) => startConversation(s, uid(), Date.now())), []);
  const select = useCallback((id: string) => setState((s) => selectConversation(s, id)), []);
  const del = useCallback((id: string) => setState((s) => deleteConversation(s, id, uid(), Date.now())), []);
  const list = useMemo(() => listRecent(state), [state]);

  return { active, list, persisted, append, remove, create, select, del };
}
export type ConversationsApi = ReturnType<typeof useConversations>;

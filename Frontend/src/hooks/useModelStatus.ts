import { useEffect, useState } from "react";
import { CHARACTERS, probeGlb, type ModelStatus } from "../data/characters";

/** For every character: is its delivered GLB there ("original") or only the generic stand-in? Probed once; the dev server's index.html fallback is not mistaken for a model. */
export function useModelStatus(): Record<string, ModelStatus | "checking"> {
  const [st, setSt] = useState<Record<string, ModelStatus | "checking">>(() => Object.fromEntries(CHARACTERS.map((c) => [c.id, "checking"])));
  useEffect(() => {
    const ctrl = new AbortController();
    CHARACTERS.forEach((c) => {
      void probeGlb(c.model, fetch, ctrl.signal).then((ok) => { if (!ctrl.signal.aborted) setSt((s) => ({ ...s, [c.id]: ok ? "original" : "standin" })); });
    });
    return () => ctrl.abort();
  }, []);
  return st;
}

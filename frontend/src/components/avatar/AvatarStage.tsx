import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import { TalkingAvatar, type AvatarStatus, type PreparedClip } from "../../vendor/talking-avatar";
import { resolveModel, type CharacterConfig, type ModelStatus } from "../../data/characters";
import type { Strings } from "../../data/strings";

/** The small surface the conversation logic needs. Keeps the 3D library behind one component. */
export interface AvatarController {
  /** Plays the exact Blob with lip sync. onStart fires once the clip is analysed and playback begins. */
  speak(audio: Blob, onStart?: () => void): Promise<void>;
  /** Decodes a clip and computes its lip-sync events from the real samples WITHOUT playing it (null = stale after stop()). */
  prepare(audio: Blob): Promise<PreparedClip | null>;
  /** Schedules a prepared clip right after the one before it (gapless, one audio clock). Resolves when that clip has ended. */
  play(clip: PreparedClip | null, onStart?: () => void): Promise<void>;
  stop(): void;
  unlock(): Promise<void>;
  setStatus(status: AvatarStatus): void;
}

interface Props {
  character: CharacterConfig;
  volume: number;
  muted: boolean;
  speaking: boolean;
  thinking: boolean;
  t: Strings;
  onModelStatus?: (id: string, status: ModelStatus) => void;
}

/**
 * ONE TalkingAvatar (one WebGL context, one AudioContext) for the lifetime of the page. Selecting a character resolves its
 * GLB (the delivered model if present, otherwise the labelled generic stand-in), swaps it inside the same instance (the old
 * model's geometry, materials and textures are disposed by the renderer) and applies the character's expression profile.
 */
export const AvatarStage = forwardRef<AvatarController, Props>(function AvatarStage({ character, volume, muted, speaking, thinking, t, onModelStatus }, ref) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [instance, setInstance] = useState<TalkingAvatar | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [status, setStatus] = useState<ModelStatus>("standin");
  const loadedUrl = useRef<string | null>(null);
  const charRef = useRef(character);
  charRef.current = character;
  const report = useRef(onModelStatus);
  report.current = onModelStatus;

  useEffect(() => {
    let alive = true;
    let avatar: TalkingAvatar | null = null;
    void resolveModel(charRef.current).then((m) => {
      if (!alive || !containerRef.current) return;
      avatar = new TalkingAvatar({ container: containerRef.current, avatarUrl: m.url, onError: (e) => console.error(e) });
      loadedUrl.current = m.url;
      setStatus(m.status);
      report.current?.(charRef.current.id, m.status);
      setInstance(avatar);
      avatar.ready.then(() => alive && (setLoading(false), setFailed(false))).catch(() => alive && (setLoading(false), setFailed(true)));
    });
    return () => { alive = false; avatar?.dispose(); setInstance(null); };
  }, []);

  // Character switch: new model inside the same instance. A stale resolution (user clicked again) is ignored.
  useEffect(() => {
    if (!instance) return;
    let alive = true;
    instance.setExpressionProfile(character.expression);
    void resolveModel(character).then((m) => {
      if (!alive) return;
      setStatus(m.status);
      report.current?.(character.id, m.status);
      if (m.url === loadedUrl.current) return;
      loadedUrl.current = m.url;
      setLoading(true);
      instance.setAvatar(m.url).then(() => alive && (setLoading(false), setFailed(false))).catch(() => alive && (setLoading(false), setFailed(true)));
    });
    return () => { alive = false; };
  }, [instance, character]);

  useEffect(() => { instance?.setVolume(volume); }, [instance, volume]);
  useEffect(() => { instance?.setMuted(muted); }, [instance, muted]);

  useImperativeHandle(ref, () => ({
    speak: (audio, onStart) => (instance ? instance.speak(audio, onStart) : Promise.reject(new Error("avatar not ready"))),
    prepare: (audio) => (instance ? instance.prepare(audio) : Promise.reject(new Error("avatar not ready"))),
    play: (clip, onStart) => (instance ? instance.play(clip, onStart) : Promise.reject(new Error("avatar not ready"))),
    stop: () => instance?.stopSpeaking(),
    unlock: () => (instance ? instance.unlockAudio() : Promise.resolve()),
    setStatus: (s) => instance?.setStatus(s),
  }), [instance]);

  return (
    <div className={`niche${speaking ? " is-speaking" : ""}${thinking ? " is-thinking" : ""}`} data-character={character.id} data-model-status={status}>
      <div className="niche-glass" ref={containerRef} aria-label="3D avatar" role="img" />
      {loading && <p className="niche-note" role="status">{t.avatarLoading}</p>}
      {failed && <p className="niche-note niche-error" role="alert">{t.avatarError}</p>}
      {!loading && !failed && status === "standin" && <p className="niche-standin" role="note">{t.modelStandin}</p>}
    </div>
  );
});

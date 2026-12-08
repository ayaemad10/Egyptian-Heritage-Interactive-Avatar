import type { Strings } from "../../data/strings";
import type { AssistantStatus } from "../../types";

interface Props {
  volume: number; muted: boolean; status: AssistantStatus; t: Strings;
  onVolume: (v: number) => void; onMute: (m: boolean) => void; onStop: () => void;
}

export function AudioControls({ volume, muted, status, t, onVolume, onMute, onStop }: Props) {
  const busy = status === "speaking" || status === "preparing";
  return (
    <div className="audio">
      <button type="button" className="btn-quiet" aria-pressed={muted} onClick={() => onMute(!muted)}>
        {muted ? t.unmute : t.mute}
      </button>
      <label className="vol">
        <span>{t.volume}</span>
        <input type="range" min={0} max={1} step={0.05} value={volume} onChange={(e) => onVolume(Number(e.target.value))} />
      </label>
      <button type="button" className="btn-quiet" onClick={onStop} disabled={!busy}>{t.stop}</button>
    </div>
  );
}

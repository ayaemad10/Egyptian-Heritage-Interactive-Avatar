"""Piper wrapper (external program + voice files you download yourself).
Nothing is downloaded or bundled by this project. Check the licence of the Piper build you install and of each
voice model before distributing anything: they differ per version and per voice."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .base import TTSError, TTSProvider, Voice


class PiperProvider(TTSProvider):
    id = "piper"

    def __init__(self):
        self.bin = os.getenv("PIPER_BIN", "piper")
        self.models_dir = Path(os.getenv("PIPER_MODELS_DIR", "./models"))

    def _path(self):
        return shutil.which(self.bin)

    def available(self):
        if not self._path():
            return False, f"'{self.bin}' not found on PATH (set PIPER_BIN)"
        if not self.voices():
            return False, f"no <voice>.onnx + <voice>.onnx.json pairs in {self.models_dir}"
        return True, f"found {self._path()} with {len(self.voices())} voice(s)"

    def _scan(self):
        out = []
        if not self.models_dir.is_dir():
            return out
        for onnx in sorted(self.models_dir.glob("*.onnx")):
            cfg = Path(str(onnx) + ".json")
            if not cfg.exists():
                continue
            try:
                code = json.loads(cfg.read_text(encoding="utf-8")).get("language", {}).get("code", "")
            except (OSError, ValueError):
                continue
            lang = code.split("_")[0].split("-")[0].lower()
            if lang in ("ar", "en"):
                out.append(Voice(f"piper:{onnx.stem}", onnx.stem, lang, self.id, code))
        return out

    def voices(self):
        return self._scan() if self._path() else []

    def synthesize(self, text, voice):
        model = self.models_dir / f"{voice.name}.onnx"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.wav"
            try:
                r = subprocess.run([self._path(), "--model", str(model), "--output_file", str(out)],
                                   input=text.encode("utf-8"), capture_output=True, timeout=120)
            except (OSError, subprocess.TimeoutExpired) as e:
                raise TTSError(f"piper failed: {e}") from e
            if r.returncode != 0 or not out.exists():
                raise TTSError(f"piper exit {r.returncode}: {r.stderr[:200]!r}")
            return out.read_bytes()

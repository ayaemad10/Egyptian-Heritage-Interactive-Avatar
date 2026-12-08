"""eSpeak NG wrapper (external program). Small and robotic, but supports Arabic and English.
Licence note: eSpeak NG is GPL-3.0 licensed software that is only *executed* here, not linked or bundled."""
import os
import shutil
import subprocess

from .base import TTSError, TTSProvider, Voice


class EspeakProvider(TTSProvider):
    id = "espeak"
    _VOICES = {"ar": ("ar", "eSpeak Arabic (robotic)"), "en": ("en-us", "eSpeak English US (robotic)")}

    def __init__(self):
        self.bin = os.getenv("ESPEAK_BIN", "espeak-ng")

    def _path(self):
        return shutil.which(self.bin)

    def available(self):
        p = self._path()
        return (True, f"found {p}") if p else (False, f"'{self.bin}' not found on PATH (set ESPEAK_BIN)")

    def voices(self):
        if not self._path():
            return []
        return [Voice(f"espeak:{lang}", label, lang, self.id, code) for lang, (code, label) in self._VOICES.items()]

    def synthesize(self, text, voice):
        code = self._VOICES[voice.language][0]
        try:
            r = subprocess.run([self._path(), "-v", code, "--stdout", "-s", "150", "--", text],
                               capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise TTSError(f"espeak failed: {e}") from e
        if r.returncode != 0 or not r.stdout.startswith(b"RIFF"):
            raise TTSError(f"espeak returned no WAV (exit {r.returncode}): {r.stderr[:200]!r}")
        return r.stdout

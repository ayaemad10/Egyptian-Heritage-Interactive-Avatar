# TTS stabilisation report

## Root causes
1. **Corrupted Arabic from the console.** Arabic typed in Windows PowerShell reaches Python as `????`. The Edge service answers that with `NoAudioReceived`. The same sentence built from Unicode escapes works. This explains "sometimes works".
2. **No retries / no fallback.** One transient failure became a hard failure; a voice listed in `/voices` was assumed to work.
3. **Wrong voice reported.** Headers named the requested voice, not the one that spoke.
4. **Frontend:** no client timeout (a hung request left the UI loading), a mid-answer failure re-spoke the whole text with the browser voice, and nothing recorded which voice was used.

## What changed
- `providers/base.py`: error categories (`empty_audio`, `timeout`, `network`, `invalid_audio`) and `validate_audio` (MP3/WAV signature).
- `providers/edge.py`: <=3 attempts per voice, back-off 0.4 s / 0.8 s, timeout per attempt, error classification, logging of voice + category + length only (never the text).
- `registry.py`: deterministic candidate order (exact voice > same gender > other gender; same language ONLY; ar_EG first), fallback across voices (max 3), per-voice synthesis status (`untested/ok/failed`), `last_synthesis` in `/health`.
- `app.py`: NFC normalisation, control/bidi character removal (diacritics, tatweel, punctuation kept), `?`-corruption detection (400 `encoding_error`), non-UTF-8 body -> clear 400, strict request fields, 502/504 JSON errors with attempt list, never an empty 200, headers `X-TTS-Voice/Provider/Locale` = the voice that REALLY spoke, plus `X-TTS-Requested-Voice`, `X-TTS-Fallback`, `X-TTS-Failed-Attempts`.
- `voice_profiles.py` + `GET /characters` + `character` field on `/tts`: server-side character voice matrix (env variables), optional rate/pitch.
- Frontend `services/tts.ts`: UTF-8 JSON with charset, `TtsError`, client timeout, cancellation (not reported as failure), MP3/WAV sniffing, last-synthesis report; `useAssistant.ts`: fallback continues from the first unspoken chunk; `Diagnostics.tsx`: selected voice, actual voice, per-voice test status, last error.

## Tests (no live service needed)
- `tts-service`: 40 tests OK (`python -m unittest discover -s tests` from `tts-service/`).
- frontend: `npx tsc --noEmit` clean, `npm test` 20/20, `npm run build` OK.

## Not verified here
Live Edge audio (sandbox has no access to Microsoft's service), Egyptian pronunciation quality, browser playback of the MP3 through the avatar. Run `python scripts\tts_selftest.py` on your machine and listen to `scripts\_tts_out\*.mp3`.

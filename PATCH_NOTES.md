# Patch notes

## Structure (differs slightly from the brief)

```
backend-zakera/            untouched copy of zakera_rag-main (index/ included, byte-identical)
tts-service/               new: FastAPI service, providers/ (piper, espeak, testtone), registry.py, tests/
frontend/                  new: React + TypeScript + Vite
  public/avatars/          female.glb, male.glb (copied from talking-avatar-master)
  public/model/            viseme-model.bin (copied)
  src/vendor/talking-avatar/   vendored copy of the library source, patched (below)
  src/{components,hooks,services,data}/
scripts/                   Windows setup and start scripts
```

The library is vendored (source copy) instead of installed from npm so the integration works offline and the audio patches live in one visible place. Original uploads were never modified; work was done in copies.

## Changes to the vendored talking-avatar (`TalkingAvatar.ts`)

1. **Local assets.** `DEFAULT_MODEL_URL` and `AVATARS` use `import.meta.env.BASE_URL` (`/model/...`, `/avatars/...`) instead of jsDelivr. The `__VERSION__` define is no longer needed.
2. **Master gain node.** All output (clips and streams) goes through one `GainNode`. New: `setVolume(0..1)`, `setMuted(boolean)`. Mute keeps the mouth animating.
3. **`unlockAudio()`.** Creates/resumes the AudioContext from a click so later playback is allowed.
4. **`animateApproximate(ms)`.** Cycles plausible mouth shapes for audio the page cannot capture (browser speech synthesis). It is **not** synchronised with the sound and the UI says so.
5. **`stopSpeaking()`** also clears approximate animation (it previously returned early when no clip was playing); a live stream's timeline is never cleared.

`renderer.ts`, the model code and coarticulation are unchanged.

## Backend

## Round 2 changes (after your review)

**Backend (changed at your request; the RAG code and `index/` are untouched, SHA-256 verified):**
- `security.py` (new) + `app.py`: CORS restricted to `ZAKERA_ALLOWED_ORIGINS` (wildcard rejected, methods GET/POST, headers Content-Type/X-Admin-Token); `/reindex` always requires `X-Admin-Token`, and returns 503 (disabled) when `ADMIN_TOKEN` is missing or empty. Before this the endpoint was open without a token. Note: the optional background file watcher (`WATCH_DATA`) can still reindex when the Excel file changes; it is not reachable over HTTP.
- `tts-service`: wildcard origins ignored, methods/headers narrowed.

**Frontend / vendored library:**
- `speak(audio, onStart)`: the UI shows "speaking" only when playback starts.
- App resets the avatar when a clip finishes (mouth no longer freezes on clips without trailing silence).
- `LocalTtsProvider` rejects a response that is not a `RIFF` WAV, then falls back; the Blob it returns is exactly what the avatar plays (SHA-256 verified in the browser test).
- Browser-voice setup errors can no longer hang the UI.
- Late-cancel guard in `speak()`; `vendor/talking-avatar/index.ts` restored (I had truncated it by mistake in round 1).

**New test and tool files:** `tests/` (handlers, fake-fastapi shim, Chromium e2e, lip-sync probe), `scripts/verify_stack.py`, `docs/MANUAL_TEST_CHECKLIST.md`, `tts-service/MODELS.md`. `tests/support/*` and the `FixtureProvider` are test-only and must never be used in production.

## Not done (deliberately)

- **Egyptian Queen / King / Scholar models.** No new GLBs were made. A believable Egyptian character needs new modelling (headdress, hair, clothing, skin/material work) that keeps all 15 `viseme_*` and the ARKit morph targets; I cannot author or validate that here, and renaming the two business-attire models would be misleading. See README "Next steps".
- **Head movement.** Not added: the renderer owns the camera framing and morph loop, and I could not verify in a browser that it would not disturb lip sync.
- **Local Arabic TTS model.** Not installed or verified (no network). The provider interface and a Piper/eSpeak wrapper are ready.

## Round 3
- `tts-service/providers/edge.py` (new, default first provider): server-side Egyptian Arabic voices via edge-tts, MP3, voices verified live, never assumed. Registry picks by voice id, then gender, then ar_EG. `/tts` returns the provider's real content type.
- Full-answer playback: `cleanForSpeech` no longer truncates; `splitIntoChunks` + sequential playback with prefetch in `useAssistant.ts`. `VITE_MAX_SPEECH_CHARS` and the "partial answer" notice removed.
- Connection fixes (round 2.5): loopback CORS regex, strictPort, 127.0.0.1 defaults, CORS-vs-down detection, diagnostics panel.
- Tests added: `tts-service/tests/test_edge.py` (fake edge), chunker tests in `speechText.test.ts`. The chunker test caught and fixed a mid-word split bug.
- NOT verified: real edge audio (sandbox cannot reach the service), Arabic lip sync, browser playback of MP3 through the avatar.

## v4 — Royal Egyptian avatars (queen / pharaoh)
- New `frontend/public/avatars/queen.glb` and `king.glb`: original Rocketbox mesh, skeleton and all 67 morph targets byte-identical; added geometry (nemes cap, lappets, tail, forehead band, uraeus, wesekh collar, armlets/bracelets, earrings or false beard) parented to existing bones; skin/hair/linen retextured; kohl painted at eyelid UVs.
- `src/data/avatars.ts`: ids `queen` / `king` (voiceIds unchanged). `renderer.ts`: optional per-model framing from glTF scene extras `egyptFrame` (old models unaffected).
- Rebuild: `tools/build_royal_avatars/` (needs the dev server for dump.py/shot.py; see scripts).
- Known limits: faces are still the Rocketbox faces; lappets are simple panels; real-audio lip sync and in-app mobile/desktop layouts not re-verified; e2e needs the parity fixture (not in the zip).

## V6.1 (chat-first)
See `docs/V6_REPORT.md`. Summary: CharacterGate removed; in-chat speaker selector; `TalkingAvatar.prepare()/play()` gapless queue with lookahead; no browser-voice/approximate fallback; `/chat` no longer sent the character; craftsman (turban, apron, moustache) and researcher (glasses, navy jacket, open book) stand-ins rebuilt with `tools/build_standins/build.mjs` + `textures_v6.py`; thumbnails rendered from the models by `tools/render`.

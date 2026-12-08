# Arabic and English TTS: options, requirements, licences

**Status: no engine or model could be installed or tested in the build environment (no network). Nothing below has been
run by me. The facts about licences and Arabic coverage are from memory: verify every one against the project's own
licence/model card before you use or distribute anything.**

The service accepts any engine that implements `providers/base.py::TTSProvider` and returns a WAV. The avatar decodes
the WAV in the browser and resamples to 16 kHz, so any sample rate and mono/stereo works.

| Engine | What you need | Arabic | Licence (verify) | Notes |
|---|---|---|---|---|
| **Piper** (wrapper written: `providers/piper.py`) | the `piper` program (e.g. `pip install piper-tts` in `tts-service/.venv`, or a release build) + per-voice `<name>.onnx` and `<name>.onnx.json` in `tts-service/models/`. CPU only is fine | The public Piper voice catalogue has listed Arabic voices; availability, dialect (not Egyptian), quality and whether diacritised text is needed must be checked | Engine licence has changed between Piper repositories (MIT for the original, GPL-3.0 for the maintained fork, to my knowledge). **Each voice has its own licence in its model card** | Best first choice: small, fast, runs offline on Windows |
| **eSpeak NG** (wrapper written: `providers/espeak.py`) | `espeak-ng` on PATH | Yes, robotic | GPL-3.0 (executed as a separate program, not bundled) | Only a last-resort local voice; poor naturalness |
| Meta **MMS-TTS** (`facebook/mms-tts-ara`) | `torch` + `transformers`, ~hundreds of MB, new provider class needed | Yes (Modern Standard Arabic) | Reported CC-BY-NC 4.0, i.e. non-commercial | Not implemented |
| Coqui **XTTS-v2** | `torch`, GPU strongly recommended, ~2 GB model, new provider class | Yes, supports voice cloning | Coqui Public Model Licence, reported non-commercial | Not implemented |

None of these produces **Egyptian-dialect** speech to my knowledge: expect Modern Standard Arabic pronunciation of
colloquial text. Zakera's answers are largely written in Modern Standard Arabic, which is the better match.

## Piper on Windows 11 (untested recipe)

```powershell
cd tts-service
.\.venv\Scripts\python -m pip install piper-tts
mkdir models
# download an Arabic and an English voice (both the .onnx and the .onnx.json) from the Piper voices catalogue into .\models
# set in tts-service\.env:   PIPER_BIN=.\.venv\Scripts\piper.exe     PIPER_MODELS_DIR=.\models
.\.venv\Scripts\python -m uvicorn app:app --port 8001
curl http://localhost:8001/voices          # must list the voices
python ..\scripts\verify_stack.py          # saves verify_out\tts_ar.wav / tts_en.wav: LISTEN to them
```
Command names and flags change between Piper versions; follow the README of the version you install.

## Acceptance for "Arabic TTS works"

1. `GET /voices` lists an `ar` voice.
2. `scripts/verify_stack.py` passes and you **listen** to `verify_out/tts_ar.wav`: intelligible Arabic.
3. In the app, an Arabic answer is audible through the avatar (footer says "local voice").

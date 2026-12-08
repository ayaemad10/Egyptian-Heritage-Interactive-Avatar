# Manual checks that could not be automated here
Run with real services (`.env` configured), Chrome or Edge, speakers and a microphone.
- [ ] For each character, ask in Arabic: the voice is audibly different between all three; the historian's Arabic accent is acceptable (if not, set HISTORIAN_AR_VOICE).
- [ ] For each character, ask in English (LLM configured): English answer, the Arabic source titles unchanged, the `[n]` numbers match the sources list.
- [ ] Watch the mouth during Arabic speech: opens/closes with the audio, stops at once on Stop and on character switch. Note any phoneme that looks wrong.
- [ ] Blinks, brows and head motion look natural, not exaggerated; the three characters feel different.
- [ ] Mic: allow, record, stop, edit the transcript, send; deny permission; empty recording; unsupported browser (Firefox).
- [ ] Phone (iOS Safari, Android Chrome): gate, stage, chat, mic, history.
- [ ] After delivering `model.glb` files: `npm run inspect:glb -- <file>`, then check the card badge says "Original model".

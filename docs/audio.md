# Audio

ElevenLabs only, through its official API. The model is `eleven_v4`, which lists Telugu.

- **Cached.** The same words, voice and settings are never paid for twice.
- **Capped.** `max_credits_per_episode` in `config/audio.yaml` stops generation before it is passed. Credit prices there are estimates; `python -m studio credits` shows the live balance.
- **Retried.** Rate limits and server errors back off and try again.
- **Consistent voices.** `config/voices.yaml` maps each character to one voice. A cloned voice is refused until its owner's consent is recorded.
- **Mix.** Speech is levelled, music drops under it, and the episode is set to -14 LUFS with peaks under -1.5 dB.

## Lip sync

ElevenLabs returns a time for every character. Telugu spelling is close to its sound, so characters map directly to mouth shapes, including the unwritten "a" in plain consonants. Fast speech and English words are approximations. **It has been tested with synthetic timings only, not yet with a real Telugu recording.** Judge it by eye.

## Rights

Music rights depend on your ElevenLabs plan. Check the Music Commercial Rights table for your plan before publishing, and keep `assets/licenses.yaml` accurate.

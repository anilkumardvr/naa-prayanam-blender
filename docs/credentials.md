# Credentials

Never put a key in a file, an issue or a chat. Locally, copy `.env.example` to `.env`, then run `set -a; source .env; set +a`. On GitHub, use **Settings → Secrets and variables → Actions**, except where an environment is shown.

The demo, the tests and the preview need **no credentials**.

| Name | Type | Environment | Needed for | Where to get it |
|---|---|---|---|---|
| `ELEVENLABS_API_KEY` | secret | – | voice, music, sound | ElevenLabs → Developers → API keys. Restrict it to speech, sound and music, and set a credit limit |
| `NP_VOICE_NARRATOR` | secret | – | narrator | ElevenLabs → Voices → copy voice ID |
| `NP_VOICE_CHILD` | secret | – | child's lines | same |
| `YOUTUBE_SIGNIN` | secret | – | YouTube | `python3 scripts/connect_youtube.py <client file>`; it accepts only the Naa Prayanam channel |
| `IG_ACCESS_TOKEN` | secret | publication | Instagram | the Meta app Naa Prayanam Publisher → Instagram → API setup with Instagram login → Generate token for @naaprayanamworld (60 days, renewed daily by the workflow). A system user's key (`EAA...`) works too. Test it: Actions → Instagram at episode time → Run workflow → check |

Do not reuse sign-ins from your other channels: separate keys are what make a mix-up impossible.

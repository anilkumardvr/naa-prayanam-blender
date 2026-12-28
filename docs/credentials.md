# Credentials

Never put a key in a file, an issue or a chat. Locally, copy `.env.example` to `.env`, then run `set -a; source .env; set +a`. On GitHub, use **Settings → Secrets and variables → Actions**, except where an environment is shown.

The demo, the tests and the preview need **no credentials**.

| Name | Type | Environment | Needed for | Where to get it |
|---|---|---|---|---|
| `ELEVENLABS_API_KEY` | secret | – | voice, music, sound | ElevenLabs → Developers → API keys. Restrict it to speech, sound and music, and set a credit limit |
| `NP_VOICE_NARRATOR` | secret | – | narrator | ElevenLabs → Voices → copy voice ID |
| `NP_VOICE_CHILD` | secret | – | child's lines | same |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | secret | publication | YouTube, later | a new Google Cloud project, signed in as the new channel |
| `IG_ACCESS_TOKEN` | secret | publication | Instagram, later | a new Meta app, with the new professional account |

Do not reuse keys from your other channels: separate keys are what make a mix-up impossible.

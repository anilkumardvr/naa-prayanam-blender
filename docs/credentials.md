# Credentials

Never put a key in a file, an issue or a chat. Locally, copy `.env.example` to `.env`, then run `set -a; source .env; set +a`. On GitHub, use **Settings → Environments** and add secrets to the environment shown.

The demo, the tests and the preview need **no credentials**.

| Name | Type | Environment | Needed for | Where to get it |
|---|---|---|---|---|
| `ELEVENLABS_API_KEY` | secret | rendering | voice, music, sound | ElevenLabs → Developers → API keys. Restrict it to speech, sound and music, and set a credit limit |
| `NP_VOICE_NARRATOR` | secret | rendering | narrator | ElevenLabs → Voices → copy voice ID |
| `NP_VOICE_CHILD` | secret | rendering | child's lines | same |
| `NP_VAULT_REPO` | variable (repository) | – | private episodes | your private repository, as `owner/name` |
| `NP_VAULT_TOKEN` | secret | rendering, publication | private episodes | GitHub fine-grained token for **only** the vault: Contents, read and write |
| `NP_ARTIFACT_KEY` | secret | rendering | encrypting frames | run `openssl rand -hex 24` |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | secret | publication | YouTube, later | a new Google Cloud project, signed in as the new channel |
| `IG_ACCESS_TOKEN` | secret | publication | Instagram, later | a new Meta app, with the new professional account |

Do not reuse keys from your other channels: separate keys are what make a mix-up impossible.

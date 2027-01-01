# నా ప్రయాణం · Naa Prayanam

An animation studio in code. It turns real memories, told in Telugu, into stylised 3D cartoon episodes for YouTube Shorts and Instagram Reels, using Blender.

![Stills from the fictional demo](docs/media/demo_sheet.jpg)

*Stills from the fictional demo episode. The character and the village are generated entirely by this repository.*

> **This repository is public.** It holds the engine, and a fictional demo. Real stories and character designs based on real people are added only with their owner's approval. Photographs, voice recordings, raw notes and keys never belong here. See [Privacy](docs/privacy.md).

The series tells warm, emotional childhood stories. See [Creative direction](docs/creative-direction.md).

## How it works

```mermaid
flowchart LR
  M[Your memory<br/>notes stay private] --> S[Storyboard YAML<br/>validated]
  S --> A[Audio<br/>ElevenLabs, cached]
  A -->|timings| L[Lip sync + subtitles]
  S --> P[Performance<br/>clips blended per frame]
  L --> P
  P --> B[Blender set<br/>character, environment, light, camera]
  B --> R[Frames<br/>resumable, parallel]
  R --> F[FFmpeg<br/>grade, mix, subtitles]
  A --> F
  F --> Q[Quality gates]
  Q --> H{Your review}
  H -->|approve this exact file| U[Publish<br/>scheduled]
```

## Quick start

Needs Python 3.13 and FFmpeg. Blender itself is installed by `pip`.

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
python -m pytest                                                            # about 5 seconds
python -m studio render   examples/episodes/demo_kite.yaml --mode draft     # small, fast frames
python -m studio assemble examples/episodes/demo_kite.yaml --label PREVIEW
open build/demo_kite/final.mp4
```

Rendering stops and resumes safely: run the same command again and it continues where it stopped.

## Commands

| Command | What it does |
|---|---|
| `studio validate <episode>` | Checks the episode; explains every problem |
| `studio cost <episode>` | Cost estimate by category |
| `studio audio <episode>` | Shows the credit estimate; `--approve-credits` generates |
| `studio render <episode>` | Renders missing frames (`--mode`, `--shard 0/8`) |
| `studio assemble <episode>` | MP4, subtitles, thumbnail |
| `studio qc <episode>` | Quality report |
| `studio blend <episode>` | Editable `.blend` with the animation baked in |
| `studio memory-new <name>` | Starts a private memory file |
| `studio approve` / `studio publish` | Guarded publishing, only after the owner's approval |

Run them as `python -m studio …`.

## Documentation

[Architecture](docs/architecture.md) · [Setup](docs/setup.md) · [Writing a story](docs/story-format.md) · [Characters, rigs, animation, environments](docs/art-guide.md) · [Audio](docs/audio.md) · [Rendering](docs/rendering.md) · [Publishing](docs/publishing.md) · [Credentials](docs/credentials.md) · [Privacy](docs/privacy.md) · [Asset licences](docs/licensing.md) · [Troubleshooting](docs/troubleshooting.md) · [Progress and roadmap](PROGRESS.md)

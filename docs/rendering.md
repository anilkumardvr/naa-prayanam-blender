# Rendering

| Mode | Size | Use |
|---|---|---|
| draft | 216×384 | motion checks |
| **half** | 540×960 | check a whole episode before the final |
| **final** | 1080×1920 | the everyday choice: layered drawing, fewer samples |
| preview / review | 540×960 / 810×1440 | older single-pass drafts |
| production / master | 1080×1920 | single pass, every pixel of every frame |
| gpu / eevee | 1080×1920 | only with a graphics card |

## Three ways to draw a shot

Set `technique` on each shot. The camera of the last two is added afterwards at the full 24 fps, so the picture never freezes.

| technique | What is drawn | Use for |
|---|---|---|
| `full3d` (default) | everything, every frame, moving 3D camera | action, comedy that crosses the frame, tracking shots |
| `limited` | one full picture, then only the rectangles that change, 12 times a second | conversation, faces, held moments |
| `environment` | the same with a longer camera move | places, memories |

In `limited` and `environment` shots plants, clouds and airborne dust stand still. Fire, steam and television light keep moving. This is a flat camera move, not true parallax.

**Private draft on your own machine:**

```bash
E=~/naa-prayanam-private/episodes/<name>.yaml
python -m studio render $E --mode draft      # check motion first
python -m studio render $E --mode half
python -m studio assemble $E && python -m studio qc $E --allow-silent
```

## Benchmark, 28 December 2026

Two CPU cores at 2.1 GHz, no graphics card, 1080×1920, five-second sequences at 24 fps. "After" is all 120 frames; "before" is five frames spread over the same shot.

| Sequence | Technique | Before (`production`) | After (`final`) | Saved | Peak memory |
|---|---|---|---|---|---|
| Home, two characters, both moving | limited | 40.8 s a frame | 7.9 s | 81% | 2.5 GB |
| Playground comedy, four characters, mostly still | limited | 35.3 s | 3.5 s | 90% | 2.9 GB |
| Playground race, three characters running | full3d | 41.8 s | 13.7 s | 67% | 2.2 GB |

**Where the time went:** posing 0.01 s and scene transfer 0.6 to 1.3 s a frame; the rest is tracing light for each pixel, on cores that were already 99% busy. Building a set and its cast takes 24 to 46 s once per worker. Sets hold 0.7 to 2.0 million points, of which each character is about 0.35 million; this affects memory much more than speed.

**What helped, each measured alone on one frame of the home scene (43.9 s):** 4 samples instead of 8: 25.7 s. 75% size, enlarged and sharpened: 25.1 s. Faster denoiser: 40.3 s. Fewer light bounces: 41.0 s, not worth it.

**A three-minute episode** (177 s, one third full3d), estimated from these figures: about 58 hours at 30 fps with the old settings, about 10 hours at 24 fps with `final`. GitHub's runners were about 1.5 to 2 times slower per frame than this machine in earlier runs, so expect roughly 1 to 1.5 hours on 16 of them. That run has not been made.

**Eevee** without a graphics card needed 23 s for a frame at *half* size, more than `final` needs at full size. It only makes sense with a graphics card. Standard GitHub runners have none. An Apple M2 has one, and Blender supports it, but it has not been measured here.

## Earlier measurements

On 2 CPU cores with no GPU, 28 December 2026:

| Test | Time per frame |
|---|---|
| Simple scene, 540×960, Cycles 24 samples | 8 s |
| Same scene, Eevee in software | 41 s |
| Village set, draft | 3.4 s |
| Village set, preview, 16 samples | 30 s |
| Village set, preview, 8 samples, simpler shaders (current) | 13 s |

| Village set, production, on a GitHub runner with 4 cores | 47 to 86 s, including setup |

**Phase 2 village (1.7 million points, three characters), same 2 cores:** 810×1440 review about 21 s; 1080×1920 production 33 to 41 s. Turning off the light tree cut a 720×1280 frame from 29 to 18 s with no visible change, because there are only two lights.

Halving the samples made no visible difference after denoising.

The 12.75-second demo at 1080×1920 took **29 minutes from start to finish on 16 free GitHub runners** (about 5.3 runner-hours). A 75-second episode with a similar set would take roughly 31 runner-hours: close to 2 hours on 16 runners. Rendering on a GPU, including a Mac's, should be far quicker but has not been measured.

## Parallel and resumable

`--shard 3/16` draws the fourth of sixteen equal shares. Neighbouring frames stay together, so each worker builds fewer sets. Finished frames are kept; changed inputs discard them. On GitHub, a failed or cancelled share saves its frames, and "Re-run failed jobs" continues from there.

## Reused assets

Character sculpts are stored in `asset_cache/` in the private folder (on GitHub, in the Actions cache) and are rebuilt only when their shape or the sculpting code changes. Colours, proportions, clips, lights and cameras are applied on top, so a new episode reuses them all.

## Rendering on GitHub, piece by piece

`python -m studio parts <episode>` cuts an episode into pieces of about seven minutes, the longest first. The "Render episode" workflow puts them in a queue that up to 20 free runners empty. Each piece is stored under a key made from everything that can change its pictures: the shot, its lip sync, the characters in it, and only the code that draws it. **A shot whose key is unchanged is never drawn again**, even if it moves to another place in the episode. Captions, sounds, music and end screens are added later and never cause new drawing.

- Change one shot: only that shot is drawn.
- Change the music or a caption: nothing is drawn.
- Change a shared file in `studio/character_engine` or `studio/animation_engine`: everything is drawn again.

GitHub keeps stored pictures for seven days after their last use, 10 GB in all.

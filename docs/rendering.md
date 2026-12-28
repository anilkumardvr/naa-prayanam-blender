# Rendering

| Mode | Size | Use |
|---|---|---|
| draft | 216×384 | motion checks |
| preview | 540×960 | first review |
| review | 720×1280 | closer review |
| production | 1080×1920 | final |
| gpu | 1080×1920 | final, on a machine with a GPU |
| eevee | 1080×1920 | final, only with a GPU |

## Measured

On 2 CPU cores with no GPU, 28 December 2026:

| Test | Time per frame |
|---|---|
| Simple scene, 540×960, Cycles 24 samples | 8 s |
| Same scene, Eevee in software | 41 s |
| Village set, draft | 3.4 s |
| Village set, preview, 16 samples | 30 s |
| Village set, preview, 8 samples, simpler shaders (current) | 13 s |

| Village set, production, on a GitHub runner with 4 cores | 47 to 86 s, including setup |

Halving the samples made no visible difference after denoising.

The 12.75-second demo at 1080×1920 took **29 minutes from start to finish on 16 free GitHub runners** (about 5.3 runner-hours). A 75-second episode with a similar set would take roughly 31 runner-hours: close to 2 hours on 16 runners. Rendering on a GPU, including a Mac's, should be far quicker but has not been measured.

## Parallel and resumable

`--shard 3/16` renders every 16th frame starting from the 4th. Finished frames are kept; changed inputs discard them.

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

Halving the samples made no visible difference after denoising. Production has not been timed; about 95 s per frame is an estimate from pixels and samples. On that basis a 75-second episode is roughly 48 hours of work for 2 cores, or a few hours across 16 GitHub runners. Rendering on a GPU, including a Mac's, should be far quicker but has not been measured.

## Parallel and resumable

`--shard 3/16` renders every 16th frame starting from the 4th. Finished frames are kept; changed inputs discard them.

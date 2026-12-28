# Troubleshooting

| Problem | What to do |
|---|---|
| `No matching distribution found for bpy` | Use Python 3.13 exactly |
| `libEGL.so.1` or `libGL.so.1` missing on Linux | Install the packages listed in `ci.yml` |
| `CUEW initialization failed` | Harmless: there is no NVIDIA card |
| `frames are missing` | Run `render` again; it fills the gaps |
| Rendering starts from zero | The episode or engine changed, so old frames were discarded on purpose |
| `speech needs 5.2s but the shot is 4s` | Lengthen the shot or shorten the line |
| `past its credit limit` | Raise `max_credits_per_episode` if you agree with the cost |
| `not built yet` | That environment is on the roadmap; use an available one |
| Telugu shows as boxes | `assets/fonts/NotoSansTelugu.ttf` is missing |
| Publishing says credentials belong to another account | Good: nothing was uploaded. Sign in as the new channel and make a new token |

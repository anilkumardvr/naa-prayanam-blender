# Architecture

| Package | Responsibility | Needs Blender |
|---|---|---|
| `studio/story_engine` | Private memory files, optional paid drafting (off) | no |
| `studio/storyboard_engine` | Schema validation, frame timeline | no |
| `studio/character_engine` | Sculpting (`sdf`, `body`), face shapes, skeleton and IK, Blender assembly | only `character.py` |
| `studio/animation_engine` | Clips, blending, per-frame performance | no |
| `studio/scene_engine` | Environments, materials, light, cameras, props, stage | mostly |
| `studio/audio_engine` | ElevenLabs client, Telugu visemes, mixing | no |
| `studio/subtitle_engine` | Subtitle timing and layout | no |
| `studio/render_engine` | Frames, encoding | `render.py` |
| `studio/quality_engine` | Automatic gates | no |
| `studio/publishing_engine` | Approval, account checks, uploads | no |

The brief's `blender/` folder is not used. Rigs, environments and materials are Python that generates them, so they live beside the code that uses them. That keeps every asset original, reviewable as text and free of binary files.

## Decisions

- **Blender 5.2 LTS as a Python module (`bpy==5.2.6`).** Supported until July 2028. The same version installs with `pip` on a Mac and on GitHub.
- **Performance is pure maths.** A clip is a function of time returning channels; clips add together. Foot sliding, joint pops and reach are therefore tested in seconds without rendering.
- **Episodes are data.** An episode can only choose from values the schema allows. Nothing in it is executed, and file names cannot leave the allowed folders.
- **Cycles by default.** Eevee needs a GPU; without one it was about five times slower. See [Rendering](rendering.md).
- **Stale frames cannot survive.** Frames carry a fingerprint of the episode, character design and engine code. A change discards them.

# Characters, rigs, animation, environments

## Look

Warm, hand-painted 3D. Colour is broken into brush tones, light has a soft toon edge, characters carry a thin brown ink line, and distance fades into coloured haze. This lives in `scene_engine/materials.py` and `lighting.py`, so it stays the same in every episode.

## Characters

A character is a YAML design (`config/characters/`) plus sculpted parts (`character_engine/body.py`). Forms are blended volumes, so shapes flow into one another like clay.

To change the design, edit the palette and wardrobe in the YAML. For a new body or face, add part functions in `body.py`. For someone based on a real person, keep the YAML in the private folder and get their consent.

**Life stages.** Every part is sculpted once, then `proportions` in the YAML ages it: leg, torso, arm, shoulders, head and so on. The same map moves the mesh, skeleton and face, so clips and expressions work at every age. `face` holds the features that keep one person recognisable (nose, jaw, brows, lids, lips, stubble).

**Wardrobe.** `top`: shirt or henley. `sleeve`: short, rolled or long. `bottom`: shorts or trousers. `feet`: sandals, shoes or bare. `pattern`: stripes, plaid or dots, which follow the cloth. `hair.style`: cropped, fluffy, long_fringe or quiff.

## Rig

19 body bones plus fingers and thumbs, two-bone IK for legs and arms, and shape keys for 11 mouth shapes, 6 lid shapes and 4 brow shapes. `studio blend` saves everything as an ordinary Blender armature with keyframes, for hand polish.

## Animation

A clip in `animation_engine/clips.py` is a function of time that returns additions to a natural standing pose.

```python
def shrug(t, t0, t1):
    k = pulse(t, t0, 0.2, t1 - t0 - 0.5, 0.3)
    return {"shoulder.L": (0, -0.30 * k, 0), "shoulder.R": (0, 0.30 * k, 0), "head": (0, 0.10 * k, 0)}
```

Then add its name to the schema and to `performance.py`. Rotations are radians in body axes: x pitch, y roll, z yaw. Good habits: let the eyes lead, the head follow and the chest arrive last; dip before a big move; never stop everything on the same frame. Run `pytest`: it fails on sliding feet and sudden jumps.

## Environments

Add a module in `scene_engine/environments/` with `build(coll, params)`, and register it in `__init__.py`. Use `geo.scatter` for anything repeated (tiles, leaves, grass): one merged mesh renders much faster than thousands of objects. Unbuilt environments are rejected by validation, so an episode can never render on an empty set.

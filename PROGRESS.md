# Progress

Last updated: 28 December 2026

## Works, and tested

| Area | Evidence |
|---|---|
| Storyboard schema and validation | rejects unknown fields, unsafe names, unbuilt sets, unconfirmed facts, pending consent |
| Stylised child character with rig, face shapes, ink outline | rendered in the demo |
| Three life stages from one body: child, teenager, young adult | rendered; tests for feet, reach and joints at each size |
| Clothes and hair: patterns, sleeves, trousers, shoes, four hair styles | rendered |
| Village lane at sunset | rendered in the demo |
| walk, look, wave, think, anticipate, breathing, blinking | demo and test stills; automatic checks for sliding feet and joint jumps |
| Emotions: neutral, happy, wonder, joy, sad, angry, thinking | rendered |
| Cameras: establishing, wide, medium, close-up, reaction, push-in, over-shoulder | rendered |
| Lighting: sunset, sunrise, daylight, night, nostalgic | rendered |
| Resumable, parallel rendering; encoding; thumbnail | demo, at 1080×1920 on 16 GitHub runners in 29 minutes |
| Per-age movement styles, heel-to-toe feet, hair and hem follow-through, two-joint fingers | rendered; tests for ground contact, distinct gaits, companions out of step |
| run, sit, laugh, cry clips | test stills and smoothness tests; not yet used in a finished video |
| Phase 2 village, washing line, hens; cloudy, rain and afternoon light | rendered |
| side_tracking, low_angle and reveal cameras, focus blur, title card | rendered |
| School yard with badam tree, second school with gate, home interior (morning, evening, night), neighbour's TV room | stills of every planned shot; three sequences in motion |
| Saree, bun, bangles, cap, moustache; squat, floor sitting, tiptoe, sleep, cheer, bowl, swagger, reach; turning between walks; held and thrown props | stills; motion checks; tests for turning |
| Layered drawing, `final` and `half` modes, sculpt cache | benchmark in docs/rendering.md; tests |
| End screen per platform, cliffhanger checks | automatic tests; not yet seen in a finished video |
| Audio cache, credit cap, retries, mixing, ducking | automatic tests; no real ElevenLabs call yet |
| Telugu visemes and subtitles | automatic tests with synthetic timings |
| Publishing guards, duplicate prevention, resume | automatic tests with simulated platforms |
| Quality gates, secret scan, licence check | automatic tests |

## Written, but not yet proven

- nod clip in motion; pov and extreme_close_up cameras
- ElevenLabs with a real key; real Telugu lip sync
- Episode and publishing workflows, and resuming from the Actions cache (checked for syntax, never run)
- macOS and GPU rendering

## Known limits

-  The demo is a **proof of concept**, not the final standard.
- Hair and shirt hems trail the body but are not simulated cloth.
- Characters can hold props but not each other: no hugging.
- Crying has no tears yet.
- A strongly bent arm can poke slightly through the sleeve.
- The mouth is drawn on the face, so extreme side views look flat.
- Automatic checks find technical faults. They cannot judge acting, truth or taste.

## Roadmap

1. **Proof of concept**: the 12-second demo. *Approved 28 December 2026.*
2. **Character studio.** *Draft 2 of three ages made privately; waiting for approval.*
3. **Voice.** One real Telugu line end to end, with lip sync checked by eye.
4. **More to act with.** turn, pick up, hold, hug, talk gestures; school classroom and house interior; cloth and hair follow-through.
5. **First episode**, 60-90 seconds, from a memory you provide.
6. **New channels.** Connect, upload one private test, then decide.
7. **Regular production.** Start weekly. Go daily only if quality holds: repetitive output is also what puts monetisation at risk.

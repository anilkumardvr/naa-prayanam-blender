# From memory to storyboard

1. `python -m studio memory-new first_day` creates a private file with six questions. Answer in Telugu or English.
2. `python -m studio memory-check <file>` lists what is missing. Nothing is filled in for you.
3. Write the storyboard as YAML, or use a chat assistant you already pay for with [`prompts/storyboard_system.md`](../prompts/storyboard_system.md) and `schemas/episode.schema.json`. This needs no API credit.
4. Answer everything in `source.open_questions`, check each fact, then set `facts_confirmed: true`. A real story cannot render before that, or while anyone's consent is `pending`.

A voice memo can be transcribed with `memory.transcribe` (uses ElevenLabs credits). Always correct the text yourself.

## A shot

```yaml
- id: sees_kite
  description: He stops. Something overhead catches his eye.
  duration: 3.75
  environment: village_lane
  lighting: sunset            # see the table below
  camera: {template: push_in, yaw: 24, lens: 58}
  actors:
    - character: demo_boy
      at: [0.1, 0.05]         # metres; the lane runs along y
      facing: 6               # degrees; 0 looks towards the viewer
      actions:
        - {clip: look, start: 0.55, yaw: 14, pitch: 20}
      emotions:
        - {at: 0, name: neutral}
        - {at: 0.62, name: wonder, blend: 0.35}
  lines:
    - {voice: child, character: demo_boy, text: "అదిగో! గాలిపటం!", delivery: excited}
  sounds:
    - {prompt: "evening birds, light breeze", duration: 4, gain_db: -22}
```

A line with `character` moves that character's lips. Without it, the line is narration.

| | Available now |
|---|---|
| Clips | walk, run, sit, look, wave, nod, think, laugh, cry, anticipate (breathing, blinking and eye darts are automatic) |
| Emotions | neutral, happy, joy, wonder, curious, sad, worried, thinking, angry |
| Cameras | establishing, wide, medium, close_up, extreme_close_up, reaction, push_in, tracking, side_tracking, over_shoulder, low_angle, pov, reveal |
| Light and weather | sunrise, daylight, afternoon, sunset, night, nostalgic, cloudy, rain, indoor |
| Environments | village_lane |
| Transitions | cut; fade in at the start; fade out at the end |

**Focus.** Close shots blur the background. Set `fstop` (0 keeps everything sharp) or `focus_shift`.

**Title.** `title_card: {text: "...", subtitle: "...", at: 0.5, y: 0.25}` on a shot fades a title in.

**Screenplay notes.** The optional `story` block records time period, age, location, people, summary, emotional theme, beginning, turning point and conclusion. Facts only.

Full rules: [`schemas/episode.schema.json`](../schemas/episode.schema.json). Working example: [`demo_kite.yaml`](../examples/episodes/demo_kite.yaml).

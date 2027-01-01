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
    - {prompt: "evening birds, light breeze", duration: 4, level: -33}
```

A line with `character` moves that character's lips. Without it, the line is narration.

| | Available now |
|---|---|
| Clips | walk, run, sit, look, wave, nod, think, laugh, cry, anticipate, squat, floor_sit, tiptoe, lie, cheer, bowl, swagger, reach (breathing, blinking and eye darts are automatic) |
| Emotions | neutral, happy, joy, wonder, curious, sad, worried, thinking, angry, tender, absorbed |
| Cameras | establishing, wide, medium, close_up, extreme_close_up, reaction, push_in, tracking, side_tracking, over_shoulder, low_angle, pov, reveal |
| Light and weather | midnight, dusk, sunrise, daylight, afternoon, sunset, night, nostalgic, cloudy, rain, indoor, home_morning, home_evening, home_lamp, home_night, tv_night |
| Environments | village_lane, school_yard, school_gate, home_interior, neighbour_tv |
| Props | kite, bat, ball, stump, plate, ladle, badam, blanket, marble_green/blue/red/amber, saree_mend, needle (with `thread_to`), tin_money, tin_empty, money, coin, pencil, new_bag, peeta |
| Transitions | cut; fade in at the start; fade out at the end |

**Focus.** Close shots blur the background. Set `fstop` (0 keeps everything sharp) or `focus_shift`.

**Title.** `title_card: {text: "...", subtitle: "...", at: 0.5, y: 0.25}` on a shot fades a title in.

**Loudness.** Give sounds and music a `level` in LUFS, not `gain_db`: recordings arrive anywhere between -6 and -55. The voice plays at -17. Good values: music -24, room sounds -33, single sounds -23. Music steps back by itself while somebody speaks.

**Animals.** `animals: [{kind: dog, at: [x, y], facing: 20, actions: [...]}]`, at most one `dog` and one `cat` in a shot. Actions: `walk` and `trot` (with `to`), `sit`, `lie`, `look`, `wag`, `pant` and `bark` (the cat opens its mouth to mew), `alert` (rigid, on guard; barks come in bursts), `growl`, `fear` (crouched, ears flat, eyes wide) and `dash` (a sprint, with `to`). `asleep: true` closes the eyes, `height` puts it on a cot or wall.

**Hands and props.** `{clip: reach, side: R, points: [[time, sideways, forward, height], ...]}` puts the palm at real places in metres. A prop with `hold: {character, side}` stays in that hand; with `until` it is let go and follows `path`.

**Every episode ends on a question.** Close this story first, then leave one honest, unanswered question about the next chapter. Never invent an event to create suspense.

```yaml
cliffhanger: {question: {te: "..."}, leads_to: "what the next episode is about", answers: "last episode's question, and where this one answers it"}
# on the last shot:
end_card: {question: "...", youtube: "...", instagram: "...", at: 0.5}
```

`assemble` writes `final.mp4` with the YouTube line; `assemble --platform instagram` writes `final_instagram.mp4`. The quality report fails without the question, without the end screen, when the previous question goes unanswered, or above 180 seconds.

**Screenplay notes.** The optional `story` block records time period, age, location, people, summary, emotional theme, beginning, turning point and conclusion. Facts only.

Full rules: [`schemas/episode.schema.json`](../schemas/episode.schema.json). Working example: [`demo_kite.yaml`](../examples/episodes/demo_kite.yaml).

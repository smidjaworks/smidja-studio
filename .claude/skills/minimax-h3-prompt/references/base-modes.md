# Base modes — T2VA / I2VA / FL2VA / L2VA

Full spec for the four non-reference modes. Condensed from MiniMax's
`docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md`; the four worked examples at the bottom are
reproduced from it unchanged.

These modes run on the **`fl2va`** checkpoint.

## The four modes

| Mode      | Input              | What the body describes                               |
| --------- | ------------------ | ----------------------------------------------------- |
| **T2VA**  | text only          | the complete audiovisual timeline, built from nothing |
| **I2VA**  | first frame        | the image, then forward development from it           |
| **FL2VA** | first + last frame | the continuous path connecting them                   |
| **L2VA**  | last frame only    | a plausible earlier state converging onto the image   |

## Part one — the alignment instruction

T2VA has none; it opens directly on `integrated_multimodal_description:`.

The other three open with one fixed sentence, then **one blank line**, then the three fields.
These are templates, not paraphrasable prose:

**I2VA**

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.
```

**FL2VA**

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot N) aligns with the S.SS-second mark of the target video.
```

**L2VA**

```text
How the reference pictures align with the target video — <Picture 1> (from [Shot N]) aligns with the S.SS-second mark of the target video.
```

`N` is the index of the actual final shot. `S.SS` is the clip duration to **exactly two
decimals** — `8.00`, not `8.0` or `8`. The last frame must be reached by `[Shot N]` at the very
end of the video.

Note the FL2VA sentence writes `Picture 1` / `Shot 1` bare, while I2VA and L2VA bracket them as
`<Picture 1>` / `[Shot 1]`. That inconsistency is in MiniMax's own guide and in their shipped
example scripts — copy each template as written rather than normalizing it.

## Part two — the three fields

```text
integrated_multimodal_description: [Shot 1] ...

overall_soundscape: ...

non_diegetic_music: ...
```

MiniMax's shipped T2VA example joins the three fields with a single newline rather than a blank
line, so H3 tolerates both. The documented form is the blank line — use it.

## How each keyframe mode develops the body

**I2VA** — `<Picture 1>` *is* the frame at 0.00s and belongs to `[Shot 1]`. Establish the
image's style, subjects, composition and scene anchors first, then describe the next action.
Identity, clothing, colors, key objects and spatial relationships must stay consistent.

> first-frame anchor → action onset → continuous development → result or reaction

**FL2VA** — Picture 1 opens, Picture 2 closes. Do not write two static image descriptions;
write the *motion path* between them: how the subject moves, how poses change, how objects are
manipulated, how the composition and lighting evolve. Prefer a single shot unless the user
explicitly asked for cuts.

> first-frame state → observable intermediate changes → progressively narrowing differences → last-frame state

**L2VA** — `<Picture 1>` is the *final* frame and belongs to the last `[Shot N]`, not Shot 1.
Infer a plausible earlier state, then describe how characters, objects, camera and scene
gradually approach the reference image.

> plausible preceding state → explicit action and transition path → gradual convergence → last-frame landing

## Shots and cuts

`[Shot 1]` carries no timestamp. Later shots open with a strictly increasing cut time inside the
duration:

```text
[Shot 2] At 00:03.500, the camera cuts to...
```

Approved cut phrases: `the camera cuts to`, `the shot cuts to`, `the shot transitions to`,
`the shot changes to`, `the shot switches to`. Cross-dissolve, fade and wipe are available only
when the user explicitly asks for them.

A cut must introduce new information — subject, space, state, viewpoint, or time. If only the
distance or a slight angle changes, use camera motion instead of a cut.

## Camera motion — type + amplitude + speed

Add amplitude and speed only when meaningful; medium amplitude and normal speed are omitted.

| Dimension | Expression                                      | Meaning                                 |
| --------- | ----------------------------------------------- | --------------------------------------- |
| Type      | `Zoom In / Zoom Out`                            | focal length changes, body stationary   |
| Type      | `Push In / Pull Out`                            | camera moves forward / backward         |
| Type      | `Pan Left / Pan Right`                          | body in place, lens pivots horizontally |
| Type      | `Truck Left / Truck Right`                      | camera translates horizontally          |
| Type      | `Tilt Up / Tilt Down`                           | body in place, lens pivots vertically   |
| Type      | `Pedestal Up / Pedestal Down`                   | whole camera moves up / down            |
| Type      | `Arc Shot`                                      | camera arcs around the subject          |
| Type      | `Tracking Shot`                                 | camera follows a moving subject         |
| Type      | `Static Shot`                                   | position and lens both still            |
| Type      | `Shake Slightly / Shake Strongly`               | slight / strong camera shake            |
| Type      | `POV`                                           | the subject's point of view             |
| Type      | `Roll Clockwise / Roll Counterclockwise`        | camera rolls around the lens axis       |
| Amplitude | `with small amplitude` / `with large amplitude` | range of compositional change           |
| Speed     | `at slow speed` / `at fast speed`               | pacing of that change                   |

Write them as actions in the sentence, not labels appended to it:

```text
The camera pushes in with small amplitude at slow speed toward the folded letter in her hands.
The camera pans right with large amplitude at fast speed, revealing the open doorway.
The camera holds a static shot as the runner exits the frame.
```

## Speakers, dialogue, singing

Anything that speaks, sings, or produces an off-screen human voice gets a stable ID: `(S1)`,
`(S2)`. Several already-numbered speakers vocalizing together use a compound ID `(S1,S2)`. IDs
persist across shots. Silent characters get none.

On a speaker's first appearance, establish identity from visual and audio context — character
type, age, gender, on-screen or not, pitch, timbre, speaking rate, accent.

The identifying phrase, ID, action and delivery go **outside** `<d>`. Inside `<d>`: the language
tag and the literal spoken content only, punctuation preserved verbatim, never translated.

```text
The young woman with a quiet, breathy voice (S1) says: <d>[English] I get off at the next station.</d>
The two children (S1,S2) shout together, <d>[English] Wait for us!</d>
```

**Voiceover** uses the exact phrase `says in an off-screen voiceover`, and every voiceover `<d>`
block is immediately followed by a statement that the on-screen character's lips stay closed:

```text
The man (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d> while his lips remain completely closed.
```

**Dialogue crossing a cut** uses `<scenetrans>` at the connecting point in both parts, plus an
explicit statement that the audio continues. Continuity phrasings: `continues seamlessly across
the cut`, `continues uninterrupted into the next shot`, `carries over from the previous shot`,
`remains audible across the transition`.

**Speech cut off by the end of the video** uses `<cutoff>`.

## On-screen text

Any banner, sign, label, subtitle or neon text actually visible goes in English double quotes,
verbatim and untranslated:

```text
A red neon sign reading "营业中" glows above the doorway.
```

## The two audio fields

**`overall_soundscape`** — 1–4 English sentences, one continuous paragraph. Ambience, physical
action sounds, non-verbal human sounds across the full clip: wind, rain, traffic, footsteps,
fabric, impacts, breathing, laughter, panting. Dialogue, singing and diegetic music already live
in the body and are not repeated here. `N/A` only when the user explicitly requested silence.

```text
overall_soundscape: Steady rain taps against the café windows while low room ambience continues underneath. The entrance bell rings once, followed by wet footsteps and the soft scrape of a chair.
```

**`non_diegetic_music`** — 1–3 English sentences. Audience-only score. Instrumentation, speed,
rhythm, dynamic change. No abstract mood words, no explaining the emotional function. Singing,
instruments, radio, TV or phone music audible to the characters are diegetic events and belong
in the body. `N/A` when there is no score.

```text
non_diegetic_music: Sparse piano notes at a slow tempo, joined by sustained low strings that gradually increase in volume before fading out.
```

## Worked examples

### T2VA

```text
integrated_multimodal_description: [Shot 1] Live-action, cinematic, a medium-wide shot frames a baker opening the shutters of a small street bakery before sunrise. The camera pushes in with small amplitude at slow speed as the middle-aged baker with a calm, slightly raspy voice (S1) places a fresh loaf on the wooden counter and says: <d>[English] First batch of the morning.</d> [Shot 2] At 00:05.000, the camera cuts to a close-up of steam rising from the sliced bread while the baker's final words carry over from the previous shot.

overall_soundscape: Wooden shutters scrape open over a quiet street as trays clink softly inside the bakery. The doorbell rings once, followed by light footsteps and the crisp sound of bread being sliced.

non_diegetic_music: A soft acoustic-guitar pattern at a moderate tempo, joined by sparse upright-bass notes and a gentle fade at the end.
```

### I2VA

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] Live-action, cinematic, the young woman shown in <Picture 1> remains beside the rain-covered train window, preserving her appearance, clothing, seat position, and the carriage layout. The camera trucks right with small amplitude at slow speed as she lifts her gaze from the folded letter toward the passing city lights. Her reflection moves across the glass while the quiet, breathy young woman (S1) says: <d>[English] I get off at the next station.</d> She folds the letter along its existing crease.

overall_soundscape: The train wheels produce a steady metallic rhythm beneath a low ventilation hum. Rain ticks against the window while paper rustles softly in her hands.

non_diegetic_music: Sustained cello notes at a slow tempo with widely spaced piano tones, gradually decreasing in volume.
```

### FL2VA — eight seconds, single shot

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 8.00-second mark of the target video.

integrated_multimodal_description: [Shot 1] Live-action, cinematic, a rain-soaked cyclist begins in the position and framing established by Picture 1, holding a closed black umbrella beside a silver bicycle. The camera pulls out with small amplitude at slow speed as she releases the bicycle handle, raises the umbrella above her shoulder, and presses the runner upward until the canopy opens. Water rolls from the expanding fabric while she steps beneath it, rotates the handle into the final angle, and settles into the pose, spacing, and composition established by Picture 2 at the end of the shot.

overall_soundscape: Rain falls steadily on the pavement, followed by the metallic click of the umbrella runner and the soft snap of the canopy opening. Water drips from the bicycle frame as distant traffic passes.

non_diegetic_music: N/A
```

### L2VA — six seconds, single shot

```text
How the reference pictures align with the target video — <Picture 1> (from [Shot 1]) aligns with the 6.00-second mark of the target video.

integrated_multimodal_description: [Shot 1] Live-action, cinematic, a close shot begins with an intact drinking glass near the edge of a dark wooden table, while the same hand and sleeve visible in <Picture 1> approach from the right. The camera pushes in with small amplitude at slow speed as the fingertips strike the rim. The glass tips, falls, and hits the floor with a sharp impact; cracks spread through it as fragments slide outward. Toward the end, the moving pieces lose momentum and settle into the exact broken arrangement, hand position, camera angle, lighting, and final composition established by <Picture 1>.

overall_soundscape: Fingertips tap the glass before it scrapes across the tabletop, falls, and breaks with a sharp crash. Small fragments scatter and gradually stop sliding across the floor.

non_diegetic_music: A low electronic pulse at a slow tempo, ending immediately after the glass breaks.
```

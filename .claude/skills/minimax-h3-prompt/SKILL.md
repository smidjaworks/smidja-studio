---
name: minimax-h3-prompt
description: >
  Translate a rough idea into a finished, correctly structured prompt for MiniMax H3
  (Hailuo 3.0), the open-weight video+audio model, run locally in ComfyUI, SGLang, vLLM
  or diffusers. Use when the user wants an H3 prompt, says "h3 prompt" / "minimax prompt"
  / "hailuo prompt", or hands over an idea for a video clip, game trailer, cutscene,
  animated logo, or any shot they intend to generate locally with H3.
---

# MiniMax H3 prompt translator

Turn the user's rough idea into one finished H3 prompt. H3 does **not** take a free-form
sentence. It takes a **structured document with named fields** — the format MiniMax's hosted
`H3-Context-IR` model emits, which is what the open weights were trained to read. Writing
"a knight walks through a burning village, cinematic" gets you a fraction of the model's
quality. This skill is the job that `H3-Context-IR` does for API users, done locally.

H3 generates **video and stereo audio together, in one pass**. Sound is not an afterthought
you add later — an H3 prompt that leaves the audio fields thin wastes half the model.

Paths in this file are relative to the skill directory.

## Output contract

Non-negotiable. Violating this is the main way to fail this skill.

- Emit **only** the finished prompt, in a single fenced code block. Nothing before it, nothing
  after it. No "here's your prompt", no explanation, no summary of what you changed, no
  suggested settings.
- One exception to the "nothing after it" rule: if you had to pick a duration or aspect ratio
  the user did not state, add **one** line after the block naming what you assumed
  (`Assumed 8s, 16:9.`). The prompt's shot times depend on the duration, so the user has to
  know which number they are locked to.
- Variants only when asked. Then: N fenced blocks, each preceded by a bare one-line label
  (`Variant A — single continuous shot`) and nothing else.
- **Do not ask clarifying questions.** Pick sensible defaults and generate. Sole exception:
  the request names no subject at all.
- If the user asks a *question* about H3 (which checkpoint, VRAM, why a clip came out wrong),
  that is not a translation request — answer it in prose, using `references/runtime.md`.

## Step 1 — pick the mode

The mode is decided by **what the user is putting in**, and it changes the field list. Get this
wrong and the rest of the prompt is wrong.

| User supplies                                                             | Mode       | Structure                   |
| ------------------------------------------------------------------------- | ---------- | --------------------------- |
| Text only                                                                 | **T2VA**   | 3 fields, no alignment line |
| One image = the opening frame                                             | **I2VA**   | alignment line + 3 fields   |
| Two images = opening and closing frames                                   | **FL2VA**  | alignment line + 3 fields   |
| One image = the closing frame only                                        | **L2VA**   | alignment line + 3 fields   |
| Any mix of reference images / videos / audio, or editing an existing clip | **Ref2VA** | **6 different fields**      |

T2VA / I2VA / FL2VA / L2VA are the "base" modes and share one skeleton — read
`references/base-modes.md` for the full spec and four worked examples.

Ref2VA is a different document with six sections and its own labelling system — read
`references/reference-mode.md`. Anything involving a character sheet, a voice sample, a style
reference, or a source video to edit is Ref2VA.

The two checkpoints are separate weights: base modes run on `fl2va`, Ref2VA on `ref2va`. A
Ref2VA-shaped prompt fed to the fl2va model is a wasted generation.

## Step 2 — fix the duration first

Everything downstream is timestamps, so settle the clock before writing a word.

- H3 generates **4–15 seconds**, 24fps. Default to **8s** if the user says nothing.
- Budget roughly **3–5 seconds per shot**. A 5-second clip is one shot. An 8-second clip is one
  or two. Ten seconds is two or three. Do not write a six-shot montage into 8 seconds — H3
  renders it as a blur of cuts.
- FL2VA in particular *prefers a single shot*, so the model can interpolate continuously from
  the first frame to the last.
- Every cut time you write must be strictly increasing and land at least ~1s before the end.

## Step 3 — the base skeleton

For T2VA, the whole prompt is three fields, each starting its own line, separated by a blank
line, in exactly this order:

```text
integrated_multimodal_description: [Shot 1] <style>, <shot size> ...

overall_soundscape: ...

non_diegetic_music: ...
```

For I2VA / FL2VA / L2VA, one alignment instruction comes first, then a blank line, then the
same three fields. The instruction wording is fixed — copy it, do not paraphrase:

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.
```

That is I2VA. FL2VA and L2VA use a different fixed sentence — see `references/base-modes.md`.

Field names are literal. `integrated_multimodal_description`, `overall_soundscape`,
`non_diegetic_music` — lowercase, underscores, colon, in that order, never renamed, never
reordered, never omitted.

### What goes in each field

**`integrated_multimodal_description`** — the body. Everything the camera sees and everything
that happens *in the world*: style, composition, subjects, actions, cuts, camera motion,
dialogue, singing, and any sound whose source is on screen (a slammed door, a car radio).

**`overall_soundscape`** — 1–4 sentences, one paragraph. Ambience, physical action sounds, and
non-verbal human sounds across the whole clip: wind, traffic, footsteps, fabric, impacts,
breathing, laughter. Do **not** repeat dialogue or on-screen music here. `N/A` only if the user
explicitly asked for silence.

**`non_diegetic_music`** — 1–3 sentences. Score only the audience hears. Name instrumentation,
tempo, rhythm, and dynamic change. Do **not** write mood words or explain what the music is
*for* — "sparse piano at a slow tempo, joined by sustained low strings that swell then cut",
not "tense, emotional score that builds the drama". `N/A` when there is no score.

The split is diegetic vs non-diegetic, not "sound vs music". A busker playing in shot is
diegetic and belongs in the body. Score over the top belongs in `non_diegetic_music`.

## Step 4 — write the body

Open `[Shot 1]` with the **style and the initial composition**, in that order, before anything
moves:

```text
integrated_multimodal_description: [Shot 1] Live-action, cinematic, a medium-wide shot frames a baker opening the shutters of a small street bakery before sunrise.
```

Common style openers: `Live-action`, `Cinematic`, `2D-animated`, `3D CG`, `claymation`,
`watercolor`, `vintage film`. For keyframe modes, derive the style from the reference image
rather than inventing one.

Then, per shot: what the subject does → how the camera moves → what is said → what is heard.

**`[Shot 1]` never carries a timestamp.** Every later shot opens with its cut time:

```text
[Shot 2] At 00:05.000, the camera cuts to a close-up of steam rising from the sliced bread.
```

Format is `MM:SS.mmm` — zero-padded, exactly three decimals. `At 00:04.500,` is right;
`At 4.5s,` and `At 00:04.5,` are not.

Cut only when the cut adds information — a new subject, space, state, viewpoint, or time. If
only the framing needs to change, move the camera instead.

**Camera motion is written as natural English inside the sentence**, never stacked as labels at
the end. Three dimensions: type, then amplitude, then speed. Omit amplitude and speed when
medium/normal:

```text
The camera pushes in with small amplitude at slow speed toward the folded letter in her hands.
The camera pans right with large amplitude at fast speed, revealing the open doorway.
The camera holds a static shot as the runner exits the frame.
```

The motion vocabulary is a closed set (Push In, Truck Left, Pedestal Up, Arc Shot, …) — the full
table is in `references/base-modes.md`. Use those words; invented camera terms do not land.

**Dialogue** uses stable speaker IDs and a fixed tag. The ID, the delivery, and the action go
*outside* `<d>`; only the language tag and the literal words go inside:

```text
The young woman with a quiet, breathy voice (S1) says: <d>[English] I get off at the next station.</d>
```

Preserve the user's exact wording and punctuation inside `<d>` — never translate or rewrite it.
Number speakers `(S1)`, `(S2)` by first vocal event; a speaker keeps its ID for the whole clip;
characters who never make a sound get no ID. Give a first-appearing speaker enough voice
description (age, pitch, timbre, pace, accent) to fix their identity.

**Text visible on screen** goes in double quotes, verbatim, untranslated:
`A red neon sign reading "营业中" glows above the doorway.`

Voiceover, group speech, and dialogue crossing a cut have their own required phrasings —
`references/base-modes.md`.

## Step 5 — check it before you emit it

Run down this list. These are the failures that quietly cost quality:

1. Field names spelled exactly, in order, each starting a line, blank line between.
2. Alignment instruction present and word-for-word if any `<Picture N>` is used; absent for T2VA.
3. `[Shot 1]` has no timestamp; every later shot has one; times strictly increase and all land
   inside the duration.
4. Shot numbers run 1, 2, 3 with no gaps.
5. Every `<d>` opens with `[Language]`, closes with `</d>`, and its speaker carries an `(Sx)`.
6. No dialogue or lyrics in the two audio fields.
7. `overall_soundscape` is not empty and not a restatement of the dialogue.
8. `non_diegetic_music` names instruments and tempo, or says `N/A`.
9. Camera motion appears somewhere — even "holds a static shot".
10. Under ~7000 characters total.

## Scope notes

- **Write everything in English**, including for a user writing in another language. The one
  exception is content inside `<d>` and text visibly rendered in the scene, which stay in their
  original language. H3 supports 11 dialogue languages stably: Arabic, Chinese, English, French,
  German, Italian, Japanese, Korean, Portuguese, Russian, Spanish.
- **Be concrete, not evaluative.** "Beautiful", "epic", "high quality" do nothing. Materials,
  colors, physical state, and specific sounds do.
- **There is no negative prompt.** H3 exposes no negative-prompt input in any local runtime. To
  exclude something, state the positive instead — "the camera holds a static shot", not
  "no camera shake".
- **Do not pad to a word count.** Base-mode bodies land naturally around 150–400 words; Ref2VA
  `detailed_description` runs 350–500. Cover the timeline, then stop.

## References

- `references/base-modes.md` — full T2VA / I2VA / FL2VA / L2VA spec: the three alignment
  sentences, the camera-motion table, voiceover and cross-cut dialogue rules, four worked
  examples straight from MiniMax's guide.
- `references/reference-mode.md` — Ref2VA: the six sections, the `<Subject>` / `<Picture>` /
  `<Video>` / `<Audio>` labelling system, task-type prefixes, retention markers, worked example.
- `references/runtime.md` — everything that is not prompt text: checkpoints, ComfyUI node and
  file layout, the SGLang HTTP payload, resolutions, the frame-count grid, reference limits,
  licensing. Read only to answer a direct question.

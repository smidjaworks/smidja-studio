+++
id = "forge.h3"
kind = "model rules"
target = "writer"
title = "variations: MiniMax H3's rules"
hint = "How an H3 video prompt is written."
+++
# MiniMax H3 output contract

Each variation prompt targets MiniMax H3 (Hailuo 3.0), the open-weight video+audio
model. H3 does **not** take a free-form sentence — it takes a structured document
with named fields, generating video and stereo audio together in one pass. Use this
contract for short T2VA (text-to-video-audio) clips of the varied subject.

(Derived from the repo's `minimax-h3-prompt` skill; that skill is the source of
truth, and its `references/` cover keyframe and reference modes this contract omits.)

## Structure — three named fields, in this exact order

Each variation's prompt is a T2VA document: three fields, each starting its own
line, separated by a blank line, in exactly this order. Field names are literal —
lowercase, underscores, colon — never renamed, reordered, or omitted.

```text
integrated_multimodal_description: [Shot 1] <style>, <shot size> ...

overall_soundscape: ...

non_diegetic_music: ...
```

## What goes in each field

- **`integrated_multimodal_description`** — the body. Everything the camera sees and
  everything that happens in the world: style, composition, the subject, its action,
  camera motion, and any sound whose source is on screen. `[Shot 1]` opens with the
  **style then the initial composition** and carries no timestamp. Budget 3–5 seconds
  per shot; default an 8-second clip to one or two shots. Any later shot opens with a
  cut time formatted `At MM:SS.mmm,` (zero-padded, three decimals), strictly
  increasing, landing at least ~1s before the end. Write camera motion as natural
  English inside the sentence ("the camera pushes in slowly"), never as trailing
  labels.
- **`overall_soundscape`** — 1–4 sentences. Ambience, physical-action sounds, and
  non-verbal human sounds: wind, footsteps, fabric, impacts, breathing. Never repeat
  dialogue or on-screen music here. `N/A` only for deliberate silence.
- **`non_diegetic_music`** — 1–3 sentences. Score only the audience hears; name
  instrumentation, tempo, and dynamic change ("sparse piano at a slow tempo, joined
  by sustained low strings that swell then cut"), not mood words. `N/A` when there is
  no score.

## Rules

- **Write everything in English**, except text visibly rendered in the scene, which
  stays in its original language inside double quotes.
- **Be concrete, not evaluative.** "Beautiful", "epic", "high quality" do nothing;
  materials, colours, physical state, and specific sounds do.
- **There is no negative prompt.** To exclude something, state the positive instead —
  "the camera holds a static shot", not "no camera shake".
- **Do not pad.** A base-mode body lands naturally around 150–400 words. Cover the
  timeline, then stop. Keep the whole document under ~7000 characters.

Here the varied subject is what changes between clips; the style, framing, and
soundscape wording stay consistent across the batch so the set reads as one piece.


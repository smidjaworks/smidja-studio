# Full-reference mode — Ref2VA

Spec for reference-driven generation: any mix of reference images, videos and audio, plus
editing or continuing an existing clip. Condensed from MiniMax's
`docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`; the worked example is reproduced unchanged.

Ref2VA runs on the **`ref2va`** checkpoint — different weights from the base modes. In ComfyUI
it is the `MiniMaxH3ReferenceToVideo` node.

Shot syntax, camera vocabulary, speaker IDs, `<d>` dialogue and the two audio fields are
**identical to base mode** — see `base-modes.md`. This file covers only what differs.

## Structure — six sections, this order

| Section                | Purpose                                                    |
| ---------------------- | ---------------------------------------------------------- |
| `subject_definitions`  | defines referenced content and its labels                  |
| `summary`              | task type, target video, main reference relationships      |
| `retention_analysis`   | how each reference is preserved, transferred, or reused    |
| `detailed_description` | visuals, actions, shots, sound, dialogue in playback order |
| `overall_soundscape`   | ambience and physical sounds                               |
| `non_diegetic_music`   | audience-only score                                        |

Nothing precedes `subject_definitions:`. There is no alignment instruction in this mode —
frame anchoring is expressed through the labels instead.

Note the main body field is called **`detailed_description`**, not
`integrated_multimodal_description`. Using the base-mode name here is a silent format error.

## Section 1 — `subject_definitions`

Four label types. Once a label is assigned, its meaning is fixed across all six sections.

| Label         | Meaning                                                                                           |
| ------------- | ------------------------------------------------------------------------------------------------- |
| `<Subject N>` | visible content abstracted from references, reusable or modifiable in the target                  |
| `<Picture N>` | a reference image acting as a concrete target frame or shot-planning anchor                       |
| `<Video N>`   | a reference video providing an edit source, continuation point, or whole-video temporal structure |
| `<Audio N>`   | an audio signal that is copied or referenced                                                      |

One line per item. State what the label denotes, its reference role, and the features to follow.

**`<Subject N>`** covers people, animals, objects, scenes, backgrounds, environments, clothing,
props, interfaces, effects, styles, actions, expressions, poses — any *content unit* used in the
target, as opposed to the source file itself. One subject may draw on several assets, and one
asset may yield several subjects.

```text
<Subject 1> is the young woman in <Picture 1>, with long dark hair, a blue cardigan, and a thin silver necklace.
<Subject 1> is the woman whose appearance comes from <Picture 1> and whose walking motion comes from <Video 1>.
```

**`<Picture N>`** gets its own standalone entry **only** when the image itself is a frame anchor
— a shot's first frame, keyframe, last frame, edited keyframe, or composition anchor:

```text
<Picture 2> is the first frame of [Shot 1], showing a woman seated beside a café window.
<Picture 3> is a storyboard reference for [Shot 1] and [Shot 2], defining their viewpoint, subject placement, and shot order.
```

If an image only defines a character, scene, costume or style, do **not** give it its own line —
cite it inside the `<Subject N>` definition it supports.

**`<Video N>`** is reserved for whole-video relationships: editing an original, continuing from
its end, or referencing its camera movement, cuts, rhythm or temporal structure.

```text
<Video 1> is the source video for the target video edit.
```

A person, object, scene, action or effect reused *from* a reference video is still a
`<Subject N>`. `<Video N>` names the asset or structural source; it does not replace subjects.

**`<Audio N>`** is a standalone audio asset, or the enabled synchronized track of a reference
video. Used for copying a signal, referencing a BGM style, referencing a speaker's timbre and
delivery, reusing dialogue/lyrics/SFX, or referencing beat, rhythm or continuity. When an
`<Audio N>` maps to a target speaker, reuse that speaker's global ID rather than inventing one:

```text
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).
```

`<Video N>` and `<Audio N>` are numbered independently — the same source file can be `<Video 1>`
and `<Audio 2>`. A reference video does not automatically get an `<Audio N>` just because the
file has sound; it gets one when its audio is actually used.

## Section 2 — `summary`

One short paragraph, opening with a bracketed task-type prefix:

```text
[reference generation] ...
[video editing + reference generation + audio reuse] ...
```

| Task type              | When                                                                                                                                   |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `keyframe completion`  | an image serves as a concrete frame anchor (first, key, last, edited keyframe)                                                         |
| `reference generation` | an image/video/audio guides a character, scene, style, action, camera or storyboard without being a concrete frame or an edited source |
| `video editing`        | an existing source video is directly modified                                                                                          |
| `video continuation`   | new content continues, extends, resumes or transitions from an existing source video                                                   |
| `audio reuse`          | the same audio signal is reused, in whole or part                                                                                      |
| `audio reference`      | only music style, timbre, dialogue/lyric content, SFX texture, beat or continuity is referenced                                        |

Combine multiple with ` + `, never repeating a type:
`[video continuation + keyframe completion]`, `[video editing + audio reuse]`.

The presence of a video or audio file does not by itself create a task type. A reference video
supplying only camera movement, cuts or rhythm is `reference generation`. Use `video editing` or
`video continuation` only when that video is actually edited or continued. When editing a source
video whose original audio stays audible, add `audio reuse`; when continuing one without copying
the signal, `audio reference`.

For video-editing tasks, the summary begins, immediately after the prefix, with the fixed line:

```text
The target video is an edited version of <Video 1>.
```

Use only labels already defined; introduce no new ones here.

## Section 3 — `retention_analysis`

One line per label, preserving the meaning set in `subject_definitions`. Markers are fixed
literal values.

Visual — `<Subject N>`, `<Picture N>`, `<Video N>`:

| Marker                | Meaning                                                                          |
| --------------------- | -------------------------------------------------------------------------------- |
| `fully_preserved`     | the defined role is fully preserved                                              |
| `partially_preserved` | still used, but some defined characteristics change or are only partly retained  |
| `attribute_transfer`  | referenced characteristics are transferred onto a different identifiable subject |
| `weak_reference`      | only broad similarity of style, category, composition or atmosphere              |

Audio — `<Audio N>`:

| Marker           | Meaning                                                                                                     |
| ---------------- | ----------------------------------------------------------------------------------------------------------- |
| `fully_copy`     | the complete source audio becomes the target's complete final track                                         |
| `partially_copy` | only part of the timeline or selected layers are copied, or sounds are added/removed/replaced after copying |
| `reference`      | not copied; only timbre, rhythm, music style, dialogue content or texture is referenced                     |
| `weak_reference` | only broad category or atmosphere similarity                                                                |

```text
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - ...
<Picture 2> ([Shot 1] first frame): fully_preserved - ...
<Video 1> (cut and pacing structure): weak_reference - ...
<Audio 1>: fully_copy - <Audio 1> is reused 1:1 as the target video's complete final audio track.
<Audio 2>: reference - the target speaker follows <Audio 2>'s voice timbre and measured delivery without copying the original signal.
```

Pick each marker *within the role already defined for that label*. New actions, backgrounds or
plot events added to the target are not losses of reference fidelity.

**Never write `(Sx)` in `retention_analysis`.** Speaker IDs belong in `subject_definitions` and
`detailed_description` only.

## Section 4 — `detailed_description`

Same shot-by-shot format as base mode, with three differences:

|                | Base mode                           | Full-reference                                                      |
| -------------- | ----------------------------------- | ------------------------------------------------------------------- |
| Body field     | `integrated_multimodal_description` | `detailed_description`                                              |
| Style opening  | after `[Shot 1]`                    | **one or two sentences before `[Shot 1]`**                          |
| Reference info | no labels                           | labels inserted at first appearance and wherever their role applies |
| Audio          | describes the target's own sound    | cites `<Audio N>` and states copy-vs-reference                      |

```text
The target video is in a cinematic, literary music-video style with soft lighting and a slightly desaturated color palette.
[Shot 1] The scene opens in a crowded urban street...
[Shot 2] At 00:09.000, the shot cuts to an extreme close-up...
```

Length: **350–500 English words** for generation tasks. Dialogue-dense content prioritizes
fitting the full spoken timeline over hitting a count. Video-editing descriptions scale with the
source clip and are exempt. A single shot does not justify a short description — distribute
detail across shots by their information load.

Make it genuinely detailed: per shot, establish composition, subject appearance and position,
environment and lighting, actions and state changes, camera movement, current sound, and the
points where referenced content actually appears or takes effect. A plot summary or a list of
reference relationships is the failure mode here.

At a subject's first clear appearance, describe its referenced characteristics, frame position
and current action. Reuse the label afterwards without redefining it.

Natural phrasings for frame anchors:

```text
the shot begins from <Picture 1>
the shot's keyframe corresponds to <Picture 2>
the shot ends on <Picture 3>
```

### Speakers with references

When a referenced subject physically speaks, keep both labels — `<Subject N>` identifies the
referenced subject, `(Sx)` the actual speaker:

```text
<Subject 2> (S1) turns toward the woman and says, <d>[English] Last summer, I went to my grandfather's house. He talked about you.</d>
```

Off-screen, keep the same form and mark it `off-screen`. A speaker not matching any defined
subject uses a stable voice description followed by `(Sx)`.

When words exist only as a cue inside directly reused BGM or a complete soundtrack, and no
person, character or narrator physically produces them, the audible source is `<Audio N>` — do
not invent an `(Sx)`:

```text
When <Audio 1> reaches the phrase <d>[English] I'm lonely lonely lonely lonely lonely I'm lonely</d>, <Subject 1> performs the corresponding hand gesture without becoming a separate speaker source.
```

When reference dialogue/narration/lyrics are directly reused, or the user asks for them to be
reperformed, preserve the exact source words and original language inside `<d>`. Write
`[unclear]` for unintelligible spans rather than guessing. Normalize punctuation to basic marks
(`,` `.` `?` `!`); strip tildes, emoji, bullets and decorative repetition. End statements,
questions and exclamations with `.`, `?` or `!` before `</d>`. When only timbre, rhythm, emotion
or delivery is referenced, do **not** carry the original dialogue over.

Assign `(Sx)` once, by order of actual vocal events in the target video, and reuse it at every
vocal event.

## Sections 5 and 6 — audio

Definitions are unchanged from base mode. When reference audio is used, state its copy-or-
reference relationship in the section matching the audible layer — ambience and effects in
`overall_soundscape`, audience-only score in `non_diegetic_music`. If one asset supplies both,
describe the relationship in each:

```text
overall_soundscape: The copied ambience layer from <Audio 1> continues throughout the target video.
non_diegetic_music: <Audio 2> is directly reused as the complete audience-only score.
```

Complete dialogue and lyrics go only inside `<d>` in `detailed_description` — never repeated in
these two sections.

## Worked example

```text
subject_definitions:
<Subject 1> is the coffee-shop environment in <Picture 1>, featuring an exposed brick wall, an orange tufted sofa with patterned pillows, a neon sign, and a wooden coffee table.
<Subject 2> is the fluffy white Samoyed in <Picture 2>, <Picture 3>, and <Picture 4>, with thick white fur, pointed ears, a dark nose, and a curved tail.
<Subject 3> is the young blonde woman in <Video 1>, with long blonde hair and a light-pink button-down shirt with rolled-up sleeves.
<Subject 4> is the young man in <Video 2>, with short wavy brown hair and a dark-grey hoodie with drawstrings.
<Audio 1> is the voice-timbre reference for <Subject 3> (S1), containing a spoken English vocal layer.

summary:
[reference generation + audio reference] The target video shows <Subject 3> eating a cookie in <Subject 1>. <Subject 4> enters with <Subject 2>, which lunges toward the cookie. The three-shot exchange uses <Audio 1> as the voice-timbre reference for <Subject 3> and ends with a canned audience laugh.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the exposed brick wall, orange tufted sofa, patterned pillows, neon sign, and wooden coffee table are retained.
<Subject 2> (appears in [Shot 1], [Shot 2]): fully_preserved - the Samoyed's thick white fur, pointed ears, dark nose, and curved tail are retained.
<Subject 3> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the blonde woman's identity, long hair, and light-pink shirt are retained.
<Subject 4> (appears in [Shot 1], [Shot 2]): fully_preserved - the young man's short wavy brown hair and dark-grey hoodie are retained.
<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 3> without copying the original signal.

detailed_description:
The target video uses a realistic multi-camera sitcom style with warm indoor lighting.
[Shot 1] A medium shot establishes <Subject 1>, the coffee shop with its exposed brick wall, orange tufted sofa, patterned pillows, neon sign, and wooden coffee table. <Subject 3> (S1), the young woman with long blonde hair and a light-pink button-down shirt with rolled-up sleeves, sits on the sofa holding a chocolate-chip cookie. From the left, <Subject 4>, the young man with short wavy brown hair and a dark-grey hoodie with drawstrings, enters holding the leash of <Subject 2>, the thick-furred white Samoyed with pointed ears, a dark nose, and a curved tail. The dog lunges toward the cookie and pulls the leash taut. <Subject 3> (S1) jerks her hand back and, using the clear youthful voice timbre referenced from <Audio 1>, exclaims with light annoyance, <d>[English] Hey! Watch your dog!</d> She closes her lips and guards the cookie while <Subject 4> pulls the dog back.
[Shot 2] At 00:03.000, the shot cuts to a close-up of <Subject 4> (S2), the young man in the dark-grey hoodie from Shot 1, sitting beside <Subject 3> on the sofa and holding <Subject 2> securely in his arms. <Subject 4> (S2) says in a casual young male voice with a playful tone and an easy conversational pace, <d>[English] He just likes cookies more than me.</d> He closes his mouth into an apologetic smile and strokes the dog's thick white fur.
[Shot 3] At 00:05.000, the shot cuts to a close-up of <Subject 3> (S1), the blonde woman in the light-pink shirt from Shot 1. Her annoyance softens as she looks toward the Samoyed. <Subject 3> (S1) replies in the same clear youthful voice referenced from <Audio 1> with an amused cadence, <d>[English] Well, he has good taste at least.</d> She smiles and raises the cookie in a small toast-like gesture. A classic canned audience laugh begins immediately after the line and continues through the final frame.

overall_soundscape:
Soft indoor coffee-shop room tone continues throughout the scene.

non_diegetic_music:
N/A
```

Two things to notice in that example. `<Video 1>` and `<Video 2>` appear only as provenance
inside subject definitions and get no standalone entry or retention line — correct, because
neither video is being edited or continued. And `<Picture 1>`–`<Picture 4>` likewise get no
standalone entries, because they define subjects rather than anchoring frames.

---
name: minimax-music3-prompt
description: >
  Translate a rough idea into a finished prompt pair for MiniMax Music 3.0, the
  open-weight text-to-music model, run locally in ComfyUI or through the MiniMax API.
  Use when the user wants a Music 3 prompt, says "music prompt" / "minimax music" /
  "music 3", or hands over an idea for a song, jingle, theme, game track, or lyrics
  they intend to generate with Music 3.
---

# MiniMax Music 3 prompt translator

Turn the user's rough idea into one finished Music 3 prompt. Music 3 does **not** take a
free-form sentence. Every generation is driven by **exactly two texts** with strictly
separated roles — tagged lyrics plus what MiniMax calls the *Structured Caption*:

- **Caption** — everything musical: genre, tempo, emotional arc, vocal performance, and a
  section-by-section arrangement. All musical control lives here, and the model follows it
  **over time**, not as one global tag.
- **Lyrics** — the words to be sung plus square-bracket section tags. Tags are executable
  directives that lay out the song's macrostructure; the text only carries the words and
  their emotional weight.

The split to remember: **lyrics carry what is sung; the caption carries how it is sung.**
Never mix the two — no quoted lyric lines in the caption, no mood words doing the
caption's job in the lyrics.

Paths in this file are relative to the skill directory.

## Output contract

Non-negotiable. Violating this is the main way to fail this skill.

- Emit **only** the finished prompt: two fenced code blocks, each preceded by a bare
  one-line label — `Caption` for the first block, `Lyrics` for the second, in that order.
  Nothing before the first label, nothing after the last block. No "here's your prompt",
  no explanation, no suggested settings.
- One exception to the "nothing after it" rule: if you had to pick a duration the user did
  not state, add **one** line after the last block naming what you assumed (`Assumed
  60 s — lyrics sized to finish near it.`). Lyric size is the duration control, so the
  user has to know which number they are locked to.
- Variants only when asked. Then: N caption+lyrics pairs, each pair preceded by a bare
  one-line label (`Variant A — acoustic take`) and nothing else.
- **Do not ask clarifying questions.** Pick sensible defaults and generate. Sole
  exception: the request names no subject at all.
- If the user asks a *question* about Music 3 (how tags work, why a track drifted),
  that is not a translation request — answer it in prose, using the references.

## Step 1 — fix the deliverable

The mode is decided by **what the user is putting in**, and it changes what you write.

| User supplies                   | Deliverable                                                                              |
| ------------------------------- | ---------------------------------------------------------------------------------------- |
| An idea only — mood, scene, use | Write both: fresh lyrics and a full caption                                              |
| Their own lyrics                | Keep the words **verbatim**; repair or insert section tags only; write the caption fresh |
| Lyrics plus a style hint        | Keep the words **verbatim**; repair tags; build the caption around the hint              |
| An instrumental track           | Tags-only lyric skeleton; caption declares instrumental and names the lead instrument    |

Supplied lyrics are never rewritten, translated, or "improved" — the tags are the only
thing you touch. Words inside the lyric lines belong to the user.

## Step 2 — size the song

Duration is an **upper bound**: the model ends naturally when the lyrics run out, so the
lyric set *is* the duration control. Default to **~60 s** when the user says nothing.

| Target  | Lyric set                                                                                                  |
| ------- | ---------------------------------------------------------------------------------------------------------- |
| ~30 s   | one `[verse]`, one `[chorus]`                                                                              |
| ~60 s   | `[intro]`, `[verse]`, `[chorus]`, `[verse]`, `[chorus]`, `[outro]`                                         |
| 2–3 min | add a `[pre-chorus]`, a `[bridge]`, and a varied final chorus                                              |
| 4–5 min | a full song: repeated sections with variation, a `[solo]` or `[instrumental]` break, a developed `[outro]` |

A five-minute song needs a full song's worth of sections and words. Do not promise five
minutes with two verses.

## Step 3 — write the caption

Full form is **three headings in a fixed order**, ~250–450 words. Each sub-item starts
its own line:

```text
Global Metadata
Basic Attributes: genre / subgenre, tempo; BPM and key only when truly wanted
Global Emotional Progression: the arc as a story — where it starts, peaks, resolves
Application Scenarios & Imagery: the scene the song belongs to
Sonics & Production Profile: stereo width, frequency balance, dynamics

Vocal Details
Vocal Gender & Timbre: always explicit — "Singer A (Female), a warm mezzo-soprano..."
Vocal Style: delivery and dynamics per section
Harmony/Backing Vocals: doubles, stacks, call-and-response — and where
Vocal FX: reverb, delay, saturation — in moderation, each placed

Arrangement
Instrument Lifecycle (Primary/Secondary): what anchors; what enters, exits, transforms
Groove & Foundation Progression: what the rhythm section does section by section
Embellishments, Textures & Spatial FX: risers, sweeps, reverb tails — only where relevant
```

Use the **compact form** for small or casual asks: a single paragraph (~40–80 words)
covering the same ground in the same order — genre and tempo, arc, vocal, instruments,
mix. MiniMax's own blog demos are written this way; see `references/captions.md`.

Three rules carry most of the quality:

1. **Vocals are explicit, or the track is declared instrumental** — omitting Vocal
   Details is the #1 cause of unwanted instrumental drift.
2. **The arrangement is a timeline, not an equipment list** — for every section, what
   enters, exits, changes, or intensifies.
3. **No invented precision** — an exact BPM or key is a commitment; a qualitative tempo
   ("driving", "unhurried") leaves the model room to be musical.

Performance vocabulary beats genre labels: write `instrument + role + technique`
("acoustic guitar, rhythm, fingerpicked with slides") and `voice + tone + delivery +
emotion` ("female voice, breathy tone, half-spoken delivery, wistful"). Technique words —
*legato, staccato, glissando, slides, palm-muted, brushed, side-chained* — land directly.

## Step 4 — write the lyrics

Tags: `[intro] [verse] [pre-chorus] [chorus] [post-chorus] [bridge] [instrumental]
[solo] [outro]`.

- **Each tag alone on its own line.** Text on the same line as a tag is *silently
  deleted* by the input contract: `[verse] Morning light...` loses the words.
- A tag steers only its own section; `[solo]` turns that section instrumental without
  changing the song's global genre.
- Numbering and freeform labels are tolerated (`[Verse 1]`, `[Hook]`, `[Guitar Break]`,
  `[Final Chorus]`, `[Bridge – softer]`) — official demos use them all. The own-line rule
  is the one non-negotiable.
- Keep lines short, roughly 6–12 syllables; long run-on lines get compressed awkwardly
  into the melody.

Full worked example and the instrumental skeleton: `references/lyrics.md`.

## Step 5 — check it before you emit it

1. Two blocks, `Caption` then `Lyrics`, labels bare, nothing else.
2. Caption has exactly three headings in order — or is a compact paragraph covering the
   same ground in the same order.
3. Vocal gender + timbre stated explicitly — or instrumental declared and the lead
   instrument named.
4. Arrangement reads as a timeline: per-section entries, exits, changes, density.
5. BPM/key present only when genuinely wanted.
6. No lyric lines quoted inside the caption.
7. No contradictions; explicit requirements survive the whole caption.
8. Caption ~250–450 words (compact ~40–80); lyric size matches the stated duration.
9. Every section tag alone on its own line; supplied lyrics untouched apart from tags.

## Scope notes

- **Write the caption in English**, including for a user writing in another language. The
  lyrics themselves stay in the song's language. Music 3 is strongest in English and
  Mandarin — the official demos cover both; treat other lyric languages as workable but
  less proven.
- **Be concrete, not evaluative.** "Beautiful", "epic", "high quality" do nothing.
  Instruments, roles, techniques, mix character do.
- **There is no negative prompt.** To exclude something, state the positive instead.
- **Tags and descriptions are generative control, not a guarantee.** Tempo, key,
  instrumentation, and structure can drift; the prompt steers, it does not lock.
- **Do not pad to a word count.** Cover the arc and the timeline, then stop.

## References

- `references/captions.md` — the caption in full: both forms, the heading-by-heading
  spec, the 18 style families, the fusion rule, and official example captions verbatim.
- `references/lyrics.md` — the tag set and its rules, duration sizing, worked lyric
  examples, the instrumental skeleton, freeform annotations.

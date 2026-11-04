+++
id = "forge.music"
kind = "model rules"
target = "writer"
title = "variations: MiniMax Music 3's rules"
hint = "How a song is written, with its own method and axes."
+++
# MiniMax Music 3 output contract

Each variation targets MiniMax Music 3, the open-weight text-to-music model. Music 3
does **not** take a free-form sentence: every song is driven by exactly two texts with
separate jobs.

- **Caption**: everything musical, meaning genre, tempo, emotional arc, vocal performance
  and the arrangement over time. The model follows it section by section.
- **Lyrics**: the words to sing plus square-bracket section tags. The tags lay out the
  song's structure; the words carry only what is sung.

Lyrics carry *what* is sung; the caption carries *how*. Never quote lyric lines in the
caption, and never put mood words in the lyrics to do the caption's job.

(Derived from the repo's `minimax-music3-prompt` skill; that skill is the source of
truth, and its `references/` hold the full caption form and the style families.)

## Method: fan one anchor into a batch of songs

The anchor is a musical idea for one game: a theme, a scene, a sound world. What stays
**locked** across the batch is the game's sound identity: the core instrument palette,
the production character and the cultural or genre frame. Copy those words into every
caption. What **varies** is the song's job and shape, taken from the axes below.

If the anchor is a rough idea, first settle the locked sound identity, then vary it.

## Axes for music

| Axis           | What changes                          | Examples                                                       |
| -------------- | ------------------------------------- | -------------------------------------------------------------- |
| Game moment    | where in the game it plays            | title screen, exploration, town, boss battle, victory, game over |
| Energy         | intensity and tempo feel              | unhurried, steady, driving, frantic                            |
| Mood arc       | where it starts, peaks, resolves      | calm to triumphant, tense to desperate, wistful throughout     |
| Lead           | which voice carries the melody        | erhu lead, solo piano, female alto vocal, choir, chiptune square |
| Vocals         | sung, choir, or none                  | instrumental, wordless choir, male baritone, duet              |
| Length         | how many sections the lyrics hold     | 10 s sting, 30 s loop, 60 s cue, 2–3 min song                  |
| Texture        | density and space                     | sparse and dry, lush and wide, lo-fi and warm                  |

A batch of eight touches at least four axes, and its songs differ in game moment or
energy, not only in instrument swaps.

## The caption

Write the **compact form**: one paragraph of about 50–110 words covering, in this order,
genre and tempo feel, the emotional arc, the vocal (gender, timbre, delivery) or the
words "pure instrumental, no vocals", the instruments with role and technique as a
timeline ("guzheng lead in rapid tremolo runs, joined by taiko on the downbeats at the
climax"), then the mix character. Write the caption in English.

- **Vocals are explicit, or the track is declared instrumental.** Leaving vocals out is
  the main cause of unwanted drift.
- **The arrangement is a timeline, not an equipment list.**
- **No invented precision.** Give BPM or key only when the anchor asks for them.
- **Be concrete, not evaluative.** "Epic" and "beautiful" do nothing; instruments,
  techniques and mix words do.
- **There is no negative prompt.** State the positive: "pure instrumental", not "no vocals"
  alone.

## The lyrics

Tags: `[intro] [verse] [pre-chorus] [chorus] [post-chorus] [bridge] [instrumental]
[solo] [outro]`.

- **Each tag alone on its own line.** Words on the same line as a tag are deleted by the
  model. Put each lyric line on its own line under its tag.
- Lines are short, about 6–12 syllables.
- The lyrics set the length: the song ends when they run out.
  - ~10–20 s: `[intro]` and `[outro]`
  - ~30 s: one `[verse]`, one `[chorus]`
  - ~60 s (default): `[intro] [verse] [chorus] [verse] [chorus] [outro]`
  - 2–3 min: add a `[pre-chorus]`, a `[bridge]` and a varied final chorus
- **Instrumental**: the lyrics are a skeleton of tags only, one per line, for example
  `[intro]`, `[instrumental]`, `[solo]`, `[instrumental]`, `[outro]`, and the caption
  declares the track instrumental and names the lead instrument.
- **The user's own lyrics** (the anchor holds them): keep every word verbatim in every
  variation, only repair or insert tags; vary the caption around them.

Lyrics stay in the song's language; Music 3 is strongest in English and Mandarin.


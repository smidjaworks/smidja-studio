# Lyrics reference

The lyrics input carries the words to be sung plus the section tags that lay out the
song's macrostructure. Tags are executable directives, not labels — the model's input
contract acts on them.

## The tag set

| Tag              | Role                                       |
| ---------------- | ------------------------------------------ |
| `[intro]`        | opening, usually instrumental              |
| `[verse]`        | story sections, lower energy               |
| `[pre-chorus]`   | the build into the chorus                  |
| `[chorus]`       | the hook, highest energy                   |
| `[post-chorus]`  | instrumental or vocal tail after a chorus  |
| `[bridge]`       | contrast section before the finale         |
| `[instrumental]` | a section with no words                    |
| `[solo]`         | an instrumental feature for one instrument |
| `[outro]`        | the ending                                 |

Numbering and freeform labels are tolerated and appear throughout MiniMax's official
demos: `[Verse 1]`, `[Chorus 2]`, `[Final Chorus]`, `[Hook]`, `[Guitar Break]`,
`[All in Chorus]`, `[Breakdown to drums-Chorus]`, `[Bridge – softer]`, and even
parenthesized `(Verse 1)`. Use them when they add intent. The one non-negotiable is below.

## Hard rules

1. **Each tag alone on its own line.** Text on the same line as a tag is *silently
   deleted* by the input contract — `[verse] Morning light filtering through the pine`
   loses the words entirely. This is the #1 lyrics failure.
2. **A tag changes only its own section.** A `[solo]` turns that section instrumental
   without replacing the song's global genre — that is the caption's job.
3. **Structure is guidance, not a guarantee.** Tags steer the layout; the model composes
   freely within it.
4. **Duration is an upper bound.** The model ends the song naturally when the lyrics run
   out. Short lyrics make short songs; a five-minute song needs a full song's worth of
   sections and words.

## Duration sizing

| Target  | Lyric set                                                                                     |
| ------- | --------------------------------------------------------------------------------------------- |
| ~30 s   | one `[verse]`, one `[chorus]`                                                                 |
| ~60 s   | `[intro]`, `[verse]`, `[chorus]`, `[verse]`, `[chorus]`, `[outro]`                            |
| 2–3 min | add a `[pre-chorus]`, a `[bridge]`, and a varied final chorus                                 |
| 4–5 min | repeated sections with variation, a `[solo]` or `[instrumental]` break, a developed `[outro]` |

Repeat-with-variation beats copy-paste: an official demo writes its final chorus as
`[Final Chorus – softer / layered]` with rewritten lines, and another lifts the last
chorus a third time with new words. The model follows the variation.

Keep lyric lines short — roughly 6–12 syllables. Long run-on lines get compressed
awkwardly into the melody.

## Worked example

The official prompting guide's example, verbatim:

```text
[intro]

[verse]
Morning light filtering through the pine
Every quiet street is yours and mine

[pre-chorus]
Hold your breath, the sky is opening

[chorus]
We are made of sound and time

[outro]
```

Blank lines around sections are the house style of the official examples; use them.

## Instrumental skeleton

Even for an instrumental track, keep the lyrics input: the section skeleton still shapes
phrasing and section timing. Emit tags only — the caption carries all musical content,
declares the track instrumental, and names the lead instrument:

```text
[intro]

[verse]

[chorus]

[verse]

[chorus]

[outro]
```

Do not strip the lyrics input to an empty or placeholder string.

## What tags do not do

- They do not change the global genre or tempo — that lives in the caption.
- They do not guarantee exact section timing or count — the model composes within them.
- They carry no musical control at all; a `[chorus]` tag cannot make a chorus "bigger".
  Density, instrumentation, and dynamics per section belong in the Arrangement heading.

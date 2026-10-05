# Caption reference

Everything musical lives in the caption. This file is the full spec: the two forms, the
heading-by-heading contract, the style-family vocabulary, and official example captions
verbatim from MiniMax's caption library and blog demos.

## The two forms

| Form                    | Length         | Use when                                                                                        |
| ----------------------- | -------------- | ----------------------------------------------------------------------------------------------- |
| Full — three headings   | ~250–450 words | The user wants control, or the ask is rich: genre fusion, a story arc, specific instrumentation |
| Compact — one paragraph | ~40–80 words   | Small or casual asks; singles, jingles, short game loops                                        |

Both forms cover the same ground in the same order: attributes → arc → scene → mix →
vocals → arrangement. The compact form collapses the headings into flowing prose.
MiniMax's blog demos are compact; its official caption library is full-form.

## Full form: the three headings

The headings are literal — `Global Metadata`, `Vocal Details`, `Arrangement` — in that
order, with sub-items as `Name: text` lines underneath each.

### 1. Global Metadata

- **Basic Attributes** — genre + subgenre, tempo. Key/scale only when truly wanted:
  `bpm is 122. key is G, and scale is minor. Disco / Funk Pop.` A range or a qualitative
  tempo ("driving", "unhurried") leaves musical room; invented precision does not.
- **Global Emotional Progression** — the arc **as a story**: where it starts, where it
  peaks, how it resolves. Tension → release → breath → peak beats a static description.
- **Application Scenarios & Imagery** — the scene the song belongs to: a night drive, a
  dimly lit room, a rooftop countdown, a boss fight. A scene anchors mood better than a
  pile of adjectives.
- **Sonics & Production Profile** — mix character: stereo width, frequency balance,
  dynamics (polished/compressed ↔ natural/uncompressed).

### 2. Vocal Details

The most overlooked and most failure-prone section. **Vocal gender and timbre must be
stated explicitly** — omitting it is the #1 cause of unwanted instrumental drift.

- **Vocal Gender & Timbre** — always explicit: `Singer A (Female), a warm mezzo-soprano
  with a breathy low register.`
- **Vocal Style** — delivery and dynamics per section: soft close-mic in the verse,
  belted in the chorus.
- **Harmony/Backing Vocals** — doubles, stacked harmonies, call-and-response, and where
  each appears.
- **Vocal FX** — in moderation: reverb, delay throws, saturation; each one placed.
- **For instrumental music**: explicitly declare it instrumental and name the instrument
  carrying the lead melody.

### 3. Arrangement

A timeline, not an equipment list. Write what enters, exits, changes, or intensifies in
every section; keep instrument behavior continuous across the song.

- **Instrument Lifecycle (Primary/Secondary)** — what anchors from start to finish; what
  enters, exits, or transforms along the way.
- **Groove & Foundation Progression** — the rhythmic foundation section by section: what
  the drums do in the verse, what drops in the chorus, what pulls back in the bridge.
- **Embellishments, Textures & Spatial FX** — risers, sweeps, ear candy, reverb tails;
  only where relevant.

## Writing rules

1. **Do not fabricate precision.** Exact BPM and key are commitments. Use them only when
   the user truly wants them.
2. **Never contradict yourself silently.** Vocal gender, mandatory instruments, tempo
   bounds, and exclusions must survive across the entire caption.
3. **Conflict priority** when things clash: explicit requirements > section-tag
   directives (within their section) > caption implications > genre defaults.
4. **Write an energy arc.** A caption that reads as a story — tension, release, respite,
   climax — generates better structure than a static list.
5. **Keep lyric content out of the caption.** The caption describes the music; the words
   live in the lyrics input.
6. **Performance vocabulary over genre labels.** `instrument + role + technique`
   ("acoustic guitar, rhythm, fingerpicked with slides") and `voice + tone + delivery +
   emotion` ("female voice, breathy tone, half-spoken delivery, wistful"). MiniMax notes
   Music 3 was trained to recognize performance detail, and responds to playing-technique
   words: *slides, legato, staccato, palm-muted, brushed, side-chained*. Prompts written
   like a producer's arrangement notes — full sentences, performance detail — beat short
   comma-separated tag lists.

## The 18 style families

The official library organizes ~1,000 reference captions into 18 families. They are a
word map for naming styles the way the library does — **not** the model's limits. Any
style you can describe is fair game, and `emotional, epic, dark, modern, cinematic` are
modifiers, not genres.

| Family                       | Scope                                                                |
| ---------------------------- | -------------------------------------------------------------------- |
| general-pop-ballad           | Pop, contemporary pop, pop ballad, general emotional songs           |
| dance-pop-disco-funk         | Dance-pop, nu-disco, funk-pop, disco revival, groove pop             |
| club-edm-house-trance        | EDM, house, trance, hardstyle, dubstep, techno, festival             |
| electronic-synth-ambient-pop | Synth-pop, electropop, dream pop, ambient pop, darkwave, retrowave   |
| modern-rnb-neo-soul          | Contemporary/alt R&B, neo-soul, trap soul                            |
| hip-hop-rap                  | Hip-hop, rap, trap, drill, lo-fi hip-hop, melodic rap                |
| soul-blues-gospel            | Soul, blues, blues rock, gospel, worship                             |
| jazz-swing-big-band          | Vocal jazz, jazz ballad, big band, swing, bossa nova, lounge         |
| traditional-vocal-stage      | Crooner, doo-wop, a cappella, musical theater, cabaret               |
| pop-alternative-rock         | Pop rock, alternative, indie rock, arena rock, J-rock, punk          |
| metal-heavy-rock             | Metalcore, power/symphonic metal, nu-metal, hard rock                |
| contemporary-folk-acoustic   | Indie folk, folk pop, singer-songwriter, modern acoustic pop         |
| roots-traditional-global     | Traditional folk, Celtic, Chinese traditional, reggae, global fusion |
| country-americana            | Country, Americana, bluegrass, country rock, rockabilly              |
| cinematic-pop-ballad         | Cinematic pop, orchestral pop songs, soundtrack-style vocal ballad   |
| cinematic-orchestral-epic    | Film score, trailer, epic choir, symphonic soundtrack                |
| east-asian-modern            | Mando/C/Canto/J-pop with electronic, R&B, dance or rock production   |
| east-asian-ballad-heritage   | East Asian ballads, guofeng pop, acoustic/orchestral East Asian pop  |

## Fusion

Fusing two styles works, but only when the caption commits to it: **name both styles
explicitly** and state how the two palettes share the arrangement — which instrument
carries the motif, which palette swells underneath, how the groove is split. "Cinematic
orchestral with Chinese folk instrumentation" with the erhu carrying the motif and taiko
sharing the groove with a modern kit; not "a blend of orchestra and Chinese music".

## Full-form examples (verbatim from the official caption library)

### Disco / Funk Pop — 122 BPM, G minor, female vocal

```text
Global Metadata
Basic Attributes: bpm is 122. key is G, and scale is minor. Disco / Funk Pop.
Global Emotional Progression: The track launches immediately with high-energy confidence
and a celebratory atmosphere, maintaining a consistent, driving momentum through the
verses. The emotional intensity peaks during the choruses with an exuberant, dance-floor
release, while the bridge offers a brief, slightly more atmospheric respite before surging
back into a final, triumphant climax that sustains the upbeat vibe to the very end.
Application Scenarios & Imagery: A vibrant night-time cityscape with neon lights, a
retro-themed dance party, or a feel-good montage in a film depicting freedom and
self-expression.
Sonics & Production Profile: The mix is polished and high-fidelity with a wide stereo
image, placing the rhythm section centrally while spreading brass and synth elements
across the field. The frequency response is bright and punchy, emphasizing the crisp highs
of the percussion and the warmth of the bass, with a heavily compressed dynamic profile
typical of modern dance-pop to ensure constant loudness and impact.

Vocal Details
Vocal Gender & Timbre: Singer A (Female). The vocalist possesses a clear, bright, and
powerful mezzo-soprano timbre with a slight edge that cuts through the dense arrangement.
Vocal Style: The performance is energetic and assertive, utilizing a clean pop delivery
with strong rhythmic phrasing that locks tightly with the funk groove. The singer employs
dynamic belting in the choruses to convey confidence, while adding playful ad-libs and
runs in the transitions to enhance the lively character.
Harmony/Backing Vocals: Multi-tracked backing vocals appear prominently in the choruses,
providing rich, layered harmonies that thicken the texture. Call-and-response patterns are
utilized between the lead and background layers, particularly in the post-chorus sections,
adding depth and a communal feel.
Vocal FX: The lead vocal is treated with moderate reverb and delay to create space without
losing presence. Subtle pitch correction ensures a pristine pop sheen, while occasional
doubling effects are applied to specific phrases in the chorus to enhance power.

Arrangement
Instrument Lifecycle (Primary/Secondary): Primary: A funky, melodic electric bass line
drives the song from start to finish, serving as the central hook and harmonic anchor.
Secondary: A tight drum kit with a prominent snare and crisp hi-hats establishes the disco
groove immediately. Rhythmic electric guitar chops enter early, adding percussive texture.
Bright synthesizer stabs and lush pads fill out the harmonic spectrum, while a vibrant
brass section (trumpets, saxophones) punctuates the choruses and instrumental breaks with
punchy hits.
Groove & Foundation Progression: The foundation is built on a classic four-on-the-floor
kick pattern paired with a syncopated bass line and off-beat guitar strums. The energy
remains high throughout, but the density increases in the choruses with the addition of
the full brass section and layered synths. The bridge strips back to bass, drums, and
atmospheric keys before rebuilding tension for the final explosive chorus.
Embellishments, Textures & Spatial FX: Transition sweeps and risers are used to build
tension into the choruses. Short, sharp brass stabs act as rhythmic accents. Background
vocal shouts and ad-libs are panned wide to enhance the stereo width. Reverb tails on the
snare and synth pads create a sense of a large, open performance space.
```

### Acoustic Folk / Mandopop Ballad — 146 BPM, Bb major, male vocal

```text
Global Metadata
Basic Attributes: bpm is 146. key is Bb, and scale is major. Acoustic Folk / Mandopop
Ballad.
Global Emotional Progression: The piece opens with a solitary, contemplative mood
established by sparse instrumentation. As the arrangement gradually thickens with the
introduction of rhythm and harmony, the emotion shifts from quiet introspection to a
gentle, swelling yearning. The track maintains a consistent, tender melancholy throughout,
resolving into a peaceful, fading conclusion that mirrors the initial solitude.
Application Scenarios & Imagery: A dimly lit room at night, a moment of quiet reflection
beside a window, or a scene depicting slow passage of time in a historical drama.
Sonics & Production Profile: The soundstage is intimate and centered, prioritizing clarity
and warmth over width. The frequency response is dominated by rich mid-range tones from the
acoustic guitar and vocals, with a soft, rounded low end. The dynamic aesthetic is natural
and uncompressed, allowing for subtle breath noises and string textures to remain audible,
creating an organic listening experience.

Vocal Details
Vocal Gender & Timbre: Singer A (Male). The vocalist possesses a warm, slightly breathy
baritone timbre that conveys vulnerability and sincerity.
Vocal Style: The performance is characterized by a soft, storytelling delivery with minimal
vibrato. The singer maintains a restrained dynamic range, focusing on emotional nuance
rather than power, with a slight increase in intensity during the later repetitions of the
melodic phrase to reflect growing urgency.
Harmony/Backing Vocals: Subtle, low-register self-harmonies appear during the latter half
of the vocal phrases, adding depth and a choral texture without overpowering the lead
line. These layers are mixed quietly to enhance the atmospheric quality.
Vocal FX: The vocal is treated with a moderate amount of plate reverb to create a sense of
space and intimacy, accompanied by a very subtle delay that trails off quickly, enhancing
the lingering emotional effect.

Arrangement
Instrument Lifecycle (Primary/Secondary): Primary: A steel-string acoustic guitar plays a
finger-picked arpeggio pattern, serving as the harmonic and rhythmic backbone from the
very beginning to the end of the track. Secondary: A clean electric bass enters shortly
after the first vocal phrase, providing a warm, sustained low-end foundation that supports
the chord changes. A soft, brushed drum kit joins in the second half of the song, adding a
gentle pulse without disrupting the calm atmosphere.
Groove & Foundation Progression: The track begins without percussion, relying solely on the
guitar's rhythmic picking to establish tempo. When the drums enter, they utilize a light
kick and soft snare brush pattern, maintaining a laid-back groove that supports the vocal
melody rather than driving it aggressively. The bass locks in with the kick drum to
solidify the harmonic progression once introduced.
Embellishments, Textures & Spatial FX: Occasional high-frequency synth pads or string
swells appear faintly in the background during the chorus sections, adding an ethereal
layer that expands the sonic space. There are no abrupt transitional effects; instead, the
arrangement evolves through the gradual addition and subtraction of instrumental layers to
shape the song's dynamics.
```

### Vocal Jazz / Jazz Ballad — 62 BPM, Bb major, female vocal

```text
Global Metadata
Basic Attributes: bpm is 62. key is Bb, and scale is major. Vocal Jazz / Jazz Ballad.
Global Emotional Progression: The piece opens with a tender, intimate atmosphere that feels
like a private confession. As the arrangement gradually thickens with the entrance of the
rhythm section, the emotion swells into a poignant, cinematic crescendo during the middle
sections, before receding back to a fragile, solitary state for the outro, leaving a
lingering sense of bittersweet resolution.
Application Scenarios & Imagery: A dimly lit jazz club late at night, a scene of quiet
reflection in a film noir, or a moment of saying goodbye at a harbor during twilight.
Sonics & Production Profile: The production favors a warm, organic soundstage with a
natural room ambience that places the listener close to the performers. The frequency
response is rich in the mid-range to highlight the vocal and piano warmth, while the
dynamic range is preserved to allow for significant swells in intensity without heavy
compression, creating a highly breathable listening experience.

Vocal Details
Vocal Gender & Timbre: Singer A (Female). The vocalist possesses a smoky, breathy alto
texture with a velvety smoothness that conveys deep intimacy.
Vocal Style: The performance begins with a soft, almost whispered delivery that emphasizes
vulnerability. As the song progresses, the singer employs a more resonant, chest-voice
projection with controlled vibrato during the emotional peaks, before returning to a
delicate, airy falsetto-like quality in the final lines.
Harmony/Backing Vocals: No distinct backing vocals are present; the focus remains entirely
on the solo lead performance.
Vocal FX: The vocal is treated with a lush, long-tail plate reverb that enhances the
spacious, nocturnal atmosphere, along with subtle compression to maintain presence during
the dynamic shifts from whisper to belt.

Arrangement
Instrument Lifecycle (Primary/Secondary): Primary: A grand piano serves as the harmonic and
melodic anchor throughout the entire track, providing arpeggiated figures in the intro and
shifting to fuller, rhythmic chord voicings as the arrangement builds. Secondary: An upright
bass enters shortly after the first verse, offering a warm, walking line that grounds the
harmony. A brushed drum kit joins in the second section, adding a soft, swishing texture
that evolves into a slightly more defined swing feel during the climax. A muted acoustic
brass instrument (likely a flugelhorn or trumpet) enters during the bridge and final
chorus, playing lyrical counter-melodies that weave around the vocal line.
Groove & Foundation Progression: The track begins without percussion, relying solely on the
rubato feel of the piano. When the groove establishes, it is driven by a light,
brush-on-snare pattern and a steady upright bass pulse, maintaining a slow, swaying 4/4
time signature. The energy subtly increases in the bridge as the brass enters, adding
weight to the rhythm before the instruments drop out one by one in the outro, returning to
the sparse piano-only texture.
Embellishments, Textures & Spatial FX: Subtle cymbal swells and soft hi-hat accents provide
transitional markers between sections. The acoustic brass instrument acts as a textural
embellishment, adding a layer of melancholic color in the upper register during the song's
emotional peak. The overall spatial mix places the piano slightly left, the bass
center-low, and the brass slightly right, creating a balanced, live-room stereo image.
```

### Cinematic Orchestral / Epic Chinese Folk Fusion — 128 BPM, Eb minor, male + choir

```text
Global Metadata
Basic Attributes: bpm is 128. key is Eb, and scale is minor. Cinematic Orchestral / Epic
Chinese Folk Fusion.
Global Emotional Progression: The piece opens with a solitary, mournful atmosphere that
establishes a sense of ancient vastness. It gradually builds tension through rhythmic
layering, exploding into a heroic and triumphant anthem during the choruses. The bridge
offers a brief, contemplative respite before surging into a final, massive climax that
resolves with a lingering, majestic echo.
Application Scenarios & Imagery: Ideal for historical epic film trailers, video game battle
sequences set in ancient landscapes, or dramatic montages depicting natural grandeur and
human resilience. The imagery evokes sweeping mountain ranges, turbulent rivers, and
large-scale ceremonial gatherings.
Sonics & Production Profile: The production features an expansive, wide soundstage with
deep spatial depth, simulating a large concert hall or open canyon. The frequency response
is full-range, characterized by booming low-end percussion and crisp, bright highs from the
plucked strings and cymbals. The dynamic aesthetic shifts from highly breathable and
intimate in the intro to heavily compressed and wall-of-sound dense in the climactic
sections.

Vocal Details
Vocal Gender & Timbre: Singer A (Male). The vocalist possesses a powerful, resonant
baritone with a slightly gritty texture capable of sustaining high-intensity notes. His
timbre conveys both storytelling intimacy and commanding authority.
Vocal Style: The performance begins with a restrained, narrative delivery that emphasizes
lyrical clarity. As the arrangement intensifies, the style evolves into a forceful, belting
technique with strong vibrato, particularly in the choruses where the emotional weight
peaks. The delivery remains clean but aggressive, matching the epic scale of the
instrumentation.
Harmony/Backing Vocals: Massive, multi-tracked choir harmonies enter during the choruses
and the final climax, providing a broad, anthemic backdrop that reinforces the lead vocal's
melody. These backing layers are mixed wide to create a sense of a large crowd or army
chanting in unison.
Vocal FX: The lead vocal is treated with a moderate amount of plate reverb to enhance
presence without losing intelligibility. In the choruses, a subtle delay is added to the
tail end of phrases to accentuate the rhythmic drive. The choir layers feature a longer
hall reverb to blend them into the orchestral background.

Arrangement
Instrument Lifecycle (Primary/Secondary): Primary: A traditional bowed string instrument
(resembling an Erhu) carries the main melodic motif throughout the track, appearing in the
intro, bridging sections, and soaring over the chorus. It is supported by a modern
orchestral string section that provides harmonic swells and rhythmic ostinatos. Secondary:
A distinct plucked string instrument (resembling a Pipa or Guzheng) adds rapid, percussive
arpeggios during the verses and pre-choruses, driving the momentum. Synthesizer pads enter
subtly in the background to thicken the texture, while a deep sub-bass synth anchors the
low frequencies during the heavy choruses. Keyboard instruments provide harmonic support
with piano chords in the quieter sections and synthesized brass stabs in the climaxes.
Groove & Foundation Progression: The rhythm section begins with sparse, atmospheric
percussion hits. A steady, driving drum beat featuring taiko-style drums and modern
kick/snare patterns enters at the first verse, establishing a marching pulse. This groove
intensifies in the choruses with the addition of crashing cymbals and complex tom fills,
creating a sense of urgency and power. The percussion drops out briefly in the bridge for
dynamic contrast before returning with maximum force for the finale.
Embellishments, Textures & Spatial FX: Wind sound effects and reverse cymbal swells are
used as transitional elements between sections to heighten anticipation. Occasional gong
strikes punctuate key structural moments, adding a ceremonial feel. Atmospheric noise
textures, such as distant wind or rushing water, are layered low in the mix to reinforce
the thematic imagery of nature and vastness.
```

## Compact examples (verbatim from MiniMax's blog demos)

- `Classic Shanghai jazz / soul with gentle lo-fi warmth. Tender, nostalgic verses unfold
  into a softly radiant chorus, led by an intimate female vocal with restrained phrasing,
  supported by mellow piano, upright bass, brushed drums, warm brass accents, and a
  vintage room-like mix.`
- `Progressive house / EDM, 126 BPM, B-flat major. Reflective and nostalgic verses rise
  into a cathartic, euphoric chorus, with a smooth breathy male tenor, pulsing
  side-chained synths, punchy club bass, crisp drums, and wide hall reverb.`
- `Anthemic stadium pop rock, 132 BPM, E major. Airy, buoyant verses build into an
  adrenaline-filled chorus, with a powerful female mezzo-soprano, soaring octave hooks,
  driving drums, wide guitars, shimmering ambience, and a brief weightless bridge.`
- `Warm Mandarin pop / traditional Chinese ballad, 74 BPM, A-flat major. Tender nostalgia
  opens into a celebratory chorus, with a mature male baritone-tenor, delicate guzheng,
  soft strings, gentle acoustic textures, expressive vibrato, and a natural live-room
  sound.`

Note what the compact form still does: names the vocal's timbre, lists every instrument
with its role or technique ("brushed drums", "side-chained synths", "soaring octave
hooks"), and ends on mix character. It is short, not thin.

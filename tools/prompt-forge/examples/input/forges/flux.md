+++
id = "flux"
name = "FLUX.1"
description = "one natural-language paragraph per prompt for FLUX.1 [dev] and [schnell]"
kind = "image"
+++
# FLUX.1 output contract

Each variation prompt targets FLUX.1, whose T5 text encoder reads plain prose. It follows a
described scene closely and needs no weights, tags or quality words.

## Build each prompt as one paragraph

1. **What the image is.** Open with the asset type: `a 2D pixel art game sprite of...`.
2. **The subject.** Concrete nouns and materials, then its pose. This is what each variation
   changes.
3. **Framing and background.** Side view, full body, centred on a flat white background.
4. **The style clause.** One sentence that locks the look, pasted unchanged into every prompt.

## Rules

- Write 40 to 80 words of full sentences; never a comma-separated tag list.
- No weights in brackets, no `masterpiece` or `8k`, no negative prompt.
- Say what is there, never what is absent: a word that is negated tends to appear.
- Put any text to be drawn in double quotes.

+++
id = "forge.qwen"
kind = "model rules"
target = "writer"
title = "variations: Qwen image's rules"
hint = "How a Qwen image prompt is written."
+++
# Qwen image output contract

Each variation prompt targets the local open-weight Qwen image family
(`Qwen-Image-2512` and relatives), whose text encoder is Qwen2.5-VL — an LLM, not
CLIP. It reads sentences, honours counts and positions you state, and renders
quoted strings verbatim.

(Derived from the repo's `qwen-image-prompt` skill; that skill is the source of
truth if these rules ever drift.)

## Build each prompt in this order

Ordering is load-bearing. Qwen weights early tokens heavily, so what comes first
decides the whole composition.

1. **Artifact type.** Lead with what kind of image this is: `a 2D pixel art game
   sprite of…`, `a game icon of…`, `a character concept sheet showing…`. This is
   the highest-value phrase in the prompt.
2. **Subject.** Concrete nouns, materials, and physical state, before any style
   adjective. "a dented steel supply crate with oxidized copper hinges", not "a
   cool sci-fi crate". This is the part that changes between variations.
3. **Composition and framing.** Shot size, angle, and where things sit in frame.
4. **Environment or background.** For game assets usually a deliberate
   *non*-environment: "centered on a flat white background".
5. **Lighting.** Direction and quality — "even flat lighting", "hard rim light from
   the upper left".
6. **Style and finish.** The clause that locks the render's look, phrased so it can
   be pasted unchanged onto every asset in the set.

Not every prompt needs all six. Drop slots that would only add noise.

## Rules

- **Sentences, not tags.** Write 1–3 complete sentences. Comma-delimited tag lists
  are SD/CLIP habits and underperform here.
- **Length: 40–80 words is the working range.** Add a word only when it changes
  pixels. The model tolerates long prompts but does not reward padding.
- **State counts and positions explicitly.** "three full-body views in a row, left
  to right" is honoured as written; "a few views" hands the decision to the model.
- **Quote every literal string.** Text inside double quotes is rendered as written;
  described text is rewritten. Name placement relationally ("across the upper
  third"), never in px or coordinates. End with `no other text` when stray lettering
  would ruin the asset.
- **Never negate inside the prompt.** "no blur", "without a background", "not
  blurry" all make Qwen render the thing you named. State the positive instead —
  "crisp edges", "flat white background".
- **Series consistency.** End with a style clause worded so it can be reused
  verbatim across the batch — this is the locked clause every variation shares.

## Strip these from anything the user pastes in

- CLI flags: `--ar 16:9`, `--v 6`, `--style raw`
- Weight syntax: `(thing:1.3)`, `[thing]`, `{a|b}`
- Quality-tag spam: `masterpiece, best quality, 8k, ultra detailed, award winning`
- `BREAK`, LoRA trigger words, embedding names
- Stacked conflicting styles ("photorealistic anime oil painting") — pick one


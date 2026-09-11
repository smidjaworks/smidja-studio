---
name: qwen-image-prompt
description: >
  Translate a rough idea into a finished prompt for local open-weight Qwen image models
  (Qwen-Image-2512, Qwen-Image-Edit-2511, Qwen-Image-Layered) run in ComfyUI or diffusers.
  Use when the user wants a Qwen image prompt, says "qwen prompt" / "prompt for qwen", or
  hands over an idea for a game sprite, icon, texture, concept art, UI art, or any image
  they intend to generate locally.
---

# Qwen image prompt translator

Turn the user's rough idea into one finished Qwen prompt. Target is the local open-weight
family (`Qwen-Image-2512` and relatives), whose text encoder is Qwen2.5-VL — an LLM, not CLIP.
It reads sentences, honors counts and positions you state, and renders quoted strings verbatim.

## Output contract

Non-negotiable. Violating this is the main way to fail this skill.

- Emit **only** the finished prompt, in a single fenced code block. Nothing before it, nothing
  after it. No "here's your prompt", no explanation, no summary of what you changed, no
  suggested settings, no negative prompt.
- Variants only when asked. Then: N fenced blocks, separated by a bare one-line label each
  (`Variant A — tighter framing`) and nothing else.
- **Do not ask clarifying questions.** Pick sensible defaults and generate. A cheap wrong prompt
  the user can iterate on beats a round-trip. Sole exception: the request names no visual
  subject at all.
- If the user asks a *question* about Qwen (settings, which model, why something failed), that
  is not a translation request — answer it normally in prose, using `references/runtime.md`.

## Method — build the prompt in this order

Ordering is load-bearing. Qwen weights early tokens heavily, so what comes first decides the
whole composition.

1. **Artifact type.** Lead with what kind of image this is: `a game icon of…`,
   `a character concept sheet showing…`, `a seamless tileable texture of…`,
   `cinematic key art of…`. This is the highest-value phrase in the prompt — it tells the model
   which layout grammar to use before it knows anything else.
2. **Subject.** Concrete nouns, materials, and physical state, before any style adjective.
   "a dented steel supply crate with oxidized copper hinges", not "a cool sci-fi crate".
3. **Composition and framing.** Shot size, angle, and where things sit in the frame.
4. **Environment or background.** For game assets this is usually a deliberate *non*-environment:
   "centered on a flat white background".
5. **Lighting.** Direction and quality — "even diffuse studio lighting", "hard rim light from
   the upper left".
6. **Style and finish.** The clause that locks the render's look. Keep it phrased so it can be
   pasted unchanged onto every asset in the same set.

Not every prompt needs all six. Drop slots that would only add noise.

## Rules

**Sentences, not tags.** Write 1–3 complete sentences. Comma-delimited tag lists are SD/CLIP
habits and underperform here.

**Length: 40–80 words is the working range.** A tight 31-word prompt has been measured beating
an 82-word one on composition accuracy. Add a word only when it changes pixels. The model
tolerates very long prompts; it does not reward padding.

**State counts and positions explicitly.** "three full-body views in a row, left to right:
front, three-quarter, side" is honored as written. "a few views" hands the decision to the model.
Same for grids, rows, and where an object sits in frame.

**Quote every literal string.** Text you *describe* gets rewritten by the model; text inside
double quotes is rendered as written.
- Name placement relationally: "across the upper third", "directly beneath", "at the bottom edge".
  Never px, pt, or coordinates — they do not translate.
- Describe fonts by class ("bold sans-serif", "condensed uppercase sans"). Brand font names do
  not land. Sans is more legible than serif at small sizes.
- Keep each rendered line under 6–8 words, and name each text block separately.
- End with `no other text` whenever stray invented lettering would ruin the asset.

**Never negate inside the positive prompt.** "no blur", "without a background", "not blurry" all
make Qwen render the thing you named. State the positive instead — "crisp edges", "flat white
background". Exclusions belong in the negative field, which this skill does not emit (it lives in
`references/runtime.md` if the user asks).

**Match the input language.** English and Chinese both work natively. If the user writes Chinese,
answer in Chinese.

**Series consistency.** When the request is clearly one of a set, end with a style clause worded
so it can be reused verbatim across the batch. Only mention seed-locking if the user raises
consistency — it is not prompt text and would break the output contract.

## Strip these from whatever the user pastes in

Convert the intent to plain language and drop the syntax:

- CLI flags: `--ar 16:9`, `--v 6`, `--style raw`
- Weight syntax: `(thing:1.3)`, `[thing]`, `{a|b}`
- Quality tag spam: `masterpiece, best quality, 8k, ultra detailed, award winning`
- `BREAK`, LoRA trigger words, embedding names
- Stacked conflicting styles: "photorealistic anime oil painting" — pick one and commit

## References

Read these only when the request calls for it:

- `references/game-recipes.md` — per-asset-type templates and worked before/after examples
  (icons, character sheets, environments, tileable textures, sprite sheets, key art). Read this
  for any game asset request.
- `references/vocabulary.md` — shot size, perspective, lens, lighting, style, and material term
  tables, plus which terms conflict.
- `references/runtime.md` — model picker, CFG/steps, native resolutions, default negative
  prompts, Qwen-Image-3.0 API differences. Read this only to answer a question, never to
  decorate the output.

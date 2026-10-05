# Runtime notes

Everything that is *not* prompt text. Never emit any of this as part of a translation — read it
only to answer a direct question about models, settings, or troubleshooting.

## Which model

| Model                       | Use for                                                                                                                |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `Qwen/Qwen-Image-2512`      | text-to-image. Current open-weight generation (released 2025-12-30).                                                   |
| `Qwen/Qwen-Image-Edit-2511` | instruction-driven edits to an existing image                                                                          |
| `Qwen/Qwen-Image-Layered`   | RGBA layer decomposition — transparent-background assets, per-element editability. 3–8 layers, ~640px in this version. |
| `Qwen/Qwen-Image`           | the original August 2025 release; superseded by 2512                                                                   |

For game assets that need real alpha, `Qwen-Image-Layered` beats prompting 2512 for a white
background and keying it out afterwards.

## Settings

Baseline from the 2512 model card: `true_cfg_scale=4.0`, `num_inference_steps=50`.

| Goal                                  | CFG     | Steps |
| ------------------------------------- | ------- | ----- |
| Loose / creative / painterly          | 3.0–4.0 | 20–30 |
| General purpose                       | 4.0–5.0 | 40–50 |
| Precise objects, product-style, icons | 5.0–7.0 | 50–70 |
| Legible rendered text                 | 7.0+    | 50+   |

Lock the seed when generating a set — same prompt plus same seed reproduces exactly, which is
how you isolate what a single prompt edit actually did.

## Native resolutions

Generate at one of these; off-ratio sizes cost quality.

| Ratio | Size        |
| ----- | ----------- |
| 1:1   | 1328 × 1328 |
| 16:9  | 1664 × 928  |
| 9:16  | 928 × 1664  |
| 4:3   | 1472 × 1104 |
| 3:4   | 1104 × 1472 |
| 3:2   | 1584 × 1056 |
| 2:3   | 1056 × 1584 |

Aspect ratio changes *what the model composes into the frame*, not just the crop. Choose it
before writing the prompt, not after.

## Negative prompts

General-purpose English baseline:

```
blurry, low quality, pixelated, distorted, watermark, oversaturated, extra fingers,
deformed limbs, plastic-looking, artificial, messy composition, blurred or warped text
```

The 2512 model card ships a Chinese equivalent:

```
低分辨率，低画质，肢体畸形，手指畸形，画面过饱和，蜡像感，人脸无细节，过度光滑，画面具有AI感。构图混乱。文字模糊，扭曲。
```

Per-asset additions:

- Icons / sprites: `cast shadow, gradient background, drop shadow, cropped edges`
- Tileable textures: `vignette, perspective, seams, visible tiling repeat, focal point`
- Character sheets: `inconsistent scale, varied lighting, extra limbs`
- Text-bearing art: `misspelled text, garbled letters, extra text, watermark`

Reported effect of including a negative prompt at all: satisfaction around 75% → 90%.

## Qwen-Image-3.0 (API only)

There are no public weights for 3.0 as of 2026-09 — the Qwen HuggingFace org's newest
text-to-image weights remain `Qwen-Image-2512`. If weights are released, this file is the only
one that needs updating. Deltas on the hosted API (`qwen-image-3.0`, `qwen-image-3.0-pro`):

- `prompt_extend` defaults to **on** and rewrites your prompt with an LLM before generation.
  Disable it for reproducibility (the rewrite is unseeded) and for **any image containing copy** —
  it edits your quoted strings and invents signage.
- `prompt_extend_mode`: `direct` (default) or `agent` (text-to-image only, more thorough).
- Prompts up to ~4.5k tokens; 12 languages; type legible down to roughly 10px.
- Resolution 512×512 to 2048×2048, ratios 1:8 to 8:1.
- `negative_prompt` supported as a separate field.

## Troubleshooting

| Symptom                            | Cause                                                                                   |
| ---------------------------------- | --------------------------------------------------------------------------------------- |
| Rendered text is wrong or invented | string was described instead of quoted; or CFG/steps too low; or prompt extension is on |
| Extra text in the margins          | prompt did not end with `no other text`                                                 |
| The thing you excluded appeared    | you negated inside the positive prompt — move it to the negative field                  |
| Texture will not tile              | perspective, vignette, or a focal point crept into the prompt                           |
| Set drifts between generations     | trailing style clause is not identical, or seed is not locked                           |
| Composition ignores your framing   | aspect ratio cannot accommodate it — change the canvas, not the words                   |

# Runtime notes

Everything that is *not* prompt text. Never emit any of this as part of a translation — read it
only to answer a direct question about checkpoints, settings, or troubleshooting.

Verified against the MiniMax H3 model card, the ComfyUI H3 tutorial, and MiniMax's shipped
reproducible request scripts, as of 2026-09.

## What H3 is

MiniMax H3 (Hailuo 3.0) is an open-weight omni-modal generator: text, images, video and audio in
as one context, **video with native stereo audio** out.

|                    |                                                                                                              |
| ------------------ | ------------------------------------------------------------------------------------------------------------ |
| Duration           | 4–15 seconds                                                                                                 |
| Frame rate         | 24 fps                                                                                                       |
| Resolution         | 768px short edge by default; 2K only via H3-Regenerate-2K                                                    |
| Audio              | 32 kHz stereo, generated jointly with the video                                                              |
| Aspect ratios      | 21:9, 16:9, 4:3, 1:1, 3:4, 9:16 and others                                                                   |
| Dialogue languages | 11 stable: Arabic, Chinese, English, French, German, Italian, Japanese, Korean, Portuguese, Russian, Spanish |
| Prompt length      | ~7000 characters                                                                                             |

The transformer is 33B dense params, ~13B of which sit in AdaLN branches that can be precomputed
and cached, so inference-only deployment does not need to load them.

## The three modules — and which ones you actually have

| Module               | Open?                    | Role                                                                      |
| -------------------- | ------------------------ | ------------------------------------------------------------------------- |
| **H3-Context-IR**    | **No** — hosted API only | Turns free-form multimodal input into the structured prompt H3-Base reads |
| **H3-Base**          | Yes                      | Generates 768p video + audio from that structured prompt                  |
| **H3-Regenerate-2K** | **No** — hosted API only | Re-generates the 768p result at 2K in-context                             |

This is the whole reason this skill exists. `H3-Context-IR` is the piece that writes
`integrated_multimodal_description` / `overall_soundscape` / `non_diegetic_music` for you, and
it is **not** in the open-source release. MiniMax's own guidance is to either call their API for
it or follow the prompting guides to build your own preprocessing — writing the structured
prompt by hand *is* the local substitute for that module.

Locally you therefore get 768p, not 2K. There is no open super-resolution path.

## Checkpoints

Two task-specific checkpoints, different weights, not interchangeable:

| Checkpoint               | Tasks                                        | Inputs                                          |
| ------------------------ | -------------------------------------------- | ----------------------------------------------- |
| `MiniMax-H3 Base FL2VA`  | `t2va`, `fl2va` (which covers I2VA and L2VA) | text; optional first frame, last frame, or both |
| `MiniMax-H3 Base Ref2VA` | `ref2va`                                     | text plus reference images, videos, audio       |

Both are BF16 and CFG-distilled. The HF repo carries the original checkpoints (`FL2VA/`,
`Ref2VA/`) and a diffusers layout side by side.

Ref2VA input limits: **≤ 9 images, ≤ 3 video clips, ≤ 3 audio clips, ≤ 12 files total**. Each
video and audio clip must be 2–15 seconds, with total duration ≤ 15 seconds.

## Running it — ComfyUI

Needs ComfyUI **0.30.0+**. Templates live under Template Library → Video. Files come from the
`Comfy-Org/MiniMax-H3` repo.

```
ComfyUI/models/
├── diffusion_models/
│   ├── minimax_h3_fl2va_pruned_int8_convrot.safetensors     # T2V / I2V
│   └── minimax_h3_ref2va_pruned_int8_convrot.safetensors    # R2V
├── text_encoders/
│   └── qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors
├── vae/
│   ├── minimax_h3_video_vae_fp16.safetensors
│   └── minimax_h3_audio_vae_fp32.safetensors
├── loras/
│   ├── minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors
│   └── minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors
└── embeddings/
```

Nodes: `MiniMaxH3ImageToVideo` (T2V, I2V, first/last frame), `MiniMaxH3ReferenceToVideo` (R2V),
`MiniMaxH3AddGuide` (anchor a frame or clip at an arbitrary frame index).

**Resolution.** Native canvas is a 768px short edge — 1344×768 at 16:9. Sizes round to a
multiple of 32. In the Resolution Selector, 16:9 wants Megapixels `0.98`; skip `1.0`, which
yields 1376×768 and exceeds the model's pixel-area cap.

**Duration.** The duration input snaps to a **17k+5 frame grid** at 24fps — valid clip lengths
are 5, 22, 39, 56 … frames. Ask for an arbitrary second count and it lands on the nearest legal
value, so the seconds you write into the prompt's timestamps may drift slightly from what you
typed. Check the realized frame count if precise cut timing matters.

**Steps.** 20 by default; 25 improves motion. Turbo mode swaps in the Lightning LoRA — 8 steps
for fl2v, 4 for ref2v — much faster, slightly worse motion and audio.

**Reference tags in ComfyUI.** References are tagged by **connection order**: the image in the
first `ref_images` slot is `<Picture 1>`, the second is `<Picture 2>`, and so on, with `<Video
N>` and `<Audio N>` numbered independently. The prompt's labels must match the slot order — this
is the most common way a well-written Ref2VA prompt still produces the wrong result.

**Guides vs references.** A picture wired only into an `AddGuide` node pins a composition at a
frame but is **invisible to the text encoder**. If the prompt refers to it as `<Picture N>`,
wire it into a `ref_images` slot as well. `frame_idx` is in frames at 24fps; negative values
count from the end.

**Embeddings.** Standard ComfyUI `embedding:filename` syntax works in H3 prompts. Ten community
style embeddings ship in `Comfy-Org/MiniMax-H3/embeddings` (`minimaxh3_bullet_time`,
`minimaxh3_dark_magic`, `minimaxh3_four_seasons`, …); the trigger word is the filename without
its extension. They are community contributions, not MiniMax or Comfy-Org output.

**Masks.** A mask on the sampler's `denoise_mask` input covers both video and audio latents —
`0` preserves, `1` regenerates. Good for inpainting, object removal, or extending a clip while
holding the rest stable. Video masks snap to the 2×2 latent patch grid, audio masks to whole
latent frames.

**Speed.** Sage Attention roughly doubles generation speed with minimal quality loss. Install
`sageattention`, then either use the `Patch Sage Attention KJ` node between the model loader and
the guider, or launch with `--use-sage-attention`.

## Running it — SGLang / vLLM / diffusers

SGLang is MiniMax's own deployment example, sharded over 4 GPUs:

```bash
sglang serve --model-path MiniMaxAI/MiniMax-H3 \
  --num-gpus 4 --ulysses-degree 4 --performance-mode speed \
  --host 0.0.0.0 --port 30010 --model-variant fl2va
```

Serve `--model-variant ref2va` on a second port for reference mode.

The finished prompt goes in verbatim as the `prompt` string:

```jsonc
{
  "task": "t2va",                    // t2va | fl2va | ref2va
  "prompt": "integrated_multimodal_description: [Shot 1] …\noverall_soundscape: …\nnon_diegetic_music: …",
  "conditions": [
    // fl2va: { "type": "image", "uri": "...", "role": "keyframe", "frame_index": 0 }
    // ref2va: { "type": "video" | "audio" | "image", "uri": "...", "role": "reference" }
  ],
  "target": { "short_edge": 768, "aspect_ratio": "16:9", "duration_seconds": 10 },
  "seed": 0
}
```

`POST /v1/videos` returns an id; `GET /v1/videos/{id}` polls status; `GET /v1/videos/{id}/content`
downloads the mp4. `aspect_ratio` accepts `"auto"` to inherit from the reference image.

For diffusers, `ModularPipeline.from_pretrained("MiniMaxAI/MiniMax-H3")` fetches only the
components it needs — no manual download. vLLM has published recipes as well.

Hardware: MiniMax's reference deployment is 4 GPUs with Ulysses degree 4. Community reports for
single-machine local inference put the floor around 50–60GB VRAM, sometimes split with the DiT
on one GPU and the text encoder plus VAEs on another. ComfyUI's int8-quantized diffusion models
and NVFP4 text encoder bring that down substantially.

## Where the prompt format comes from

Both guides live in the model repo and are the authority if anything here conflicts:

- `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md` — T2VA / I2VA / FL2VA / L2VA
- `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` — Ref2VA

MiniMax also publishes installable agent skills at
`github.com/MiniMax-AI/MiniMax-H3/tree/main/skills` — an `h3-prompt-writing` skill that wraps
those two guides, plus eight style-specific generators (product ad, 3D animation short, music
video with subtitles, co-op game intro, papercraft explainer, and others). Worth pointing a user
at if they want a genre-specific pipeline rather than a single prompt.

Three end-to-end request scripts with known-good prompts sit in the model repo under
`scripts/readme/reproducible-768p-{t2va,fl2va,ref2va}-request.sh`. They are the best ground
truth for what a correct prompt looks like in situ.

## Licensing

Weights are under the **MiniMax H3 Community License Agreement**, not a standard open-source
licence. There is an application form for USA/EU/UK/South Korea at
`platform.minimax.io/h3-license`. Comfy sells a separate commercial licence for locally
generated output; generations on Comfy Cloud include commercial rights. Check the terms before
shipping output in a commercial game.

Prompts, images and videos sent to MiniMax's hosted endpoints (Context-IR, Regenerate-2K) pass
through automated moderation. Local H3-Base inference does not.

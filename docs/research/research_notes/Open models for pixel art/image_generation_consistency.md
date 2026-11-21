# Open-weight image models, pixel-art LoRAs and consistency methods for 2D pixel-art game assets (local, late 2026)

> Correction (2026-11-21): Krea 2's licence text (https://krea.ai/krea-2-licensing, 22 June 2026) allows commercial use while the studio makes under US$1M a year, worldwide. The "non-commercial" below came from press and is wrong.

Research date: 2026-11-21. About 20 searches/fetches. Most model facts come from vendor pages
(BFL, Qwen GitHub/HF, Tongyi GitHub, ComfyUI blog/docs); licence facts for the newest 2026 models
(Qwen-Image-2.1, MiniMax H3 Image, Krea 2) come partly from secondary press and are flagged.

## Base models: pixel-art quality, obedience, editing, VRAM, speed, ComfyUI support, licence

### Takeaway
For a commercial studio the safe, locally runnable core in late 2026 is still the Apache-2.0 set:
**Qwen-Image-2512 + Qwen-Image-Edit-2511 (+ Layered)**, **Z-Image Turbo / Z-Image base**, and
**FLUX.2 [klein] 4B** (distilled and base). The most capable *new* 2026 releases are encumbered:
FLUX.2 dev and klein 9B are FLUX Non-Commercial, **Qwen-Image-2.1 (Sep 2026, native RGBA output,
10-image editing) moved to a research-only licence**, Krea 2 is a non-commercial community licence,
and MiniMax H3 Image (Nov 2026) is commercial only under $20M revenue and *excludes the US, EU, UK
and South Korea*. No vendor page I read claims or measures pixel-art quality; that comes from LoRAs
and community tests.

### Cited Findings

**FLUX.2 [klein] (Black Forest Labs, 15 Jan 2026)**
- Four variants: klein 9B (step-distilled to 4 steps; 9B flow model + 8B Qwen3 text embedder), klein 4B distilled, klein Base 9B and Base 4B (undistilled, meant for fine-tuning/LoRA). One model family does text-to-image, single-reference editing and multi-reference editing. — [BFL blog](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence)
- Licence: **4B variants Apache 2.0; 9B variants "FLUX Non-Commercial License"** (the renamed FLUX [dev] Non-Commercial License). — [BFL blog](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence); [VentureBeat](https://venturebeat.com/technology/black-forest-labs-launches-open-source-flux-2-klein-to-generate-ai-images-in) (9B not for commercial applications without a separate agreement)
- Speed: sub-second ("under half a second") generation on modern hardware for the distilled models. — [BFL blog](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence)
- VRAM: BFL blog says ~13 GB (RTX 3090/4070 and up) for 4B; BFL model page lists ~8.4 GB (4B distilled), ~9.2 GB (4B base), ~21.7 GB (9B); GitHub README says 4B fits ~8 GB. Figures conflict across BFL's own pages. — [BFL blog](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence); [BFL model page](https://bfl.ai/models/flux-2-klein); [flux2 README](https://raw.githubusercontent.com/black-forest-labs/flux2/HEAD/README.md)
- Official FP8 (up to 40% less VRAM, 1.6x faster) and NVFP4 (up to 55% less VRAM, 2.7x faster, RTX 50-series) checkpoints for all variants. — [BFL blog](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence); [HF klein-9b-nvfp4](https://huggingface.co/black-forest-labs/FLUX.2-klein-9b-nvfp4)

**FLUX.2 [dev] (BFL)**
- 32B rectified-flow transformer, multi-reference editing; runs on RTX 4090/5090 with 4-bit quantisation (example uses `diffusers/FLUX.2-dev-bnb-4bit`); 17 quantised variants in the model tree. — [HF FLUX.2-dev](https://huggingface.co/black-forest-labs/FLUX.2-dev)
- Licence: FLUX Non-Commercial License. The card's Key Features says outputs "can be used for personal, scientific, and commercial purposes", while commercial *use of the model* self-hosted needs BFL's commercial licence terms — the output/model distinction is ambiguous on the card. — [HF FLUX.2-dev](https://huggingface.co/black-forest-labs/FLUX.2-dev)

**Qwen-Image family (Alibaba Qwen)**
- Qwen-Image-2512: December 2025 update of the August 2025 Qwen-Image; 20B, BF16; **Apache 2.0**; better realism, natural detail and text rendering/layout. No pixel-art claim. — [HF Qwen-Image-2512](https://huggingface.co/Qwen/Qwen-Image-2512)
- Qwen-Image-Edit-2511: **Apache 2.0** per its HF card. — [HF Qwen-Image-Edit-2511](https://huggingface.co/Qwen/Qwen-Image-Edit-2511)
- Edit-2511 and Qwen-Image-Layered are natively supported in ComfyUI. — [ComfyUI blog](https://blog.comfy.org/p/qwen-image-edit-2511-and-qwen-image); [Comfy docs](https://docs.comfy.org/tutorials/image/qwen/qwen-image-edit-2511.md)
- GGUF builds exist for 2512, Edit-2511 and Layered (Unsloth); a Q4_K_M edit GGUF is ~13.1 GB and needs ~13.2 GB combined RAM+VRAM; ByteShape 2512 quants range ~7.8–16.9 GB. GGUF needs city96's ComfyUI-GGUF node. Nunchaku (SVDQuant 4-bit) and NVFP4 builds of Edit-2511 also exist. — [Unsloth docs](https://unsloth.ai/docs/models/qwen-image-2512); [ByteShape GGUF](https://huggingface.co/byteshape/Qwen-Image-2512-GGUF); [Unsloth Edit-2511 GGUF](https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF); [Nunchaku Edit-2511](https://huggingface.co/QuantFunc/Nunchaku-Qwen-Image-EDIT-2511); [NVFP4](https://huggingface.co/ANXS1/Qwen-Image-Edit-2511-NVFP4)
- **Qwen-Image-2.1** (released 2026-09-20; Turbo checkpoint 2026-10-09): 7B DiT (32 single-stream layers) + Qwen3-VL 8B encoder; 64-channel **RGBA autoencoder — native transparent output** (prompt "alpha channel"/"transparent background", save RGBA); native 2048x2048; up to 10 reference images; masked/annotated local edits; Turbo edits in 8 steps; day-0 native ComfyUI (Comfy-Org/Qwen-Image-2.1). — [Qwen-Image-2.1 GitHub](https://github.com/QwenLM/Qwen-Image-2.1); [ComfyUI blog](https://blog.comfy.org/p/qwen-image-21-in-comfyui-open-weight)
- Qwen-Image-2.1 licence: **Qwen Research License Agreement** (GitHub). Press reports it is research/evaluation only, commercial use needs a separate licence by email, and it is a change from Apache 2.0. — [Qwen-Image-2.1 GitHub](https://github.com/QwenLM/Qwen-Image-2.1); [AlternativeTo](https://alternativeto.net/news/2026/9/alibaba-launches-qwen-image-2-1-a-7b-ai-model-with-native-transparency-and-a-license-change/); [The Decoder/mixed-news](https://mixed-news.com/en/qwen-image-2-1-transparent-rgba-7b-open-weights-research-licence); [eesel](https://www.eesel.ai/blog/qwen-image-2-1)

**Z-Image (Tongyi-MAI, Alibaba)**
- Z-Image-Turbo released 2025-11-26 (6B, 8 NFEs, "fits in 16 GB consumer GPUs"); Z-Image foundation/base released 2026-01-27 (28–50 steps); **Z-Image-Omni-Base and Z-Image-Edit still "To be released"** in the official README. — [Z-Image README](https://raw.githubusercontent.com/Tongyi-MAI/Z-Image/main/README.md)
- Licence: Apache 2.0 per Comfy-Org/Unsloth repackage metadata and secondary sources; the README fetched did not state it explicitly. — [Unsloth Z-Image-Turbo-ComfyUI](https://huggingface.co/unsloth/Z-Image-Turbo-ComfyUI); [tech-insider](https://tech-insider.org/z-image-turbo-local-setup-2026)
- ComfyUI native (official tutorial); files: diffusion model bf16 ~12.3 GB (fp8 ~6 GB), Qwen3-4B text encoder ~8 GB, FLUX.1 VAE. GGUF ~6 GB minimum. — [Comfy docs](https://docs.comfy.org/tutorials/image/z-image/z-image-turbo); [tech-insider](https://tech-insider.org/z-image-turbo-local-setup-2026)
- Pixel art: a pixel-art LoRA is the default LoRA in ComfyUI's official Z-Image template; a LoRA author says Z-Image already does pixel art and the LoRA only adds detail. — [lilting.ch test](https://lilting.ch/en/articles/z-image-pixel-art-conversion); [elusarca LoRA](https://huggingface.co/reverentelusarca/elusarca-pixel-art-style-lora-zimage-turbo)

**Other 2026 releases**
- Krea 2 (22 Jun 2026): 12.9B DiT, Raw (~52 steps, CFG 3.5) and Turbo (~8 steps; bf16/fp8/NVFP4), nine style LoRAs, style-reference workflow, no editing described; native ComfyUI; **Krea 2 Community License — non-commercial and research**. — [ComfyUI Wiki](https://comfyui-wiki.com/en/news/2026-06-22-krea-2-open-source-text-to-image)
- MiniMax H3 Image (2026-11-10): 33.1B dense DiT + Qwen3-VL-32B encoder; one checkpoint for T2I and editing with 1–16 reference images; 6 steps, CFG-distilled; native 2048–4096 px; ComfyUI v0.45.0. — [ComfyUI Wiki](https://comfyui-wiki.com/en/models/minimax/minimax-h3-image); [ComfyUI blog](https://blog.comfy.org/p/minimax-h3-image-is-now-available)
- MiniMax H3 Community License: commercial use permitted up to $20M yearly revenue, attribution required, **but US, EU, UK and South Korea are excluded** and need a commercial licence (Comfy is sole reseller). — [Comfy licence page](https://comfy.org/minimax/license.md); [Comfy support](https://support.comfy.org/articles/6065098425-minimax-commercial-licensing-who-needs-a-license-and-how-to-get-one); [RITS NYU](https://rits.shanghai.nyu.edu/ai/minimax-ships-h3-weights-with-the-us-and-eu-excluded/)

**SDXL**
- Pixel Art XL (nerijs) LoRA on SDXL base 1.0, **CreativeML OpenRAIL-M**; no trigger; downscale 8x nearest-neighbour for pixel-perfect output; use fixed fp16 VAE; works with LCM LoRA (8 steps, CFG 1.5, LoRA ~1.2); isometric and non-isometric. — [HF pixel-art-xl](https://huggingface.co/nerijs/pixel-art-xl)
- SDXL pixel-art-xl LoRA is incompatible with Z-Image (LoRAs are per base model). — [lilting.ch](https://lilting.ch/en/articles/z-image-pixel-art-conversion)

### Inferences
- A Czech studio (EU) cannot use MiniMax H3 Image under the community licence; Qwen-Image-2.1, Krea 2, FLUX.2 dev and klein 9B also need paid licences for commercial work. The Apache-2.0 tier (Qwen-Image-2512/Edit-2511/Layered, Z-Image, klein 4B) is the default pick.
- Qwen-Image-2.1's native RGBA would remove a background-removal step for sprites, which is exactly what this repo's background-remover does — attractive, but licence-blocked for commercial use.
- For VRAM: klein 4B and Z-Image Turbo fit 8–16 GB cards; Qwen-Image 20B needs GGUF Q4 / Nunchaku on 12–16 GB, comfortable on 24 GB.

### Gaps
- Not verified this session (no fetch): HiDream-I1/E1 (believed MIT), SD 3.5 (Stability Community Licence, <$1M revenue), HunyuanImage 2.1/3.0 (Tencent community licence with territorial exclusions), FLUX.1 Kontext dev (FLUX NC), Pony V6/V7 and Illustrious licences (Fair AI Public / modified OpenRAIL). These are from prior knowledge and must be checked on their HF cards before the report states them.
- No vendor or benchmark measures pixel-art quality or prompt obedience per model; no side-by-side pixel-art comparison of klein/Z-Image/Qwen found.
- MiniMax H3 Image VRAM and quantised files not stated; Qwen-Image-2.1 VRAM not stated; Qwen-Image-Layered details not fetched.
- Primary licence text for Qwen-Image-2.1 and MiniMax H3 not read directly.

## Pixel-art LoRAs and fine-tunes

### Takeaway
There are pixel-art LoRAs for every current base: sprite-sheet LoRAs for FLUX.2 klein base 9B
(LPC-style walk/attack sheets) and Qwen-Image-Edit-2511 (32x48 4-direction walk/combat), general
pixel-art LoRAs for Qwen-Image-2512, Z-Image Turbo, klein 4B, FLUX.1 dev and SDXL. Licences mostly
inherit the base (klein 9B / FLUX.1 dev LoRAs are effectively non-commercial).

### Cited Findings
- Mystic07 flux-lora-spritesheet: trained on FLUX.2-klein-base-9B, LPC-style sprite sheets (walk cycles, attacks), trigger `gmsspritesheet`. Base is FLUX NC. — [HF Mystic07](https://huggingface.co/Mystic07/flux-lora-spritesheet)
- Leon1000 pixel_spritesheet_4walk_combat_32x48_v1: base Qwen-Image-Edit-2511, 32x48 walk + combat frames. — [HF Leon1000](https://huggingface.co/Leon1000/pixel_spritesheet_4walk_combat_32x48_v1)
- svntax-dev pixel_spritesheet_4walk_small_lora_v1 and pixel_portrait_lora_v1 (Qwen-Image base). — [HF spritesheet](https://huggingface.co/svntax-dev/pixel_spritesheet_4walk_small_lora_v1/blob/main/README.md); [HF portrait](https://huggingface.co/svntax-dev/pixel_portrait_lora_v1-lora)
- SpriteForge: Qwen-Image-Edit LoRA that swaps a reference character into an existing fighting-game sprite-sheet template keeping the pose layout (ModelScope LoRA competition entry). — [SpriteForge](https://tantk.github.io/spriteforge-pipeline)
- artificialguybr PIXELART-REDMOND-QWENIMAGE: Qwen-Image pixel-art LoRA, Apache-2.0 (per search snippet), trigger "Pixel Art, PixArFK". — [HF](https://huggingface.co/artificialguybr/PIXELART-REDMOND-QWENIMAGE/blob/main/README.md)
- Limbicnation pixel-art-lora: FLUX.2-klein-4B sprites for game assets with transparent backgrounds, 4 steps, guidance 1.0. — [HF](https://huggingface.co/limbicnation/pixel-art-lora)
- elusarca pixel-art style LoRA for Z-Image Turbo, no trigger, prompt "pixel art", trained with ai-toolkit. — [HF](https://huggingface.co/reverentelusarca/elusarca-pixel-art-style-lora-zimage-turbo)
- FLUX.1-dev pixel LoRAs: UmeAiRT Modern Pixel art, prithivMLmods Retro-Pixel-Flux, deAPI pixelartdotfluxlora (FLUX.1 [dev] non-commercial licence). — [UmeAiRT](https://huggingface.co/UmeAiRT/FLUX.1-dev-LoRA-Modern_Pixel_art); [Retro-Pixel](https://huggingface.co/prithivMLmods/Retro-Pixel-Flux-LoRA); [deAPI](https://huggingface.co/deAPI-ai/pixelartdotfluxlora/blob/main/README.md)
- SDXL Pixel Art XL, OpenRAIL-M (see above). — [HF pixel-art-xl](https://huggingface.co/nerijs/pixel-art-xl)
- Krea 2 ships nine official style LoRAs (non-commercial base). — [ComfyUI Wiki](https://comfyui-wiki.com/en/news/2026-06-22-krea-2-open-source-text-to-image)

### Inferences
- The Qwen-Image-Edit sprite-sheet LoRAs (Leon1000, SpriteForge pattern) fit an Apache-2.0 commercial pipeline best: feed a character reference, get a templated sheet.
- A LoRA's commercial status follows its base: anything on klein 9B, FLUX.1 dev or FLUX.2 dev inherits FLUX NC regardless of the LoRA's own tag.

### Gaps
- Licences, downloads and sample quality of most HF LoRAs not individually checked; Civitai not searched (8-direction, 16/32/64 px character, tile and icon LoRAs on Civitai remain unsurveyed).
- No dedicated tileset or item/icon LoRA confirmed for 2026 bases.

## Consistency: reference/edit models, adapters and local LoRA training

### Takeaway
In 2026 consistency is mainly done with multi-reference *edit* models (Qwen-Image-Edit-2511,
FLUX.2 klein/dev, and the licence-restricted Qwen-Image-2.1 / MiniMax H3) plus a trained character
or style LoRA; FLUX.1-era adapters (USO, UNO, OmniGen2, Kontext) are older. ai-toolkit (Ostris) is
the common trainer covering FLUX.2/klein, Qwen-Image(-Edit) and Z-Image; VRAM guidance conflicts
(13–16 GB for klein 4B up to 24 GB+ for Qwen/FLUX).

### Cited Findings
- Multi-reference counts: FLUX.2 klein supports multi-reference editing (count not given) — [BFL blog](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence); Qwen-Image-2.1 up to 10 references with identity preservation — [GitHub](https://github.com/QwenLM/Qwen-Image-2.1); MiniMax H3 Image 1–16 references, prompts refer to "Picture 1…" — [ComfyUI Wiki](https://comfyui-wiki.com/en/models/minimax/minimax-h3-image)
- USO (ByteDance): FLUX.1-dev fine-tune for style-driven and subject-driven generation in one model (subject image + style references); Apache 2.0 for the project, but base model terms (FLUX.1 dev NC) apply. Native ComfyUI support. — [HF USO](https://huggingface.co/bytedance-research/USO); [Comfy docs](https://docs.comfy.org/tutorials/flux/flux-1-uso); [ComfyUI blog](https://blog.comfy.org/p/uso-available-in-comfyui)
- USO at strength 1 keeps the character but pushes a strong anime style. — [Diffusion Doodles](https://diffusiondoodles.substack.com/p/uso-unified-style-subject-optimized)
- OmniGen2: Apache 2.0; kept the overall feel but lost character features/clothing detail compared with FLUX.1 Kontext in one hands-on test. — [Diffusion Doodles](https://diffusiondoodles.substack.com/p/omnigen2-unified-multimodal-model)
- ByteDance UMO (multi-identity) provides ComfyUI workflows for UMO-UNO and UMO-OmniGen2. — [UMO](https://gitee.com/ByteDance/UMO)
- ai-toolkit covers FLUX.1-dev, FLUX.2-dev, klein 4B/9B, Qwen-Image, Qwen-Image-Edit, Z-Image (Turbo, base, De-Turbo) (aggregator). — [a2a-mcp guide](https://a2a-mcp.org/blog/ostris-ai-toolkit)
- Training VRAM: one table gives 16 GB (13 GB for klein 4B) for ai-toolkit; RunComfy says 24 GB+ for FLUX.1/FLUX.2 and Qwen-Image, 48 GB+ for Z-Image base at 1280/1536 buckets; RunComfy also has "FLUX.2 Klein on 16GB" and "Z-Image on 8GB" guides. — [localaimaster](https://localaimaster.com/blog/ai-toolkit-lora-training-guide); [RunComfy](https://www.runcomfy.com/trainer/ai-toolkit/z-image-base-lora-training)
- Dataset practice: image-caption pairs with a unique trigger word for a character; Z-Image Turbo example used a small high-quality 1024x1024 set, rank 8–16. Z-Image reportedly needs more epochs than klein. — [RunComfy how-tos](https://www.runcomfy.com/trainer/how-tos); [dev.to guide](https://dev.to/gary_yan_86eb77d35e0070f5/best-practices-for-training-lora-models-with-z-image-complete-2026-guide-4p7h)
- Musubi-tuner trains Z-Image LoRAs (even on AMD Strix Halo). — [bitgamma blog](https://bitgamma.github.io/ai-blog/blog/z-image)

### Inferences
- Practical recipe for an on-model character: generate/clean a turnaround, then either (a) Qwen-Image-Edit-2511 multi-image edits from that sheet, or (b) a character LoRA on Qwen-Image or klein 4B base / Z-Image base; style kept with a style LoRA on the same base.

### Gaps
- IP-Adapter, PuLID, InstantID: not researched this session; they are SDXL/FLUX.1-era face-identity tools and of limited use for pixel sprites (identity-face oriented) — unverified.
- DreamO, UNO licences not found; FLUX.1 Kontext dev details not fetched.
- kohya_ss, OneTrainer, FluxGym: no 2026-specific support/VRAM data gathered.
- No authoritative dataset-size/time numbers per model for character vs style LoRA (commonly cited 15–30 images for a character, 30–100+ for a style, 1–3 h on a 24 GB card — prior knowledge, unsourced).

## Control: ControlNet / union models in 2026

### Takeaway
Union ControlNets exist for all three current Apache-friendly families plus FLUX.2 dev: InstantX
Qwen-Image-ControlNet-Union (canny, soft edge, depth, pose; native ComfyUI), Alibaba PAI
Z-Image-Turbo-Fun-Controlnet-Union-2.1 (canny, HED, depth, pose, MLSD; 2602 builds add scribble and
gray), and FLUX.2-dev-Fun-Controlnet-Union (non-commercial). No union ControlNet for klein was found.

### Cited Findings
- InstantX Qwen-Image-ControlNet-Union: canny, soft edge, depth, pose; ComfyUI workflow in Comfy hub. A user found depth keeps face/body most consistent. — [HF InstantX](https://huggingface.co/InstantX/Qwen-Image-ControlNet-Union); [Comfy hub](https://comfy.org/hub/workflows/qwen-image-instantx-union-controlnet-9829786b38f5/); [Diffusion Doodles](https://diffusiondoodles.substack.com/p/qwen-image-controlnets)
- Z-Image-Turbo-Fun-Controlnet-Union-2.1 (alibaba-pai): canny, HED, depth, pose, MLSD; newer 2602 builds add scribble and gray; lighter fewer-layer variant for low-spec machines. — [HF alibaba-pai](https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1)
- FLUX.2-dev-Fun-Controlnet-Union: canny, HED, depth, pose, MLSD (2602 adds scribble, gray); flux-dev non-commercial licence. — [HF alibaba-pai FLUX.2](https://huggingface.co/alibaba-pai/FLUX.2-dev-Fun-Controlnet-Union/blob/main/README.md)
- Z-Image control on 15 layer blocks vs FLUX.2-dev's 4 double blocks vs Qwen 5 blocks: stronger control, slower (single third-party guide). — [HackerNoon](https://hackernoon.com/a-guide-to-flux2-dev-fun-controlnet-union)

### Inferences
- Edit models with pose/sketch reference images (Qwen-Image-Edit) partly replace ControlNet for sprites; a pose-sheet template + edit model is the sprite-sheet route seen in SpriteForge.

### Gaps
- No lineart- or tile-specific 2026 ControlNets confirmed; SDXL ControlNet (xinsir union etc.) status not re-checked; klein ControlNet not found; ControlNet licences for InstantX/Z-Image Fun not read.

## True pixel grids and best generation resolution

### Takeaway
No model produces a true pixel grid: diffusion outputs "pseudo-pixels" (soft, off-grid, too many
colours). The standard fix is generate large (≈1024 px), detect the grid, downscale to native size,
quantise to a palette, nearest-neighbour upscale for display. Pixel Art XL recommends an 8x
downscale (1024 → 128).

### Cited Findings
- Diffusion models don't work on a pixel grid; plain nearest-neighbour downscale leaves muddy edges and colour bleed. — [dev.to "How to tame your AI pixel art"](https://dev.to/jenissimo/how-to-tame-your-ai-pixel-art-3pk5)
- Deterministic pipeline: grid detect → downscale to native → palette quantise → NN upscale. — [aigaming pixel-perfect output](https://aigaming.nuilab.org/workflows/pixel-perfect-output/)
- ComfyUI nodes: SpriteFusion Pixel Snapper (Rust; detects pseudo-pixel grid, snaps each cell to one colour from a controlled palette; manual pixel size when detection fails), AIS Pixel Art Resize. — [SpriteFusion node](https://comfy.icu/node/SpriteFusionPixelSnapper); [AIS node](https://comfy.icu/node/AIS_Utils_PixelArtResize)
- Pixel Art XL: downscale 8x nearest-neighbour for pixel-perfect output. — [HF pixel-art-xl](https://huggingface.co/nerijs/pixel-art-xl)
- Z-Image i2i tested for converting images to pixel art. — [lilting.ch](https://lilting.ch/en/articles/z-image-pixel-art-conversion)

### Inferences
- For 32x32 / 64x64 sprites generate at 1024 (factor 32/16) or at 512 then snap; larger factors give the model more room but more grid ambiguity. A palette file (this repo's palette-extractor output) is the natural input to the quantise step.

### Gaps
- No measured comparison of which base model gives the most grid-regular pseudo-pixels; original r/StableDiffusion SpriteFusion thread not found.
- Closed APIs (e.g. Qwen-Image-3.0 API, Retro Diffusion, PixelLab) not compared.

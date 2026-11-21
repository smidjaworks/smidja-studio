# Pixel-art post-processing, tilesets, backgrounds and segmentation for 2D games (local, open, as of November 2026)

Research run 2026-11-21. 16 tool calls. Where only an aggregator or mirror was found, that is said. Anything I know from earlier reading but did not confirm in this run is in Gaps or labelled "unverified" in Inferences.

## Pixel-art cleanup of AI images: grid detection, downscaling, palette, cleanup tools and licences

### Takeaway
Two tools now cover "fake pixel art to real 1x pixel art" end to end, and both are MIT. unfake.js (a Rust core compiled to WASM plus a CLI, with Python and ComfyUI ports) detects the grid, downscales by vote and quantises with libimagequant. proper-pixel-art (Python, `uvx`-runnable) detects the grid with Canny + Hough and downscales one output pixel per mesh cell. Retro Diffusion, the best-known pixel-art generator, is commercial and has no official open weights.

### Cited Findings
- **unfake.js** fixes "AI pixel art and vector images right in your browser". The pixel mode cleans upscaled pixel art with inconsistent pixel sizes and colour bleeding — [GitHub jenissimo/unfake.js](https://github.com/jenissimo/unfake.js)
  - Grid detection: `runs`-based, `edge`-aware or `auto`. It handles fractional grids (non-integer cell size), accepts a manual scale and can fit an elastic grid to jittering hand-drawn cells — [same](https://github.com/jenissimo/unfake.js)
  - Downscale methods: `dominant`, `median`, `mode`, `mean`, `qvote`, plus content-adaptive downscaling. The goal is a 1x image with no new colours and no blur — [same](https://github.com/jenissimo/unfake.js)
  - Palette: libimagequant (imagequant) in the WASM core caps the colour count. It also takes fixed custom palettes and a reserved chroma colour (CLI) — [same](https://github.com/jenissimo/unfake.js)
  - Cleanup: optional morphological cleanup (fills holes, removes noise), jaggy cleanup and alpha binarisation for hard transparency — [same](https://github.com/jenissimo/unfake.js)
  - Architecture: the `unfake-core` Rust crate builds to WASM and to a native CLI, with no OpenCV. Licence: **MIT** — [same](https://github.com/jenissimo/unfake.js)
  - Ports: **ComfyUI-Unfake-Pixels** (tauraloke) and **unfake.py** (painebenjamin, a Python port with Rust-accelerated quantisation that claims a 10–20% speedup over the JS). The itch.io "unfaker" demo needs no install — [same README](https://github.com/jenissimo/unfake.js)
- **proper-pixel-art** (KennethJAllen) — [GitHub](https://github.com/KennethJAllen/proper-pixel-art)
  - Grid detection: trim edges, flatten alpha below 50%, 2x nearest upscale, Canny, morphological close, probabilistic Hough for near-horizontal and near-vertical lines, cluster the lines, snap them to gradient-profile peaks. Spacing comes from the median gap (or profile peaks or autocorrelation). Each candidate is checked by within-cell colour variance, which guards against picking a multiple of the true pixel size
  - Downscale: one mesh cell becomes one pixel. `dominant` (the default) keeps the original colours and merges near-duplicates; `palette` quantises to `-c` 1–256 colours. `-s` re-upscales as NxN blocks
  - Licence: **MIT**. Install with `pip install proper-pixel-art`, or run `uvx --from "proper-pixel-art" ppa <input>`; the web UI is the `[web]` extra
- **ComfyUI-PixelArt-Detector** (dimtoneff): detector/converter, palette loader, palette generator and detector+save nodes. Its palettes come from the Lospec palette list. It depends on dimtoneff's ComfyUI-Saveaswebp (a fork of Kaharos94's node) — [GitHub](https://github.com/dimtoneff/ComfyUI-PixelArt-Detector), [comfy.icu node list](https://comfy.icu/extension/dimtoneff__ComfyUI-PixelArt-Detector)
  - Licence conflict: ecosyste.ms lists **MIT**, while SourcePulse says the README states no licence — [ecosyste.ms](https://awesome.ecosyste.ms/projects/github.com%2Fdimtoneff%2FComfyUI-PixelArt-Detector); contradicted by [SourcePulse](https://www.sourcepulse.org/projects/12820950)
- **Retro Diffusion** (Astropulse) is a set of specifically trained pixel-art models sold commercially. The Aseprite extension costs $65 (full) or $20 (Lite), and the models are on Replicate (rd-fast, rd-plus, rd-tile, ...) — [itch.io](https://astropulse.itch.io/retrodiffusion), [Replicate blog](https://replicate.com/blog/retro-diffusions-pixel-art-models-are-now-on-replicate), [Aseprite docs](https://astropulse.gitbook.io/retro-diffusion/aseprite-extension/retro-diffusion-for-aseprite)
  - The Retro-Diffusion GitHub org has tooling (a pixel-art converter, API examples, a hosted MCP server) but no model weights — [GitHub org](https://github.com/Retro-Diffusion/)
  - A Hugging Face repo "LostMedia/RetroDiffusion" claims Public Domain Mark 1.0, but it is an unofficial archive, so the label is not the developer's licence — [HF](https://huggingface.co/LostMedia/RetroDiffusion)

### Inferences
- For this repo (Python, uv), proper-pixel-art can be imported as a library and unfake.py as a port. Both are MIT, so both are safe to wrap in a tool.
- Grid detection is the step that fails most. Both tools guard against choosing a multiple of the pixel size (variance check, or vote methods), and unfake handles fractional and elastic grids, which matter because diffusion outputs drift off an integer grid.
- Unverified, from earlier reading: sd-palettize (k-means / dithering palettiser for A1111) and comfy-pixelization (a port of the Pixelization GAN) exist. Their licences were not checked in this run.

### Gaps
- No primary source fetched for: sd-palettize, comfy-pixelization, "pixel-detector" (the standalone script), Pixelorama's or Aseprite's built-in AI-cleanup scripts, k-centroid downscaling (an A1111 extension, licence unchecked), or Wu quantiser implementations.
- The dimtoneff node's LICENSE file was not read directly.
- No measured comparisons of the downscale methods (dominant, median, mode, k-centroid) on AI images were found.
- Lospec palette licences: no statement found. Palettes are generally treated as uncopyrightable colour lists, but that was not confirmed.

## Native pixel-art models vs post-processing

### Takeaway
Late-2026 open pixel art is almost entirely style LoRAs on general models (FLUX.1-dev, FLUX.2-klein-4B, Qwen-Image-2512). They give a pixel look but not a guaranteed integer grid, so post-processing (above) is still required. The few "native" pixel models are commercial (Retro Diffusion) or non-commercial (Tessera-small).

### Cited Findings
- **PIXELART-REDMOND-QWENIMAGE** (artificialguybr): an **Apache-2.0** LoRA on Qwen-Image-2512, trigger "Pixel Art, PixArFK" — [HF](https://huggingface.co/artificialguybr/PIXELART-REDMOND-QWENIMAGE/blob/main/README.md)
- **Pixel Art Sprite LoRA for FLUX.2-klein-4B** (limbicnation, 2026): 512x512, 4 steps, diffusers and ComfyUI paths — [HF](https://huggingface.co/limbicnation/pixel-art-lora)
- **UmeAiRT FLUX.1-dev Modern Pixel Art LoRA**: MIT-tagged, trained on its own dataset. FLUX.1-dev base weights remain non-commercial (see below) — [HF](https://huggingface.co/UmeAiRT/FLUX.1-dev-LoRA-Modern_Pixel_art)
- **Retro-Pixel-Flux-LoRA** (prithivMLmods): its card says it is "still in the training phase and may contain artifacts" — [HF](https://huggingface.co/prithivMLmods/Retro-Pixel-Flux-LoRA)
- **pixel_portrait_lora_v1** (svntax-dev) on Qwen/Qwen-Image — [HF](https://huggingface.co/svntax-dev/pixel_portrait_lora_v1-lora)
- **Tessera-small** (thejagstudio): "a diffusion language model for 16×16 pixel art", meaning a native grid. It allows research and personal use and **prohibits any commercial use of the model or of images generated with it** — [HF](https://huggingface.co/thejagstudio/tessera-small)
- Retro Diffusion (commercial, closed) remains the reference "native" pixel model — [itch.io](https://astropulse.itch.io/retrodiffusion)

### Inferences
- A practical local chain is: generate with a pixel LoRA at a high resolution, then grid-detect and downscale with unfake or proper-pixel-art, then quantise to a Lospec palette. An alternative is to generate at a target multiple (for example 64x64 x 8) so the grid is near-integer before cleanup.
- Licence stacking matters: a LoRA's MIT tag does not lift FLUX.1-dev's non-commercial weight licence. Qwen-Image (Apache-2.0) plus an Apache LoRA is the cleanest commercial stack.

### Gaps
- No benchmark or community post was found measuring how close LoRA outputs come to an integer grid.
- No open-weight, commercially usable native-grid pixel model was found.

## Tilesets and seamless textures

### Takeaway
Seamless single textures work through circular padding. In ComfyUI that is spinagon's SeamlessTile node (GPL-3.0) for convolutional U-Nets (SD1.5/SDXL); latent-padding nodes cover other models. Autotile sets (47-blob, Wang) are made deterministically from a few hand- or AI-made base tiles. No AI model that generates a consistent 47-tile set was found.

### Cited Findings
- **spinagon/ComfyUI-seamless-tiling**: a SeamlessTile node (patches the MODEL, with independent X/Y tiling, ported from A1111's "Tiling"), Make Circular VAE, Circular VAE Decode and Offset Image (for checking seams). **GPL-3.0**, no extra pip packages, built on `torch.nn.functional.pad` — [DeepWiki](https://deepwiki.com/spinagon/ComfyUI-seamless-tiling), [comfy.icu](https://comfy.icu/extension/spinagon__ComfyUI-seamless-tiling)
- Other circular-padding nodes: ComfyUI_Seamless_Patten (moyi7712, circular padding in KSampler), seamless_latent_tiling (mikemojen, circular-pads the latent at every step) and Universal Seamless Tiles (OliverCrosby). Switching Conv2d to circular padding "only works on convolutional U-Nets like SD1.5 and SDXL" — [comfy.icu mikemojen](https://comfy.icu/extension/mikemojen__ComfyUI-seamless_latent_tiling), [comfy.icu OliverCrosby](https://comfy.icu/extension/OliverCrosby__ComfyUI-Universal-Seamless-Tiles), [RunComfy](https://www.runcomfy.com/comfyui-nodes/ComfyUI_Seamless_Patten)
- Autotile generators (deterministic, no AI at runtime):
  - **itsjavi/autotiler**: an Electron app with Godot export. Its listing says 47-blob, but its feature list says 42-tile blob from a 15-tile Wang set (conflict) — [GitHub](https://www.github.com/itsjavi/autotiler)
  - **Blobator** (Enichan): assembles 47 blobs from 20 sub-blobs or 13 micro-blobs (C#) — [GitHub](https://github.com/Enichan/blobator)
  - **AutoBlob** Aseprite extension: the full 47-tile blob set from 6 template tiles — [Aseprite community](https://community.aseprite.org/t/extension-autoblob-generate-the-full-47-tile-blob-autotile-set-from-6-template-tiles/28606)
  - **Blobsmith** (a paid 47-tile sheet from 6 base tiles, with a free browser version) and the Blobsmith Autotile Wirer, a Godot 4 add-on that sets terrain peering bits — [itch.io](https://blobsmith.itch.io/blobsmith), [Godot asset library](https://godotengine.org/asset-library/asset/5343)
  - **TilePipe** (aleksandrbazhin) — [GitHub](https://www.github.com/aleksandrbazhin/TilePipe); **TerrainForge** (tileset PNG to a Godot 4 TileSet, "no AI at runtime") — [itch.io](https://deforestpeg.itch.io/terrainforge)
  - Background reading on autotile bitmasks — [Red Blob Games](https://www.redblobgames.com/articles/autotile/gemini/autotiling.html)
- Retro Diffusion sells a tile model (rd-tile) via Replicate, which is commercial and hosted — [Replicate blog](https://replicate.com/blog/retro-diffusions-pixel-art-models-are-now-on-replicate)

### Inferences
- What works: one seamless texture (circular padding) and then deterministic slicing into autotile templates. What fails: asking a diffusion model for a whole 47-tile sheet, because edges will not match tile to tile. A hybrid that is likely workable: generate centre/edge/corner base tiles with circular padding (or with inpainting across a wrapped seam), then run AutoBlob or Blobator-style assembly.
- For DiT models (Flux, Qwen-Image), conv padding tricks do not apply, and latent circular padding (mikemojen) or an offset-and-inpaint seam repair is the fallback (per the OliverCrosby note).
- GPL-3.0 on the ComfyUI node does not bind generated images, but it would bind code that copies it.

### Gaps
- Not covered in this run: research papers on tileset generation from one sample (for example WFC-plus-diffusion work), or classical texture synthesis (image quilting, PatchMatch, Texture Networks) with current code and licences.
- No sourced community verdicts on seam quality for DiT-based seamless generation.

## Backgrounds and parallax: outpainting, layer decomposition, inpainting, upscalers

### Takeaway
Qwen-Image-Layered (Apache-2.0, native in ComfyUI) is the open model for splitting one image into RGBA layers, the natural tool for parallax planes. LayerDiffuse makes single transparent layers on SDXL (with community Flux ports). For inpainting, FLUX.1 Fill [dev] weights are non-commercial (though its outputs may be used commercially), while LaMa is Apache-2.0 per mirrors. 4x-UltraSharp is CC BY-NC-SA 4.0.

### Cited Findings
- **Qwen-Image-Layered**: decomposes one RGB image into multiple "semantically disentangled RGBA layers". The layer count is adjustable (for example 3 or 8) and layers can be split again recursively. **Apache-2.0** — [HF model card](https://huggingface.co/Qwen/Qwen-Image-Layered), [arXiv 2512.15603](https://arxiv.org/abs/2512.15603)
  - Native in ComfyUI (update to the latest or nightly build). Files are `qwen_image_layered_bf16.safetensors` (heavy VRAM) and an fp8 variant `qwen_image_layered_fp8mixed.safetensors` — [Comfy docs](https://docs.comfy.org/tutorials/image/qwen/qwen-image-layered), [Comfy blog](https://blog.comfy.org/p/qwen-image-edit-2511-and-qwen-image)
- **LayerDiffuse** (Zhang and Agrawala, arXiv 2402.17113): "latent transparency" lets pretrained LDMs output RGBA — [arXiv](https://arxiv.org/abs/2402.17113)
  - huchenlei/ComfyUI-layerdiffuse supports SDXL and SD1.5 only. The SDXL model is a rank-256 LoRA (`layer_xl_transparent_attn.safetensors`), dimensions must be multiples of 64, and it is preinstalled on Comfy Cloud — [GitHub](https://github.com/huchenlei/ComfyUI-layerdiffusion), [Comfy Cloud](https://comfy.org/cloud/supported-nodes/comfyui-layerdiffuse.md)
  - The Flux port is a separate community project (ComfyUI_FluxLayerDiffuse); its licence was not verified — [RunComfy](https://www.runcomfy.com/comfyui-nodes/ComfyUI_FluxLayerDiffuse)
  - The ComfyUI node's licence is probably Apache-2.0, inferred only from a 201-line LICENSE in a mirror — [HF mirror](https://huggingface.co/spaces/JasonSmithSO/FooocusEnhanced/blob/main/ComfyUI-layerdiffuse/README.md)
- **FLUX.1 Fill [dev]**: under the FLUX [dev] Non-Commercial License (v2.0, revised 2025-11-25, covering FLUX.x [dev]). Weights are for non-commercial use only, but "Generated outputs can be used for personal, scientific, and commercial purposes" — [HF card](https://huggingface.co/black-forest-labs/FLUX.1-Fill-dev), [BFL licence](https://bfl.ai/legal/non-commercial-license-terms)
- **LaMa / big-lama**: Apache-2.0 per HF and Gitee mirrors. The upstream advimman/lama LICENSE was not read — [HF smartywu/big-lama](https://huggingface.co/smartywu/big-lama)
- **4x-UltraSharp** (Kim2091): **CC BY-NC-SA 4.0** per the creator and OpenModelDB. Some HF mirrors tag it MIT or "other", which is wrong — [OpenModelDB](https://openmodeldb.info/models/4x-UltraSharp), [HF Kim2091](https://huggingface.co/Kim2091/UltraSharp)
- OpenModelDB has an "Art/Pixel Art" category, including **4x NXbrz** ("basic pixel art upscaling") — [OpenModelDB](https://openmodeldb.info/models/4x-NXbrz)

### Inferences
- A parallax recipe: generate a wide scene, run Qwen-Image-Layered (for example 3–5 layers: sky, far, mid, near), inpaint each layer's holes (LaMa for commercial-safe fills, Qwen-Image-Edit or Fill models for content), then loop horizontally with an offset-by-half plus seam inpaint.
- For pixel art, do not run ESRGAN-type upscalers before grid detection. Upscale the clean 1x result with nearest neighbour (integer scale) instead. NXbrz-style models are for a smoothed look only.
- Unverified, from earlier reading: SUPIR's weights carry a non-commercial restriction, and depth-based splitting (Depth Anything V2: Small Apache-2.0, larger sizes CC BY-NC) is an alternative to Qwen-Image-Layered. Both need checking.

### Gaps
- Licences not confirmed for: SUPIR, Depth Anything V2/V3, Qwen-Image inpaint ControlNet / Qwen-Image-Edit-2511 (presumably Apache-2.0 like Qwen-Image), and the Flux LayerDiffuse port.
- No sourced notes on panorama outpainting quality or horizontal-loop techniques.

## Segmentation and background removal

### Takeaway
For commercial use, BiRefNet (MIT, many variants, actively maintained to Sep 2025) and BEN2 base (MIT) are the safe choices. RMBG-2.0 is BiRefNet retrained by BRIA and is **CC BY-NC 4.0** (commercial use needs a paid BRIA agreement). SAM 3 (Nov 2025; SAM 3.1 in Mar 2026) adds text-prompted concept segmentation under Meta's custom SAM License, which does not exclude commercial use but has use restrictions. For hard-edged pixel art, any matting model's soft alpha must be binarised afterwards, or keying used instead.

### Cited Findings
- **BiRefNet** (ZhengPeng7): **MIT** — [GitHub](https://github.com/ZhengPeng7/BiRefNet)
  - Variants: standard (1024², 17 FPS on a 4090 in FP16, about 3.45 GB); `BiRefNet_dynamic` (trained at 256–2304, 2025-03-31); `BiRefNet_HR` (2048², 2025-02-01); `BiRefNet_HR-matting` (2025-02-12); `BiRefNet-matting` (trimap-free, 2024-10-06); `BiRefNet_lite-2K` (2560x1440, 2024-09-24); `BiRefNet_lite`; plus DIS/COD/HRSOD task models — [same](https://github.com/ZhengPeng7/BiRefNet)
  - 2025-06-30: GPU `refine_foreground` about 8x faster (about 80 ms on a 5090). 2025-09-23: Swin attention moved to SDPA, which lowers memory — [same](https://github.com/ZhengPeng7/BiRefNet)
- **RMBG-2.0** (BRIA): built on the BiRefNet architecture with BRIA's own dataset. **CC BY-NC 4.0**, "commercial use subject to a commercial agreement with BRIA" (self-hosted licence form, or the paid API) — [HF](https://huggingface.co/briaai/RMBG-2.0)
- **BEN2** (PramaLLC): Confidence Guided Matting, where a refiner targets low-confidence pixels. MVANet-style decoding, trained on DIS5k plus a proprietary 22K set, strong on hair, optional `refine_foreground`. The base model is open (**MIT**); the full model is via demo/API, and commercial access is by contacting sales — [HF](https://huggingface.co/PramaLLC/BEN2)
- **SAM 3** (Meta): 848M parameters. Segments every instance of an open-vocabulary concept from a text phrase or exemplars, and also takes points, boxes and masks. Video tracking builds on SAM 2. **SAM 3.1 Object Multiplex** was released 2026-03-27 (faster joint multi-object tracking) — [GitHub](https://github.com/facebookresearch/sam3)
  - SAM License: a "non-exclusive, worldwide, non-transferable and royalty-free limited license". It does not expressly exclude commercial use; it bars ITAR, military, nuclear and espionage uses and reverse engineering; it terminates on an IP suit against Meta; it requires an indemnity; and Meta may change the terms — [LICENSE](https://raw.githubusercontent.com/facebookresearch/sam3/main/LICENSE)

### Inferences
- On pixel art, salient-object and matting models (BiRefNet, BEN2, RMBG) produce soft alpha at 1024² input. Pixel sprites should be segmented at an upscaled size (nearest, for example x8), the alpha binarised (threshold 0.5), and then downscaled back with nearest. Flat-background AI sprites are often better handled by colour keying plus unfake's alpha binarisation. This is reasoned from the tools' documented behaviour, not from a sourced benchmark.
- SAM 3's text prompts ("tree", "character") make it useful for splitting generated scenes into parallax elements or picking objects off a sprite sheet. Its licence needs legal review before shipping inside a product, but using it as a local tool on your own assets is low risk.
- Unverified, from earlier reading: InSPyReNet / `transparent-background` (plemeri) is MIT-licensed; SAM 2 is Apache-2.0; Grounding DINO is Apache-2.0. ComfyUI support exists via ComfyUI-RMBG (1038lab, which bundles BiRefNet, BEN2, RMBG and SAM variants) and ComfyUI-BiRefNet nodes. None of these were confirmed in this run.

### Gaps
- Licences for InSPyReNet/transparent-background, SAM 2, Grounding DINO / Grounding DINO 1.5, ViTMatte and MatAnyone were not fetched.
- No sourced benchmark of these models on pixel art (hard edges, 1-pixel outlines).
- ComfyUI node packs for these models (and their licences) were not verified.

## Sketch-to-image for environments (ControlNets for blockouts)

### Takeaway
On Qwen-Image, the InstantX Union ControlNet (Apache-2.0) gives canny, soft-edge, depth and pose. DiffSynth's model patches and Union LoRA add lineart (sources conflict). No dedicated scribble or segmentation-map ControlNet was found for Qwen-Image, so a blockout is best passed as lineart/soft-edge or as depth.

### Cited Findings
- **InstantX/Qwen-Image-ControlNet-Union**: **Apache-2.0**; canny, soft edge, depth, pose — [HF](https://huggingface.co/InstantX/Qwen-Image-ControlNet-Union), [Comfy workflow](https://comfy.org/hub/workflows/qwen-image-instantx-union-controlnet-9829786b38f5/)
- **DiffSynth model patches** (canny, depth, inpaint) and the **DiffSynth Union LoRA** (canny, depth, lineart, softedge, normal, openpose) are documented in Comfy's Qwen-Image tutorial. A review claims the patch also does lineart, which conflicts with the docs. No licence was stated — [Comfy docs](https://docs.comfy.org/tutorials/image/qwen/qwen-image); conflicting [Diffusion Doodles](https://diffusiondoodles.substack.com/p/qwen-image-controlnets)
- The Qwen-Image InstantX workflow also includes an inpaint path (per the same docs) — [Comfy docs](https://docs.comfy.org/tutorials/image/qwen/qwen-image)

### Inferences
- For environment blockouts, draw flat colour regions, then derive a soft edge (HED/PiDiNet preprocessor) or a depth map from them and feed InstantX Union. Alternatively, use Qwen-Image-Edit with the blockout as a reference image.
- Unverified: SDXL still has the widest set of scribble and segmentation (ADE20K-colour) ControlNets (xinsir's ControlNet-Union-SDXL / scribble models, believed Apache-2.0), which makes SDXL the pragmatic choice when a segmentation-colour blockout is the input.

### Gaps
- FLUX.1 ControlNets (Canny/Depth dev: non-commercial weights; XLabs or Shakker Union licences), xinsir SDXL licences and any FLUX.2 control models were not checked in this run.
- No sourced comparison of blockout-to-render quality across models.

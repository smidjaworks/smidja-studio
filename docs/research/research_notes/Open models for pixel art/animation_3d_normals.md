# Open models for 2D sprite animation, directional sprites and lighting maps (local, late 2026)

Scope note: 15 searches, no full-page fetches; most licence and VRAM figures below come from search
snippets of model cards and secondary blogs. Where a primary source (model card, LICENSE file) was in
the results it is cited; secondary figures are marked as such. Verify every licence against the repo
before commercial use.

## Video models for animation frames (Wan, LTX, HunyuanVideo, MiniMax H3, others)

### Takeaway
The open-weight video line that is both permissive and well supported in ComfyUI is still Wan 2.2
(Apache 2.0, including Wan2.2-Animate-14B); Wan 2.5/2.6/2.7 are API-only. LTX-2.x is open-weight but
revenue-gated ($10M), HunyuanVideo 1.5 excludes EU/UK/South Korea, and MiniMax H3 (weights since
2026-08-03) reportedly excludes the US, EU, UK and South Korea, which makes it unusable for many studios.

### Cited Findings
- Wan2.2-Animate-14B model card: models in the repository are licensed Apache 2.0; commercial use
  without royalties — [Wink.ai blog quoting the card](https://wink.ai/blog/wan-2-2-animate);
  [Next Diffusion tutorial](https://www.nextdiffusion.ai/tutorials/how-to-use-wan-2-2-animate-in-comfyui-for-character-animations)
- Wan 2.2 Animate in ComfyUI: one 14B model (18.4 GB in fp8), Move and Mix (character replace) modes,
  77-frame segments at 16 fps; native ComfyUI support plus Kijai's WanVideoWrapper route —
  [ComfyUI MCP blog](https://comfyui-mcp.artokun.io/docs/blog/wan-animate-comfyui)
- Wan 2.2 Animate VRAM: ~24 GB (RTX 4090) is the common floor for fp8 14B; RunPod says the ComfyUI
  Animate template needs ~28.8 GB of model files and a 48 GB GPU in practice; GGUF Q4_K_M brings it to
  ~10–12 GB (8–12 GB at 480p with more system RAM, slower) —
  [RunPod](https://www.runpod.io/articles/guides/comfyui-wan-2-2);
  [LocalAIMaster](https://localaimaster.com/blog/wan-video-generation-guide);
  [wan2-7.io requirements](https://wan2-7.io/blog/wan-2-2-requirements/). Figures conflict; all secondary.
- A community GGUF Wan 2.2 Animate workflow with a looping mechanism for unlimited length exists on
  Civitai — [Civitai](https://civitai.com/models/2046477/wan22-animate-gguf-workflow-unlimited-video-length-looping-mechanism)
- Wan open-weight line ends at Wan 2.2 (Apache 2.0); Wan 2.5, 2.6 and 2.7 are API-only; the official
  Wan-AI HF org and Wan-Video GitHub hold only 2.1 and 2.2 —
  [Fuser: best open-source video models](https://fuser.studio/articles/best-open-source-video-models);
  [wan27.org: is Wan 2.6 open source](https://wan27.org/blog/wan-2-6-open-source-guide);
  [reapi.ai versions compared](https://reapi.ai/resources/wan-video-versions-compared).
  Conflict: wan27.org claims Wan 2.7 is open under Apache 2.0; others say not — unverified.
  "Wan 3.0" claims are covered as rumour vs shipped in [Digital Applied](https://www.digitalapplied.com/blog/wan-3-0-reality-check-rumor-vs-shipped).
- LTX-2 (Lightricks): LTX-2 Community License, not OSI; entities with ≥$10M annual revenue need a paid
  commercial licence; covers all LTX-2 versions since 2026-01-05 —
  [LTX-2.3 LICENSE on HF](https://huggingface.co/Lightricks/LTX-2.3/blob/main/LICENSE);
  [Lightricks licence PDF](https://static.lightricks.com/legal/ltx-2-open-weights-license-0.X.pdf).
  MindStudio's "Apache 2.0" claim contradicts the licence text — [MindStudio](https://www.mindstudio.ai/blog/what-is-ltx-2-19b-lightricks-video)
- LTX-2.5 released 2026-08-11 with native multi-shot and a diffusion decoder; LTX-2 is a 19B
  audio+video model — [NYU Shanghai RITS](https://rits.shanghai.nyu.edu/ai/ltx-2-5-adds-native-multi-shot-video-and-a-diffusion-decoder/);
  [VentureBeat](https://venturebeat.com/technology/ltx-2-5-can-generate-a-10-second-ai-video-from-an-image-in-just-6-8-seconds-on-nvidia-superchips-and-its-open-weights)
- LTX-2 VRAM: vendor table claims a 16 GB floor; NVIDIA guidance 540p/24fps on 8–16 GB cards and 720p on
  24 GB+; community suggests 32 GB to be comfortable on Windows; fp8, quantisation and CPU offload exist —
  [invideo LTX guide](https://invideo.io/blog/ltx-ai-video-generator/); [Medium (member story)](https://medium.com/@creativeaininja/ltx-2-5-what-lightricks-open-weights-video-model-actually-does-and-how-to-run-it-a17bad9664fd)
- HunyuanVideo 1.5: 8.3B T2V + I2V; HF card licence "tencent-hunyuan-community"; does not apply in the
  EU, UK or South Korea; >100M MAU needs a separate licence —
  [HF README](https://huggingface.co/tencent/HunyuanVideo-1.5/blob/main/README.md);
  [vdf.ai](https://vdf.ai/blog/best-local-video-generation-models/)
- HunyuanVideo 1.5 VRAM: ~14 GB minimum with offload (official repo figure); step-distilled 480p ~75 s on
  RTX 4090; FP16 full pipeline ~24–28 GB; one source 39.2 GB at FP16 for 25 frames at 768×512 —
  [willitrunai](https://willitrunai.com/blog/hunyuanvideo-1-5-vram-requirements);
  [LocalAIMaster](https://localaimaster.com/blog/hunyuan-video-guide)
- MiniMax H3 (Hailuo 3.0): 33B omni-modal video model; API 2026-07-31, weights on HF
  (MiniMaxAI/MiniMax-H3) 2026-08-03 under "MiniMax H3 Community License"; downloadable checkpoints are
  H3-Base at 768p; H3-Context-IR hosted only, H3-Regenerate-2K not open-sourced —
  [aiweekly](https://aiweekly.co/alerts/minimax-posts-h3-a-33b-omni-modal-video-model-to-hugging-face);
  [atoms.dev](https://atoms.dev/blog/minimax-h3-open-weights-multimodal-video-model);
  [RunPod](https://www.runpod.io/blog/minimax-h3-the-open-weight-omni-modal-video-model-and-what-it-takes-to-run-it)
- MiniMax H3 licence reportedly does not authorise use in the US, EU, UK or South Korea; ~$20M revenue
  threshold (pre-release report); no distillation; applies to fine-tunes —
  [Mervin Praison](https://mer.vin/news/minimax-h3-open-weight-video-model-blocked-us-eu-uk/);
  [NYU RITS](https://rits.shanghai.nyu.edu/ai/minimax-ships-h3-weights-with-the-us-and-eu-excluded);
  [explainx](https://explainx.ai/blog/minimax-h3-open-video-model-hailuo-july-2026)

### Inferences
- For a small EU-based studio, Wan 2.2 (Apache) is the only licence-clean high-quality option among
  these; LTX-2 is fine under $10M revenue anywhere; HunyuanVideo 1.5 and H3 are territory-blocked.
- Video models generate at 480p–768p in painterly/realistic styles; pixel art needs the existing
  downstream chain (pick frames, cut out, downscale/palette-quantise) rather than expecting native
  pixel-perfect frames. Wan Animate's "Move" mode (drive a reference character with a motion video) is
  the most direct route to walk/run/attack cycles on a given character.
- 16 fps, 77-frame segments map well to 8–12 frame game cycles after picking.

### Gaps
- No primary source fetched for Wan 2.2 first-last-frame (FLF2V) and VACE loop behaviour on sprites;
  the search for loop technique returned nothing specific.
- CogVideoX, Mochi and other 2026 models were not researched (call budget); treat as unverified/likely
  superseded by Wan 2.2/LTX-2.
- H3 licence text not read directly; territory and revenue terms are secondhand.
- No measured speeds on a fixed GPU across models.

## Frame interpolation (RIFE, FILM, GIMM-VFI) on pixel art

### Takeaway
No benchmark of RIFE/FILM/GIMM-VFI on pixel art was found. Flow-based interpolators blend colours and
blur motion boundaries, which on sprites produces off-palette in-between pixels; the only pixel-art
report says RIFE blends colours and lacks DAIN's "limit colour palette" option.

### Cited Findings
- RIFE: real-time intermediate flow estimation via IFNet — [RIFE paper](https://arxiv.org/pdf/2011.06294v12);
  [repo](https://www.github.com/hzwer/ECCV2022-RIFE)
- GIMM-VFI: generalizable implicit motion modelling, pluggable into flow-based VFI, arbitrary timesteps
  and resolutions — [GIMM paper](https://huggingface-gw-kz.just-ai.com/papers/2407.08680.md)
- Bilinear upsampling of flow blurs motion boundaries, causing blurring/ghosting — [VTinker, AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/38037/41999)
- Practical report (Flowframes/itch.io): RIFE blends colours on pixel art; DAIN had a "limit colour
  palette" option RIFE lacks — [itch.io thread](https://itch.io/post/3066631/view-in-topic)

### Inferences
- Interpolate at high resolution before pixelisation, then downscale with nearest/palette quantisation;
  or skip interpolation and generate more frames with the video model. Palette re-quantisation after
  interpolation (as DAIN offered) is the cheap fix.

### Gaps
- FILM licence/behaviour, GIMM-VFI licence and VRAM, and pixel-art-specific interpolators not verified.

## Pose-driven animation and retargeting

### Takeaway
Wan2.2-Animate-14B (Apache 2.0) is the 2026 default for retargeting a driving motion onto a reference
character locally, natively in ComfyUI; older UniAnimate/MimicMotion/Animate Anyone-style models were
not re-verified and appear superseded.

### Cited Findings
- Wan 2.2 Animate Move mode animates a reference image with a driving video's motion; Mix/Replace swaps
  the character into the video — [ComfyUI MCP blog](https://comfyui-mcp.artokun.io/docs/blog/wan-animate-comfyui);
  [Wink.ai](https://wink.ai/blog/wan-2-2-animate)
- Licence and VRAM as in section 1.

### Inferences
- For sprites: record or source a reference motion (walk, attack), render a high-res side view of the
  character, run Animate Move, then extract and pixelate. Side-on, flat-lit references should help
  cutout and palette steps.

### Gaps
- DWPose/OpenPose ControlNet licences, UniAnimate, MimicMotion licences not researched within budget.

## Sprite-sheet-specific models and LoRAs

### Takeaway
There is no dedicated open pixel-art walk-cycle model; the closest are Qwen-Image-Edit-2511 LoRAs:
SpriteForge (4×4 sprite-sheet templates incl. Idle + Walk) and character turnaround-sheet LoRAs.

### Cited Findings
- SpriteForge LoRA (tantk7/spriteforgev3) for Qwen-Image-Edit-2511: swaps a character into a 4×4 sheet
  template, 1024×1024, 16 frames of 256×256, templates such as Idle + Walk; trained mostly on
  fighting-game characters incl. pixel-art fighters — [itch.io SpriteForge](https://tantk.itch.io/spritesheet)
- Character turnaround sheet LoRA for Qwen Image Edit 2509 (input 600×1080, output 2600×1080) and 2511
  version; a user reports 2511 output characters come out too narrow —
  [HF 2509](https://huggingface.co/tarn59/character_turnaround_sheet_qwen_image_edit_2509);
  [HF 2511](https://huggingface.co/tarn59/character_turnaround_sheet_qwen_edit_2511);
  [Civitai](https://civitai.com/models/2149265/character-turnaround-sheet-qwen-image-edit-25112509)

### Inferences
- Sheet LoRAs give consistent identity but not reliable frame-to-frame motion; a video model plus
  frame picking remains the better source of motion, with sheet LoRAs for idle/poses.

### Gaps
- No 2026 research model specifically for sprite animation found; AnimateDiff pixel-art motion modules
  not researched (likely superseded). SpriteForge licence not found.

## Image-to-3D for directional sprites, and rigging

### Takeaway
TRELLIS.2 (MIT) is the licence-clean image-to-3D choice; Hunyuan3D 2.x (and Pixal3D's Tencent ARC
lineage should be checked) carry the Tencent licence that excludes EU/UK/South Korea (verified in the
licence text). UniRig code is MIT for auto-rigging; Puppeteer rigs and animates with video guidance.
Render the rigged mesh from 4/8 fixed cameras, then pixelate.

### Cited Findings
- TRELLIS.2-4B: MIT on the HF card and GitHub README; nvdiffrast/nvdiffrec have their own licences;
  4B image-to-3D, PBR meshes at 512³–1536³ — [HF card](https://huggingface.co/microsoft/TRELLIS.2-4B/blob/main/README.md);
  [README](https://cdn.jsdelivr.net/gh/microsoft/trellis.2@main/README.md)
- TRELLIS.2 VRAM (secondary, conflicting): 24 GB minimum, Linux; or 16 GB at 512³, 40 GB at 1024³,
  80 GB at 1536³; GGUF quantised builds exist —
  [webkul](https://webkul.com/blog/trellis-2/); [codesota](https://www.codesota.com/news/trellis-2-3d-generation);
  [GGUF](https://huggingface.co/ChrisColeTech/TRELLIS.2-4B-GGUF)
- Hunyuan3D 2.0 licence: Territory = worldwide excluding the EU, UK and South Korea; the agreement does
  not apply there — [HF Hunyuan3D-2 LICENSE](https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE);
  [ScanCode LicenseDB](https://scancode-licensedb.aboutcode.org/tencent-hunyuan-3d-2.0-cla.html).
  Hunyuan3D 2.1 uses the same territory definition — [2.1 LICENSE mirror](https://gitserver.onethingai.com/ai-models/Hunyuan3D-2.1/raw/branch/main/LICENSE).
  Hunyuan3D-Omni reported the same (auto-generated wiki) — [DeepWiki](https://deepwiki.com/Tencent-Hunyuan/Hunyuan3D-Omni/6.1-licensing-and-legal)
- Pixal3D (SIGGRAPH 2026, Tencent ARC et al.): builds on Direct3D-S2, generates in the input camera's
  frame with pixel-to-3D correspondences via back-projection; code and demo public —
  [arXiv 2605.10922](https://arxiv.org/abs/2605.10922); [GitHub](https://github.com/TencentARC/Pixal3D)
- UniRig (SIGGRAPH 2025): code MIT; checkpoint reportedly Articulation-XL2.0 under CC-BY-4.0 (informal);
  ComfyUI-UniRig wrapper listed as GPL-3.0 —
  [UniRig LICENSE](https://github.com/VAST-AI-Research/UniRig/blob/main/LICENSE);
  [ComfyUI-UniRig](https://github.com/PozzettiAndrea/ComfyUI-UniRig);
  [issue comment](https://github.com/Er2oneousbit/claude-code-game-kit/issues/199)
- TRELLIS-Studio: a local TRELLIS.2 + UniRig studio (image-to-3D, rigging, animation, game exports) —
  [GitHub](https://github.com/yoslo59/TRELLIS-Studio)
- Puppeteer (Seed3D, NeurIPS 2025 spotlight): skeleton + skinning prediction, then video-guided
  differentiable animation; pretrained weights released — [GitHub](https://github.com/Seed3D/Puppeteer);
  [HF](https://huggingface.co/Seed3D/Puppeteer). Licence not confirmed.

### Inferences
- At 32–64 px sprite sizes mesh detail matters little; silhouette and consistent texture matter more,
  so 512³ TRELLIS.2 (16–24 GB) is likely enough. Fixed orthographic cameras at 45° steps, flat
  lighting, nearest-neighbour downscale and palette quantisation give consistent 8-direction sets; the
  same render can emit depth/normal passes for lighting, avoiding monocular estimation entirely.
- Pixal3D's input-camera alignment suits matching the original concept view exactly.

### Gaps
- TripoSG/TripoSF, Step1X-3D, SPAR3D, Hunyuan3D 3.x licences and VRAM not researched in budget.
- Pixal3D licence not confirmed (Direct3D-S2 base; check repo). Puppeteer licence unconfirmed.

## Multi-view generation without 3D

### Takeaway
Qwen-Image-Edit-2511 with the Multiple Angles LoRA (ComfyUI template; numeric horizontal/vertical/zoom)
is the practical 2026 route; MV-Adapter weights are Apache 2.0; Zero123++ weights are non-commercial.

### Cited Findings
- Qwen-Image-Edit-2511 Multiple Angles LoRA: re-renders one image from a chosen angle via horizontal,
  vertical and zoom values; ComfyUI ships a template — [ComfyUI docs](https://docs.comfy.org/tutorials/image/qwen/qwen-image-edit-2511);
  [layer.ai](https://layer.ai/models/qwen-qwen-image-edit-2511-multiple-angles)
- Qwen-Image 2.1 Multiple-Angles LoRA is Apache-2.0 but Qwen-Image 2.1 itself uses the Qwen Research
  licence — [artrealmai](https://artrealmai.com/article/qwen-image-2-1-multiple-angles-camera-lora)
- MV-Adapter weights: Apache-2.0 on HF — [HF huanngzh/mv-adapter](https://huggingface.co/huanngzh/mv-adapter)
- Zero123++ v1.2: code Apache-2.0, weights CC-BY-NC 4.0 (third-party demo page) —
  [HF demo](https://huggingface.co/sdsjcos/zero123plus-v1.2-demo)

### Inferences
- Multi-view 2D is faster than 3D but drifts in identity across 8 angles; for animated 8-direction
  sets the 3D route (or one direction animated, then mirrored for left/right) is more consistent.

### Gaps
- SV3D and Era3D licences not found (SV3D is believed to be Stability non-commercial/community — unverified).
- Qwen-Image-Edit-2511 base licence not verified in this pass.

## Depth and normal maps for lit 2D (Godot CanvasTexture)

### Takeaway
Depth Anything 3 Small/Base/Mono-Large are Apache 2.0 (Large/Giant/Nested are CC BY-NC); Marigold
weights are RAIL++-M; Lotus normals Apache with SD2 OpenRAIL++-M restrictions. Monocular estimators are
trained on photos; on pixel art, survey literature warns normal methods may not yield correct results.
Godot needs y-inverted normals and nearest filtering.

### Cited Findings
- Depth Anything 3: code and Small, Base, Monocular-Large Apache-2.0; Large, Giant, Nested CC BY-NC 4.0 —
  [DA3 LICENSE](https://github.com/ByteDance-Seed/Depth-Anything-3/blob/main/LICENSE);
  [repo](https://github.com/bytedance-seed/depth-anything-3); ComfyUI node:
  [ComfyUI-DepthAnythingV3](https://github.com/PozzettiAndrea/ComfyUI-DepthAnythingV3)
- Marigold: code Apache-2.0, weights RAIL++-M (secondary) — [Ultralytics blog](https://www.ultralytics.com/blog/best-depth-estimation-models);
  Marigold covers depth, normals and intrinsics — [arXiv 2505.09358](https://arxiv.org/html/2505.09358v1)
- Lotus normal weights Apache-2.0 with SD2 CreativeML OpenRAIL++-M restrictions (fork card) —
  [HF fastforks/lotus](https://huggingface.co/fastforks/lotus); [project](https://lotus3d.github.io/)
- Pixel-art normal-map survey: applying normal map methods to pixel art may not give correct results
  due to style specifics — [arXiv 2212.09692](https://ar5iv.labs.arxiv.org/html/2212.09692)
- Godot: Laigter's Pixelated/Toon options are preview-only; disable filter on import; invert Y for Godot
  — [Laigter comments](https://azagaya.itch.io/laigter/comments?before=66); Godot 4 needs a CanvasTexture
  with diffuse + normal — [Godot forum](https://forum.godotengine.org/t/how-do-i-add-normal-maps-to-sprite2d/78894);
  normal-map import compression blurs pixel lighting; nearest sampler + UV snapping shader —
  [Godot forum](https://forum.godotengine.org/t/low-bit-pixel-art-light-texture-on-canvastexture-sprite-has-unexpected-smoothing-blurring/129394);
  [pixel-perfect cell shading](https://forum.godotengine.org/t/pixel-perfect-cell-shading-with-normal-maps/103199);
  [GDQuest](https://www.gdquest.com/library/lighting_with_normal_maps)

### Inferences
- Best quality: estimate normals on the high-res pre-pixelisation frame (or render them from the 3D
  mesh), then downsample with the same nearest/area rule as the colour, and quantise normals to a few
  directions for a pixel look; store lossless, Y-flipped for Godot.

### Gaps
- DSINE, StableNormal, Sapiens normals licences and VRAM not verified (StableNormal is SD-based;
  Sapiens is believed CC BY-NC — unverified). Depth Anything V2 licence split not re-checked.
- No found practical report of AI normals on pixel sprites (r/godot) in this pass.

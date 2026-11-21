# Local open-weight audio (SFX, music, voices) and vision-language models for 2D game development (as of November 2026)

Scope note: research made 2026-11-21 with about 18 search/fetch calls. Items checked against a primary
source (model card, LICENSE file, GitHub README, vendor post) are marked "primary". Many items in the brief
could not be verified in the budget; they sit under Gaps, with any recollection from training data clearly
labelled "unverified" so the writer does not cite it as fact.

## SFX: which local models make short game sound effects, and under what licence?

### Takeaway
For commercial SFX the cleanest open-weight options are Stability's audio models (Stable Audio Open 1.0 / Small, and since May 2026 the Stable Audio 3.0 "Small SFX" model), all under the Stability AI Community License: free commercial use below US$1M annual revenue, Enterprise licence above. The strongest video-to-audio (Foley) models are not commercially clean: MMAudio weights are CC-BY-NC 4.0, ThinkSound/PrismAudio are "research and educational only", and HunyuanVideo-Foley's Tencent Hunyuan Community licence excludes the EU, UK and South Korea.

### Cited Findings
- Stability AI Community License: free for individuals or organisations under US$1M annual revenue; above that an Enterprise licence is required (primary: Stability licence page) — [Stability AI license](https://stability.ai/license); same split reported for Stable Audio Open Small — [TechCrunch, 2025-05-14](https://techcrunch.com/2025/05/14/stability-ai-releases-an-audio-generating-model-that-can-run-on-smartphones)
- Stability's Arm launch post calls Open Small "free for commercial and non-commercial use under the permissive Stability AI Community License", omitting the revenue condition; the licence text itself carries the US$1M cap — [Stability x Arm post](https://stability.ai/news/stability-ai-and-arm-release-stable-audio-open-small-enabling-real-world-deployment-for-on-device-audio-control); contrast [Stability AI license](https://stability.ai/license)
- Stable Audio Open Small was released with Arm in May 2025 for on-device (smartphone) generation — [TechCrunch](https://techcrunch.com/2025/05/14/stability-ai-releases-an-audio-generating-model-that-can-run-on-smartphones)
- Stable Audio 3.0 (announced 20 May 2026): open-weight members are **Small SFX** (sound effects, on-device), **Small** (music up to 2 min) and **Medium** (music up to 6:20), all under the Community License on Hugging Face; **Large** is API / enterprise self-hosting only. Post gives no parameter counts or VRAM; says 3.0 "will be available on ComfyUI and other platforms" (primary) — [Stability: Meet Stable Audio 3](https://stability.ai/news-updates/meet-stable-audio-3-the-model-family-built-for-artistic-experimentation-with-open-weight-models); release date also in [Digital Music News, 2026-05-21](https://www.digitalmusicnews.com/2026/05/21/stability-ai-3-0-release/) and [The Decoder](https://the-decoder.com/stability-ai-launches-stable-audio-3-0-with-up-to-six-minute-tracks-and-open-weights/)
- MMAudio (video and/or text to audio): code MIT; **weights CC-BY-NC 4.0**; authors "do not guarantee that the pre-trained models are suitable for commercial use"; ~6 GB VRAM in 16-bit; trained and defaults to 8 s clips, quality may drop far from 8 s; text-to-audio works by omitting `--video` (primary) — [MMAudio GitHub](https://github.com/hkchengrex/MMAudio)
- ThinkSound (NeurIPS 2025) and its follow-up PrismAudio (ICLR 2026, released 2026-03-24 on the `prismaudio` branch): README states code, models and dataset are "for research and educational purposes only", commercial use not permitted; the same page also says "all other code and models are released under the Apache License 2.0" (internal conflict, unresolved); its bundled Stable Audio Open VAE is under the Stability Community License (primary) — [ThinkSound GitHub](https://github.com/FunAudioLLM/ThinkSound)
- HunyuanVideo-Foley: Tencent Hunyuan Community License Agreement (primary NOTICE) — [HF NOTICE](https://huggingface.co/tencent/HunyuanVideo-Foley/blob/main/NOTICE); licence does not apply in the EU, UK and South Korea — [search summary of licence text, HF repo](https://huggingface.co/tencent/HunyuanVideo-Foley/tree/main)
- HunyuanVideo-Foley VRAM: XXL (default) ~20 GB, ~12 GB with offload; XL ~16 GB, ~8 GB with offload; weights released 2025-08-28, XL 2025-09-29; community ComfyUI nodes (if-ai/ComfyUI_HunyuanVideoFoley with FP8 + CPU offload, phazei/ComfyUI-HunyuanVideo-Foley); documented use is text+video-to-audio, text-only not documented (primary) — [HunyuanVideo-Foley GitHub](https://github.com/Tencent-Hunyuan/HunyuanVideo-Foley)

### Inferences
- For a game sold commercially by a small studio (<US$1M revenue), Stable Audio Open / Stable Audio 3.0 Small SFX are the only verified commercially usable ML SFX generators in this survey; everything video-to-audio is effectively research-only or region-limited.
- Video-to-audio models are a weak fit for sprite games anyway: they are trained on real-world video (VGGSound, AudioSet) and produce Foley/realistic sound in ~8 s windows, not tight 0.1-0.5 s UI blips or chiptune.
- Because ThinkSound bundles the Stable Audio Open VAE, even its "Apache" parts inherit the Stability Community License's conditions.

### Gaps
- No primary source checked for: AudioLDM 2, Tango 2, TangoFlux, AudioX, Stable Audio 3.0 Small SFX parameter count/VRAM/max length, or Stable Audio Open 1.0's 47 s limit. Unverified recollection: AudioLDM 2 weights CC-BY-NC-SA; Tango 2 / TangoFlux weights non-commercial (TangoFlux under a Stability-derived licence because it uses the SAO VAE); Stable Audio Open 1.0 generates up to ~47 s at 44.1 kHz stereo. Verify on the model cards before citing.
- No practical reports found on quality for very short game SFX (jump, coin, hit, footsteps, UI blips) or on 8-bit/chiptune ability of any of these models.
- MMAudio model sizes are in its `docs/MODELS.md`, not fetched.

## Music: which local models make game music, loops and chiptune, and under what licence?

### Takeaway
MiniMax Music 3 (open weights August 2026, ~11B total system) and ACE-Step 1.5 (January/February 2026, 2B base runs in <4 GB VRAM, MIT) are the two strongest verified local song generators; Stable Audio 3.0 Small/Medium cover instrumental music under the Stability Community License. MiniMax's custom licence allows commercial use with a US$20M revenue threshold and requires "MiniMax-Music3" displayed in a commercial product's UI; secondary sources misreport it as CC-BY-NC or CC-BY-SA.

### Cited Findings
- MiniMax-Music3: Hugging Face `MiniMaxAI/MiniMax-Music3`; architecture 8B global LLM (fine-tuned from Qwen3-8B, Apache 2.0) + 0.6B local LLM + 2.4B flow-matching DiT (from Stable Audio code, MIT) + 123M decoder (DAC-based, MIT); full precision under 24 GB VRAM, ~22 GB with CPU offload, layer streaming fits 8 GB cards; CUDA required; songs up to ~5 min (9,000 frames at 25 fps); section tags include [Instrumental], [Solo], [Outro]; ComfyUI listed as a recommended framework (primary) — [HF model card](https://huggingface.co/MiniMaxAI/MiniMax-Music3)
- MiniMax-Music3 COMMUNITY LICENSE: grants use/modify/distribute; Section 3.2 requires prior written authorisation for commercial products when annual revenue (with affiliates) exceeds US$20M; commercial products must "prominently display 'MiniMax-Music3' on the user interface"; acceptable-use bans include military use; public machine-generated content must be disclosed; no territorial carve-out (primary) — [HF LICENSE](https://huggingface.co/MiniMaxAI/MiniMax-Music3/blob/main/LICENSE); "no territorial carve-out" also in [NYU RITS](https://rits.shanghai.nyu.edu/ai/minimax-opens-music-3-0-weights-no-territorial-carve-out-this-time)
- Conflicting secondary reports on MiniMax Music 3's licence (CC BY-NC 4.0 vs CC-BY-SA 4.0 vs commercial with attribution) — [MindStudio](https://www.mindstudio.ai/blog/minimax-music-3-open-weight), [Mervin Praison](https://mer.vin/news/minimax-music-3-is-open-weight-but-not-open-for-business/), [MarkTechPost, 2026-08-17](https://www.marktechpost.com/2026/08/17/minimax-releases-minimax-music3/); the LICENSE file above is authoritative
- MiniMax Music 3 weights released ~13-14 Aug 2026, ~57.4 GB repo, ComfyUI support same day; hosted `music-3.0` API from 16 Jul 2026; model card publishes no benchmark against competitors — [MarkTechPost](https://www.marktechpost.com/2026/08/17/minimax-releases-minimax-music3/), [ai-tldr](https://ai-tldr.dev/releases/minimax-music-3/)
- ACE-Step 1.5: paper arXiv 2602.00744 (submitted 31 Jan 2026); base 2B model runs locally in <4 GB VRAM; MIT-licensed and model card says generated music may be used commercially — [arXiv](https://arxiv.org/abs/2602.00744), [HF acestep-v15-base](https://huggingface.co/ACE-Step/acestep-v15-base/blob/main/README.md), [GitHub](https://github.com/ACE-Step/ACE-Step-1.5)
- ACE-Step 1.5 XL (2026-04-02): 4B DiT; 12 GB VRAM with offload + quantisation, 20 GB without; LoRA example 8 songs in ~1 h on a 3090 — [HF README mirror](https://huggingface.co/TTS-AGI/ACE-Step-1.5-Backup/blob/main/code/README.md)
- ACE-Step 1.5 release date conflicts: 28 Jan 2026 per [NYU RITS](https://rits.shanghai.nyu.edu/ai/ace-step-1-5-open-source-music-generation-that-rivals-commercial-ai/) vs 3 Feb 2026 per [Gigazine](https://gigazine.net/gsc_news/en/20260204-ace-step-music-generation) (also notes LoRA support and <4 GB VRAM)
- Stable Audio 3.0 Small (music up to 2 min) and Medium (up to 6:20), open weights, Stability Community License (<US$1M revenue) — [Stability](https://stability.ai/news-updates/meet-stable-audio-3-the-model-family-built-for-artistic-experimentation-with-open-weight-models)

### Inferences
- ACE-Step 1.5 (MIT, <4 GB) is the lowest-friction commercial choice; MiniMax Music 3 is permissive for any indie (threshold US$20M) but the UI-credit clause matters for a shipped game or tool.
- None of the sources describe seamless loop generation; loops will likely need post-processing (crossfade / cut at bar boundaries) or audio-to-audio repaint features.

### Gaps
- Chiptune/8-bit ability of any music model: no source found.
- Not verified: YuE (unverified recollection: Apache 2.0), DiffRhythm (unverified: Apache 2.0), SongBloom (licence unknown), MusicGen/AudioCraft (unverified recollection: code MIT, weights CC-BY-NC 4.0), ACE-Step 1.0.
- Whether MiniMax's licence grants rights in outputs is not explicit; it only makes the user "solely responsible" for outputs.

## Voices / TTS: which local TTS models clone voices or act emotions, and which are commercial?

### Takeaway
Commercially clean, verified: Kokoro (Apache 2.0, no cloning), Chatterbox (MIT, zero-shot cloning, watermark, retired by Resemble in Aug 2026), Qwen3-TTS (Apache 2.0, 3 s cloning, Jan 2026), Orpheus (Apache tag on a Llama-3.2 base, inline emotion tags). Non-commercial or restricted: F5-TTS weights (CC-BY-NC 4.0), XTTS-v2 (CPML), Higgs (Boson research licence), Fish Audio S2-Pro (research licence), VibeVoice (research only, original removed Sep 2025). IndexTTS-2.5 is royalty-free up to 100M MAU / RMB 1B revenue.

### Cited Findings
(all from a licence-checked survey verified 2026-11-11 unless noted) — [Cekura: 10 best open source TTS models (license-checked)](https://www.cekura.ai/blogs/open-source-tts)
- Kokoro 82M: Apache 2.0, commercial yes, preset voices only (no cloning), v1.0 27 Jan 2025.
- Chatterbox (Resemble AI): MIT, commercial yes but output watermarked; zero-shot cloning; Turbo accepts inline tags like [laugh]; Turbo 350M, Nano 110M, Multilingual V3 500M; retired Aug 2026 (still public, no bug fixes).
- Qwen3-TTS: Apache 2.0; 0.6B and 1.7B; cloning from a 3 s sample; released 22 Jan 2026.
- XTTS-v2: weights CPML 1.0.0 (code MPL-2.0), non-commercial; 6 s cloning; Coqui repo unmaintained, idiap fork active (v0.28).
- Orpheus: tagged Apache 2.0 but base is Llama-3.2-3B-Instruct (check Llama terms); inline emotion tags; base not trained for zero-shot cloning; README last dated May 2025.
- Dia2 (1B, 2B; Apache 2.0 but card says research/education use); Dia 1.6B needed ~4.4 GB bf16 / 7.9 GB fp32; English only, 2 min cap.
- Higgs TTS 3 (Boson AI): research non-commercial licence; commercial licence separate.
- IndexTTS-2.5 (bilibili): Bilibili Model Use License; royalty-free up to 100M monthly users or RMB 1B annual revenue; bars using it to improve other commercial AI models.
- VibeVoice Realtime 0.5B: MIT tag but cards say research and development only; preset voices; original VibeVoice-TTS code removed 5 Sep 2025; Realtime released 3 Dec 2025.
- Fish Audio S2-Pro: Fish Audio Research License (paid licence for commercial); Fish Audio Community License (from 13 Oct 2026, covers code and Drama 3) allows <US$500K revenue but not hosted TTS services; cloning from 10-30 s; ≥24 GB VRAM.
- CosyVoice 3 0.5B: Apache 2.0 tag but card has academic-purposes disclaimer; repo now QwenAudio/CosyVoice; Dec 2025.
- Pocket TTS 100M: MIT code, CC BY 4.0 weights, per-voice licences; runs on 2 CPU cores.
- F5-TTS pretrained weights: CC BY-NC 4.0; trained on Emilia (primary) — [HF SWivid/F5-TTS](https://huggingface.co/SWivid/F5-TTS)
- Corroboration that Chatterbox is retired/unmaintained and Qwen3-TTS is the strongest permissive cloning choice — [Cartesia](https://www.cartesia.ai/learn/open-source-tts), [AssemblyAI](https://www.assemblyai.com/blog/free-open-source-text-to-speech)

### Inferences
- For character voices in a commercial game: Qwen3-TTS (cloning) plus Kokoro (cheap narration/preset voices) is the cleanest stack; Chatterbox remains usable under MIT but unmaintained and watermarked; Orpheus for tagged emotion if Llama terms are acceptable.
- Cloning a real voice actor's voice is a consent/contract matter independent of the model licence.

### Gaps
- IndexTTS2 (as opposed to 2.5) licence and its emotion/duration control, Higgs Audio v2 specifics, OpenAudio S1-mini, VRAM for most models: not verified.
- Emotion control documented only for Orpheus and Chatterbox Turbo in the survey.

## Procedural / non-ML SFX tools (sfxr, jsfxr, bfxr, ChipTone)

### Takeaway
Not researched within budget; no sourced findings.

### Cited Findings
- None gathered.

### Inferences
- Given no verified ML model claims chiptune or sub-second UI blip quality, parametric synths remain the likely primary source for retro SFX, with ML used for organic/Foley sounds. (Inference, not sourced.)

### Gaps
- Unverified recollection: sfxr (DrPetter, MIT-style licence), jsfxr (browser port), bfxr (Increpare, Apache 2.0) and ChipTone (SFB Games, free web tool) generate 8-bit SFX from presets (pickup/coin, laser, explosion, power-up, hit, jump, blip). Output is the user's own. Verify licences on their pages.

## Vision LLMs and embeddings for asset QA, tagging and description

### Takeaway
By late 2026 the practical local VLMs are Qwen3.5 (Feb 2026, 0.8B-397B, Apache 2.0, every size multimodal, in Ollama), Qwen3-VL (Apache 2.0, Ollama `qwen3-vl`), Gemma 4 (Apache 2.0, Ollama `gemma4`), MiniCPM-V 4.6 (1.3B, Apache 2.0), GLM-4.6V-Flash 9B (MIT), Molmo2 (Apache 2.0, strong pointing) and InternVL3.5 (Apache 2.0, vLLM only). Llama 4's licence withholds multimodal rights from EU-domiciled users. For likeness and dedupe, SigLIP 2 (Apache 2.0) is permissive; DINOv3 is commercially usable under a custom Meta licence.

### Cited Findings
- Comparison table (memory at Q4_K_M) — [vdf.ai: Best local vision models 2026](https://vdf.ai/blog/best-local-vision-models/):
  - Qwen3.5: 0.8B, 2B, 4B, 9B, 27B dense; 35B-A3B, 122B-A10B, 397B-A17B MoE; Apache 2.0; vLLM, Ollama `qwen3.5` (0.8B-122B), llama.cpp; 9B 5.9 GB, 27B 17.0 GB, 35B-A3B 22.0 GB; image + video, 262K context; vendor-reported OCRBench 89.2 (9B), ScreenSpot Pro 65.2.
  - Qwen3-VL: 2B to 235B dense and MoE; Apache 2.0; vLLM, Ollama `qwen3-vl`, llama.cpp (GGUFs for 2B, 30B-A3B); 256K context.
  - Gemma 4: E2B, E4B, 12B, 26B-A4B, 31B; Apache 2.0; Ollama `gemma4`; E4B 4.9 GB, 31B 19.1 GB; object detection, pointing; image token budgets 70-1,120 per image.
  - Llama 4 Scout: 109B MoE (17B active); Llama 4 Community License; Q4 66.4 GB; multimodal licence rights not granted to EU-domiciled individuals/companies.
  - InternVL3.5: 1B to 241B-A28B; Apache 2.0; vLLM yes, not in Ollama library, llama.cpp only lists InternVL 2.5/3.
  - MiniCPM-V 4.6: 1.3B; Apache 2.0; Ollama `minicpm-v4.6`; Q4 0.8 GB.
  - GLM-4.6V / 4.6V-Flash: 106B and 9B; MIT; 9B 6.3 GB; native multimodal function calling; not in Ollama library.
  - Molmo2: 4B, 8B, O-7B; Apache 2.0; 8B 5.3 GB; strong grounding/pointing; vLLM, community GGUFs.
  - llama.cpp loads vision via a separate `--mmproj` projector file; vLLM has the broadest support.
- Qwen3.5 has no separate "-VL" line: vision is built into the family; released Feb 2026; Apache 2.0 (secondary) — [Codersera](https://codersera.com/blog/qwen-3-5-complete-guide-2026/), [MindStudio](https://www.mindstudio.ai/blog/what-is-qwen-3-5-alibaba-open-weight-model); later Qwen3.6 and Qwen3.8 exist — [LocalAIMaster](https://localaimaster.com/blog/qwen-3-local-setup-guide)
- SigLIP 2 so400m-patch14-384: Apache 2.0, ~1B params; intended for zero-shot classification, image-text retrieval and as a VLM vision encoder; embeddings can be extracted (primary) — [HF google/siglip2-so400m-patch14-384](https://huggingface.co/google/siglip2-so400m-patch14-384)
- DINOv3: custom DINOv3 License; Meta states commercial use allowed; redistribution must include the licence; bars military/warfare uses — [Meta DINOv3 blog](https://ai.meta.com/blog/dinov3-self-supervised-vision-model/), [DINOv3 License](https://ai.meta.com/resources/models-and-libraries/dinov3-license), [The Decoder](https://the-decoder.com/meta-makes-its-state-of-the-art-dinov3-image-analysis-model-available-for-commercial-projects/), [Roboflow](https://roboflow.com/blog/train-dinov3); a derivative HF card calls it "non-commercial", conflicting with Meta — [HF OpenDINOv3](https://huggingface.co/KeepParallel/OpenDINOv3/blob/main/README.md)

### Inferences
- For tagging/description in an app already speaking OpenAI-compatible APIs, Ollama-served Qwen3.5 9B (~6 GB) or Gemma 4 E4B (~5 GB) are the obvious defaults; Molmo2 / Gemma 4 pointing suits "where is the off-model part" questions.
- For "same character across frames" and dedupe, embedding cosine similarity (SigLIP 2 for semantic, DINOv3/DINOv2 for structural likeness) is cheaper and more deterministic than asking a VLM; pixel art at 16-64 px should be nearest-neighbour upscaled before embedding (inference, unsourced).

### Gaps
- No source found on how well any VLM judges pixel art specifically (off-model frames, palette adherence, consistent character across frames); no r/LocalLLaMA or r/aigamedev reports gathered.
- Not verified: Gemma 3 (unverified: Gemma Terms of Use, 4B/12B/27B multimodal), Florence-2 (unverified: MIT, 0.23B/0.77B, captioning/OCR/detection, not a chat model), GLM-4.5V (unverified: MIT), DINOv2 (unverified: Apache 2.0), OpenAI CLIP (unverified: MIT), LM Studio support (not mentioned in source).

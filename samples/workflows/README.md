# Sample workflows

Real ComfyUI workflows, exported in API format (File › Export (API)) unless their section says
otherwise, that the tests load to check asset-workbench and comfy-batch read graphs as ComfyUI
actually writes them. They are kept as exported: to change one, re-export it
from ComfyUI, never hand-edit it.

All but the describe one are also the app's bundled starters: asset-workbench keeps
identical copies in `src/asset_workbench/starters/`, so a re-export replaces both
([which template each is from](../../apps/asset-workbench/src/asset_workbench/starters/README.md)).

They come from Comfy Org's [workflow templates](https://github.com/Comfy-Org/workflow_templates),
MIT ([its licence](../../apps/asset-workbench/src/asset_workbench/starters/LICENSE-comfy-workflow-templates)),
some changed or exported again. A workflow only names its models: they are downloaded apart, under
licences of their own (the guide's *Models and licences* page).

Names follow ComfyUI's own templates: `<kind>_<model>_<task>.json`, lowercase
snake_case, where `kind` is one of asset-workbench's pipeline kinds (`image`,
`video`, `audio`, `text`).

| file                                      | kind  | does                                     |
| ----------------------------------------- | ----- | ---------------------------------------- |
| `image_qwen_image_2_1_edit.json`          | image | edits a picture from reference images    |
| `video_minimax_h3_image_to_video.json`    | video | animates a start frame, with sound       |
| `audio_minimax_music_3_text_to_song.json` | audio | writes a song from a caption and lyrics  |
| `audio_ace_step_1_5_text_to_song.json`    | audio | writes a song from tags and lyrics       |
| `audio_yue2_text_to_song.json`            | audio | writes a song from a style and lyrics    |
| `text_qwen3vl_4b_describe_image.json`     | text  | describes an image                       |

## image_qwen_image_2_1_edit

Qwen-Image 2.1 image edit: two `LoadImage` references (a portrait and a
garment) are batched into `TextEncodeQwenImage21`, and the instruction
("Replace costumes for the character") is first rewritten by a prompt-enhancer
LLM (`TextGenerate` with a long system prompt) unless its switch is turned off.
25 euler steps at cfg 1 on a 1024×1024 latent; an `ImageCompare` node shows
before and after.

| model file                                                  | folder              |
| ----------------------------------------------------------- | ------------------- |
| `qwen_image_2.1_int8_convrot.safetensors`                   | `diffusion_models/` |
| `qwen3vl_8b_int8_convrot.safetensors`                       | `text_encoders/`    |
| `qwen3.5_9b_qwen_image_2.1_pe_i2i.int8_convrot.safetensors` | `text_encoders/`    |
| `qwen_image_2.1_vae_bf16.safetensors`                       | `vae/`              |

Saves PNG under `Qwen_image_2.1`. asset-workbench's `make/test_comfy_service.py` reads it
(its title).

## video_minimax_h3_image_to_video

MiniMax H3 image to video + audio. A `LoadImage` start frame is scaled to a
`ResolutionSelector` size (1:1, 0.5 MP, multiple of 32); the prompt sits on
`MiniMaxH3ImageToVideo` itself (shot description, soundscape, music); the
length is a titled `PrimitiveFloat` in seconds (4) that a `ComfyMathExpression`
snaps to a valid frame count at 24 fps. Custom sampler: `res_multistep`, 20
steps, seed from a `SeedNode`. Video and audio are decoded separately and
joined by `CreateVideo`.

| model file                                         | folder              |
| -------------------------------------------------- | ------------------- |
| `minimax_h3_fl2va_pruned_int8_convrot.safetensors` | `diffusion_models/` |
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`     | `text_encoders/`    |
| `minimax_h3_video_vae_fp16.safetensors`            | `vae/`              |
| `minimax_h3_audio_vae_fp32.safetensors`            | `vae/`              |

Saves under `video/MiniMax_H3`. Used by asset-workbench's `make` tests
(`test_h3_pipeline.py`, `test_media_knobs.py`, e2e `test_video_knobs.py`):
the custom-sampler prompt, seed and start frame, and generate's video knobs
(size, duration).

## audio_minimax_music_3_text_to_song

MiniMax Music 3 text to music. `MiniMaxMusic3TextEncode` takes a `caption`
(style and mood) and `lyrics` (empty here, so instrumental), up to 60 s; 30
euler steps at cfg 1.7, seed from a `SeedNode`, tiled audio decode behind a
switch.

| model file                                                    | folder              |
| ------------------------------------------------------------- | ------------------- |
| `minimax_music3_dit_fp16.safetensors`                         | `diffusion_models/` |
| `minimax_music3_text_encoder_pruned_int8_convrot.safetensors` | `text_encoders/`    |
| `minimax_music3_dav.safetensors`                              | `vae/`              |

Saves MP3 (V0) under `audio/audio_minimax_music3`. Used by asset-workbench's
`make` tests (`test_music_pipeline.py`, e2e `test_track_card.py`,
`test_song_prompts.py`, `test_song_on_stage.py`): the prompt into `caption`,
lyrics beside it, tracks keeping the lyrics they were sung with.

## audio_ace_step_1_5_text_to_song

The template `audio_ace_step_1_5_checkpoint`: ACE-Step 1.5 turbo, as ComfyUI's **plain Save** writes it (not the API export). The prompt is
`tags` on `TextEncodeAceStepAudio1.5`, beside `lyrics`, tempo, key, time signature and language. A
primitive titled *Song Duration* feeds the latent's `seconds` and the encoder's `duration`, another
the seed of the encoder and of the `KSampler` (8 euler steps at cfg 1).

| model file                           | folder         |
| ------------------------------------ | -------------- |
| `ace_step_1.5_turbo_aio.safetensors` | `checkpoints/` |

Saves FLAC under `audio/ComfyUI`. Used by comfy-batch's `test_convert.py` and `test_params.py`, and
asset-workbench's `make/test_any_pipeline.py`.

## audio_yue2_text_to_song

The template `audio_yue2_text2music` (as of its commit `ea7faae6`): YuE2 3B, a **plain Save** too, the whole graph inside one subgraph. Its instance puts forward
Style, Lyrics, `mode`, ABC_planning, `max_duration`, `seed` and `ckpt_name`. Style and lyrics are
text nodes wired into both `YuE2GenerateABC` (the plan) and `YuE2GenerateMusic`.

| model file                         | folder         |
| ---------------------------------- | -------------- |
| `yue2_3b_int8_convrot.safetensors` | `checkpoints/` |

Saves FLAC under `audio/YuE2`. Used by the same tests.

## text_qwen3vl_4b_describe_image

Qwen3-VL 4B describing one image: `LoadImage` into `TextGenerate` ("what's in
the images", 512 tokens, thinking off), answer shown by `PreviewAny`. The
shape asset-workbench's describe-from-image and refine loop expect of a text
workflow.

| model file                          | folder           |
| ----------------------------------- | ---------------- |
| `qwen3vl_4b_fp8_scaled.safetensors` | `text_encoders/` |

Saves nothing; the text is read from the preview. Used by comfy-batch's
`test_describe.py`, which checks `describe_workflow_ok` accepts it, and by asset-workbench's
`make/test_comfy_service.py` (its title).

# The bundled starters

ComfyUI workflows the app offers in every game. They come from Comfy Org's
[workflow templates](https://github.com/Comfy-Org/workflow_templates), under the MIT licence kept beside
them ([LICENSE-comfy-workflow-templates](LICENSE-comfy-workflow-templates)). The app itself credits them
in game › pipelines and settings › models (`shared/starter_credit.tsx`).

| starter                                   | template                                                                                                                                                          | how it differs                                         |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| `image_qwen_image_2_1_edit.json`          | [image_qwen_image_2_1_image_edit](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_qwen_image_2_1_image_edit.json)                         | exported again (API)                                   |
| `video_minimax_h3_image_to_video.json`    | [video_minimax_h3_i2v](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/video_minimax_h3_i2v.json)                                               | exported again (API)                                   |
| `audio_minimax_music_3_text_to_song.json` | [audio_minimax_music_3](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/audio_minimax_music_3.json)                                             | exported again (API)                                   |
| `audio_ace_step_1_5_text_to_song.json`    | [audio_ace_step_1_5_checkpoint](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/audio_ace_step_1_5_checkpoint.json)                             | as downloaded                                          |
| `audio_yue2_text_to_song.json`            | [audio_yue2_text2music](https://github.com/Comfy-Org/workflow_templates/blob/ea7faae6/templates/audio_yue2_text2music.json)                                         | as downloaded, at commit `ea7faae6`                    |
| `describe-qwen3vl.json`                   | [llm_qwen3vl_text_gen](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/llm_qwen3vl_text_gen.json)                                               | the same nodes, exported (API) with thinking on                |

A new starter gets a row here, its model's `starters` in `model_licences.json` (a test fails until
then) and its model files in the guide's *Setting up ComfyUI*.

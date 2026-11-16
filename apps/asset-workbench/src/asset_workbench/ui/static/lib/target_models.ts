// The prompt formats prompt-forge can write (prompt_forge.system.TARGET_MODELS): [id, name, what it
// writes]. The prompts stage and the settings dialog offer the same choice.

import { w } from "./i18n.js";

export const TARGET_MODELS: [string, string, string][] = [
  ["qwen", "qwen", w("short image prompts")],
  ["h3", "h3", w("video + audio documents")],
  ["music", "music", w("Music 3 songs: a caption and lyrics")],
];

"use strict";

// The prompt library drawer on the prompts step: prompts and styles saved from any
// project, to search and to put into this batch. It only shows and reports; the
// stage owns the batch and the rules, so inserting, replacing and applying a style
// are the stage's to do.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconX } from "../ui/icons.js";
import { PromptsPane, StylesPane } from "../shared/prompt_panes.js";
import { ChipGroup } from "../ui/chip.js";

// `prompt` with a style's line added after it, as one more clause.
export function withStyle(prompt, line) {
  const text = prompt.trim();
  if (text.toLowerCase().includes(line.trim().toLowerCase())) return prompt;
  return text ? `${text.replace(/[\s,.;]+$/, "")}, ${line.trim()}` : line.trim();
}

// `replaceable` is true while exactly one prompt is open for editing: the one
// "replace" would swap.
export function PromptLibrary({
  count, revision, styles, rules, hasPrompts, replaceable,
  onInsert, onReplace, onRemove, onUntag, onSaveStyle, onAddToRules, onAppendToAll, onRemoveStyle, onClose,
}) {
  const [tab, setTab] = useState("prompts");
  return html`<aside class="plib" aria-label="prompt library">
    <div class="plib-head">
      <span class="plib-title">Library</span>
      <span class="grow"></span>
      <button type="button" class="icon-btn" aria-label="close the library" title="close" onClick=${onClose}>
        <${IconX} size=${14} /></button>
    </div>
    <${ChipGroup} className="plib-tabs" kind="tab" label="library" value=${tab} onChange=${setTab}
      options=${[["prompts", "prompts", count], ["styles", "styles", styles.length]]} />
    ${tab === "prompts"
      ? html`<${PromptsPane} revision=${revision} prefKey="prompts_drawer.query" replaceable=${replaceable} onInsert=${onInsert}
          onReplace=${onReplace} onRemove=${onRemove} onUntag=${onUntag} />`
      : html`<${StylesPane} styles=${styles} rules=${rules} hasPrompts=${hasPrompts} onSave=${onSaveStyle}
          onAddToRules=${onAddToRules} onAppendToAll=${onAppendToAll} onRemove=${onRemoveStyle} />`}
  </aside>`;
}

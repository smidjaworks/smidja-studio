"use strict";

// The two bars around the canvas: the options bar along the top, which
// follows the tool in hand, and the tool rail down the left. Both are
// props-only; index.js owns the settings they show, and each tool its own
// options (tools/).

import { html } from "../../../lib/html.js";
import { IconRedo, IconUndo } from "../../../ui/icons.js";
import { TOOLS } from "./tools/index.js";
import { keyOf } from "../../../lib/keymap.js";

// `tool` is the record of the tool in effect -- the hand while space is
// held, the restore brush while alt is -- not just the one selected.
export function OptionsBar({ tool, settings, setSettings, canUndo, canRedo, onUndo, onRedo, checkedCount = 0, palette, sample = null, shades = null, transform = null }) {
  return html`<div class="edit-options">
    <span class="tool-name">
      <span class="tool-glyph"><${tool.Icon} size="sm" /></span>
      ${tool.label}
    </span>
    <span class="vsep"></span>
    ${tool.Options &&
    html`<${tool.Options} tool=${tool} settings=${settings} setSettings=${setSettings} checkedCount=${checkedCount} palette=${palette} sample=${sample} shades=${shades} transform=${transform} />`}
    <span class="grow"></span>
    <button class="square-btn" title="undo (ctrl+z)" disabled=${!canUndo} onClick=${onUndo}>
      <${IconUndo} size="md" />
    </button>
    <button class="square-btn" title="redo (ctrl+shift+z)" disabled=${!canRedo} onClick=${onRedo}>
      <${IconRedo} size="md" />
    </button>
  </div>`;
}

export function ToolRail({ current, onPick }) {
  return html`<div class="tool-rail">
    ${TOOLS.map(
      (t) => html`${t.sep && html`<span class="rail-sep"></span>`}
        <button
          key=${t.id}
          class=${"tool" + (t.id === current ? " on" : "")}
          title=${t.label + " (" + keyOf("edit.tools", "tool." + t.id) + ")"}
          onClick=${() => onPick(t.id)}
        >
          <${t.Icon} size="lg" />
          <span class="tool-key">${keyOf("edit.tools", "tool." + t.id)}</span>
        </button>`
    )}
  </div>`;
}

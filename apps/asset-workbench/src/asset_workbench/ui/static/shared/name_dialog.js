"use strict";

// One line asked for: a new name for a board or a generate tab (the place says which in
// `label`). `onYes(name)` may return a promise; the dialog closes once it settles.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { TextField } from "../ui/components.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";

export function NameDialog({ title, label = t("board name"), max = 60, value = "", yes, onYes, onClose }) {
  const [name, setName] = useState(value);
  const { busy, run } = useAction();
  const go = () => { if (name.trim() && !busy) run(() => onYes(name.trim()), { onDone: (ok) => ok !== false && onClose() }); };
  return html`<${Dialog} label=${title} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <${TextField} label=${label} value=${name} maxLength=${max} autoFocus onInput=${(e) => setName(e.currentTarget.value)} onEnter=${go} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${busy || !name.trim()} onClick=${go}>${busy ? "…" : yes}</button>
    </div>
  <//>`;
}

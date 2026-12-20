// One setting on a settings page: its name and a line on what it is for on the left, the control
// on the right ("saved ✓" by the name for a moment after it was kept, a refusal under the row).
// `wide` puts the control under the words, across the row (a folder field with its list); `narrow`
// gives a short number a narrower column (a form's rows, ui/form_rows.tsx, are these rows).
// `crumb` names the section above the name, where a search gathered rows from every section.
// Rows stand in a `SettingGroup`, a panel with a line between them.

import type { JSX } from "preact";
import { classes } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { IconCheck } from "./icons.js";

// `warn` is a line under the row that is not a refusal (a key that also runs something else).
type SettingRowProps = {
  label: Children;
  hint?: Children;
  crumb?: Children;
  saved?: boolean;
  error?: Children;
  warn?: Children;
  wide?: boolean;
  narrow?: boolean;
  children?: Children;
};

export function SettingRow({
  label, hint = null, crumb = null, saved = false, error = null, warn = null, wide = false, narrow = false, children,
}: SettingRowProps): JSX.Element {
  return (
    <div class={classes("set-row", wide && "wide", !wide && narrow && "narrow")}>
      <div class="set-row-words">
        {crumb && <span class="set-row-crumb">{crumb} ›</span>}
        <span class="set-row-name">{label}{saved && <span class="field-saved"><IconCheck size="xs" /> {t("saved")}</span>}</span>
        {hint && <span class="set-row-hint">{hint}</span>}
      </div>
      <div class="set-row-control">{children}</div>
      {error && <p class="set-row-error" role="alert">{error}</p>}
      {!error && warn && <p class="set-row-warn">{warn}</p>}
    </div>
  );
}

// `title` is drawn as the group's head (a place's name over its keys); `label` names it either way.
type SettingGroupProps = { label?: string; title?: Children; children?: Children };

export function SettingGroup({ label, title = null, children }: SettingGroupProps): JSX.Element {
  return (
    <div class="set-group" role="group" aria-label={label}>
      {title && <div class="set-group-title">{title}</div>}
      {children}
    </div>
  );
}

// The buttons after a parameter's caption (canvas 2026-12-27, C): back to the workflow's saved
// value, once it is changed, and an × that puts an added one away. A changed one's caption turns
// `--accent-info` with them (`.knob-label:has(.param-back)`), as its fold's line does.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { IconButton } from "../ui/icon_button.js";
import { IconUndo, IconX } from "../ui/icons.js";

type ParamMarksProps = { label: string; saved: unknown; isChanged: boolean; onBack: () => void; onAway?: (() => void) | null };

const SAID_MAX = 60;

// The saved value as a button names it, a long text cut.
function savedWords(saved: unknown): string {
  const text = String(saved ?? "");
  return text.length > SAID_MAX ? text.slice(0, SAID_MAX - 1) + "…" : text;
}

export function ParamMarks({ label, saved, isChanged, onBack, onAway = null }: ParamMarksProps): JSX.Element | null {
  if (!isChanged && !onAway) return null;
  const words = savedWords(saved);
  return <span class="param-marks">
    {isChanged && <IconButton icon={IconUndo} size="sm" className="param-back" onClick={onBack}
      label={words ? t("{what} back to the saved {value}", { what: label, value: words }) : t("{what} back to empty, as saved", { what: label })} />}
    {onAway && <IconButton icon={IconX} size="sm" onClick={onAway} label={t("put {what} away", { what: label })}
      hint={t("put {what} away; the workflow's saved value is used", { what: label })} />}
  </span>;
}

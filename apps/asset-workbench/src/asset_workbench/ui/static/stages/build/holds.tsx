// A position held longer, the same on the sheet's animations and on the scene (canvas
// MLVWGWDS26dGAm4NevsYAT, U): a field of how long the position in view plays, ×2, and the keys h
// (hold it twice as long) and shift+h (let it go). Where the hold is kept is the caller's: the
// sheet writes it into its holds knob (`6=280`), the scene into its document's holds.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { NumberField } from "../../ui/fields.js";
import { t } from "../../lib/i18n.js";

export const MAX_HOLD_MS = 60000; // compose.py's MAX_HOLD_MS
const MIN_HOLD_MS = 10;

// The position in view (from 0), its own hold (null: none), how long it plays without one, and
// how a hold is kept; `typed` when it comes from the field, whose keystrokes undo as one step.
// `label` names what is held when it is more than the position (several steps chosen at once).
export type Holding = {
  position: number; held: number | null; own: number; hold: (ms: number | null, typed?: boolean) => void; label?: string;
};

const doubled = (holding: Holding) => Math.min(MAX_HOLD_MS, (holding.held ?? holding.own) * 2);

// The keys' handlers, for the caller's useKeymap scope (its `hold` and `release` actions): nothing
// to hold, and the key is left to others.
export function holdKeys(holding: Holding | null) {
  return {
    hold: () => (holding ? (holding.hold(doubled(holding)), true) : false),
    release: () => (holding ? (holding.hold(null), true) : false),
  };
}

type HoldRowProps = { holding: Holding; title: string };

// How long the position in view plays, typed: empty plays it as it would without, ×2 doubles it.
// A number is kept once it is one the server takes (10 ms or more), so typing 400 sends no 4.
export function HoldRow({ holding, title }: HoldRowProps): JSX.Element {
  const { position, held, own, hold, label } = holding;
  const [text, setText] = useState(held == null ? "" : String(held));
  useEffect(() => setText(held == null ? "" : String(held)), [held, position, label]);
  const typed = (value: string) => {
    setText(value);
    const asNumber = Number(value);
    if (value.trim() === "") hold(null, true);
    else if (Number.isInteger(asNumber) && asNumber >= MIN_HOLD_MS && asNumber <= MAX_HOLD_MS) hold(asNumber, true);
  };
  return (
    <div class={"hold-row" + (held != null ? " held" : "")}>
      <NumberField label={label ?? t("position {n} plays", { n: position + 1 })} unit="ms" min={String(MIN_HOLD_MS)} max={MAX_HOLD_MS} step="10"
        stepper={false} placeholder={String(own)} value={text} title={title}
        onInput={(e) => typed(e.currentTarget.value)} />
      <button type="button" class="btn tonal small" title={t("hold it twice as long (h)")}
        onClick={() => hold(doubled(holding))}>×2</button>
      {held != null && <button type="button" class="btn text small" title={t("let it go (shift+h)")}
        onClick={() => hold(null)}>{t("as the timing says")}</button>}
      <span class="hint">{t("h holds it twice as long · shift+h lets it go")}</span>
    </div>
  );
}

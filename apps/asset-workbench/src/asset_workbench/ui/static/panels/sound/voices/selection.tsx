// Several lines at once, in the selection bar: recorded, so many takes of each, or the named ones
// among them taken out (a line of the story goes in the story).

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { t, tn } from "../../../lib/i18n.js";
import { RemoveDialog } from "../../../shared/remove_dialog.js";
import { RemoveSelected, SelectionBar } from "../../../shared/selection_bar.js";
import { IconMic } from "../../../ui/icons.js";
import { SelectBox } from "../../../ui/select.js";
import { MOST_TAKES } from "../take_parts.js";
import { isNamed, linesText } from "./model.js";
import type { Line } from "./model.js";
import type { Voices } from "./use_voices.js";

type LinesBarProps = { lines: Line[]; voices: Voices; onClear: () => void; onRemove: (lines: Line[]) => void };

export function LinesBar({ lines, voices, onClear, onRemove }: LinesBarProps): JSX.Element {
  const [takes, setTakes] = useState(2);
  const named = lines.filter(isNamed);
  const sayable = lines.filter((line) => line.state !== "none" && !voices.work.lines.has(line.id));
  const isHeld = !sayable.length || voices.down !== null || voices.isAsking;
  return (
    <SelectionBar count={lines.length} label={t("selected lines")} onClear={onClear}>
      <button type="button" class="btn filled small" disabled={isHeld} title={sayable.length ? undefined : t("nobody can say them yet, or they are in line already")}
        onClick={() => { void voices.record({ lines: sayable.map((line) => line.id), takes }); }}><IconMic size="sm" /> {t("record")}</button>
      <SelectBox label={t("how many takes")} value={takes} options={Array.from({ length: MOST_TAKES }, (_, at) => ({ value: at + 1, label: tn(at + 1, "{n} take each", "{n} takes each") }))}
        onChange={(event) => setTakes(Number(event.currentTarget.value))} />
      {named.length > 0 && <RemoveSelected count={named.length} onClick={() => onRemove(named)} />}
    </SelectionBar>
  );
}

type RemoveLinesProps = { lines: Line[]; voices: Voices; onDone: () => void; onClose: () => void };

export function RemoveLines({ lines, voices, onDone, onClose }: RemoveLinesProps): JSX.Element {
  const lost = lines.flatMap((line) => line.takes).filter((take) => !take.library_id).length;
  return (
    <RemoveDialog what={lines.length === 1 ? lines[0].name : linesText(lines.length)} action={lines.length === 1 ? t("remove line") : tn(lines.length, "remove {n} line", "remove {n} lines")}
      goes={lost ? [[t("takes that are not in assets"), lost]] : undefined} lead={lines.length === 1 ? undefined : t("Goes with them:")}
      stays={t("A take that was used stays in assets.")} onClose={onClose}
      onConfirm={() => voices.remove(lines.map((line) => line.id)).then((isGone) => { if (isGone) onDone(); return isGone; })} />
  );
}

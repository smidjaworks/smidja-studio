// Many lines at once (voices canvas 2026-12-27): written or pasted on the left, one to a row as the
// story's script writes them; as they are read on the right, where one that cannot be added says
// what it needs.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { t, tc, tn } from "../../../lib/i18n.js";
import { useAction } from "../../../ui/action.js";
import { DataTable } from "../../../ui/data_table.js";
import type { Column } from "../../../ui/data_table.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { DialogFoot } from "../../../ui/dialog_foot.js";
import { TextArea } from "../../../ui/fields.js";
import { refusalOf, typedLine } from "./model.js";
import type { Typed } from "./model.js";

// A row as it is read; `refusal` is why it cannot be added.
type Read = { at: number; text: string; line: Typed | null; refusal: string | null };

// Each row that is not empty as it is read; a name used before, here or by the character, is taken.
function readLines(text: string, taken: ReadonlySet<string>): Read[] {
  const names = new Set(taken);
  return text.split("\n").filter((row) => row.trim()).map((row, at) => {
    const line = typedLine(row);
    const refusal = !line ? t("needs a name") : names.has(line.name.toLowerCase()) ? t("name is taken") : refusalOf(line);
    if (line) names.add(line.name.toLowerCase());
    return { at, text: row.trim(), line, refusal };
  });
}

const columns: () => Column<Read>[] = () => [
  { id: "called", label: t("called"), width: "120px", cell: ({ line }) => <span class="mono">{line?.name ?? "–"}</span> },
  { id: "words", label: t("words"), cell: ({ line, text }) => <span class="dt-text">{line?.words ?? text}</span> },
  { id: "emotion", label: t("emotion"), width: "110px", cell: ({ line }) => line?.emotion && <span class="chip">{line.emotion}</span> },
  { id: "state", label: "", width: "130px", cell: ({ refusal }) => <span class={refusal ? "hint warn" : "hint"}>{refusal ?? tc("voices", "new")}</span> },
];

type ManyLinesProps = {
  name: string;
  taken: ReadonlySet<string>;
  onAdd: (lines: Typed[]) => Promise<boolean>;
  onClose: () => void;
};

export function ManyLinesDialog({ name, taken, onAdd, onClose }: ManyLinesProps): JSX.Element {
  const [text, setText] = useState("");
  const { busy, run } = useAction();
  const read = readLines(text, taken);
  const good = read.flatMap(({ line, refusal }) => (line && !refusal ? [line] : []));
  const left = read.filter(({ refusal }) => refusal !== null);
  const title = t("lines for {name}", { name });
  // What was not added stays written: all of it when the server refused, else what needs mending.
  const onAdded = (isAdded: boolean): void => {
    if (isAdded && left.length) setText(left.map((row) => row.text).join("\n"));
    else if (isAdded) onClose();
  };
  const outcome = left.length > 0 ? t("{n} of {count} can be added", { n: good.length, count: read.length }) : t("each becomes a line to record");
  return (
    <Dialog size="tool" label={title} onClose={onClose} locked={busy}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body two-pane">
        <div class="two-pane-main"><span class="field-cap">{t("one line each: the name the game calls it (emotion, intent): words")}</span>
          <TextArea bare autoFocus className="notes-box mono" rows={14} label={tc("voices", "lines")} value={text} onInput={(event) => setText(event.currentTarget.value)}
            placeholder={"hurt (in pain, wants it to stop): Not the ribs again.\nlevel_up (delighted): Oh, I felt that one."} /></div>
        <div class="two-pane-main"><span class="field-cap">{t("as it is read")}</span>
          <DataTable<Read> label={t("as it is read")} columns={columns()} groups={[{ key: "read", rows: read }]} keyOf={(row) => String(row.at)} atOf={(row) => row.at}
            empty={<p class="hint">{t("write a line on the left to see it here")}</p>} /></div>
      </div>
      <DialogFoot outcome={outcome} onCancel={onClose} busy={busy} disabled={!good.length} commit={good.length ? tn(good.length, "add {n} line", "add {n} lines") : t("add")}
        onCommit={() => { void run(() => onAdd(good), { onDone: onAdded }); }} />
    </Dialog>
  );
}

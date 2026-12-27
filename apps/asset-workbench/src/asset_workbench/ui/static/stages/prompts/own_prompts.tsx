// Prompts you write yourself, with no model involved (prompts canvas 2026-10-31, O1B2): *+ my own*
// on the prompts step opens one dialog with one field. What the field makes is decided from what
// is in it, never by a switch: a choice in braces, "{fire|ice} {fox|wolf} mage", is a matrix
// (canvas G3) that adds every combination, each row labelled and kept with the words it took; a
// pasted list (numbered, bulleted, one a line or blank lines between) adds one prompt per item.
// Under the field the prompts it adds, each with a box to leave it out. The reading is
// own_prompts_model.ts's. Closed before they are added, what was written stays (`ownDrafts`).

import type { JSX } from "preact";
import { t, tn, tw, w } from "../../lib/i18n.js";
import { usePref } from "../../lib/prefs.js";
import { createDrafts, useDraft } from "../../lib/unsaved.js";
import { EmptyState } from "../../ui/empty.js";
import { IconText } from "../../ui/icons.js";
import { Check, checkedOf } from "../../ui/toggles.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { toggled } from "../../lib/collections.js";
import { TagEditor } from "../../shared/tag_editor.js";
import { MATRIX_ASK, MATRIX_MAX, readOwn } from "./own_prompts_model.js";
import type { MadeRow, OwnReading, OwnRow } from "./own_prompts_model.js";

export { MATRIX_ASK, MATRIX_MAX, detectMode, expand, matrixRows, readOwn, splitPasted } from "./own_prompts_model.js";


// The ways the helper card offers, each with what to put in the field.
const WAYS = [
  { code: "{red|blue} slime", text: "{red|blue} slime", says: w("a choice in braces: one prompt for each word") },
  { code: "{fire|ice} {fox|wolf}", text: "{fire|ice} {fox|wolf} mage", says: w("two choices: every pair, 2 × 2 = 4") },
  { code: "{big|} slime", text: "{big|} slime", says: w("an empty word: with it and without") },
  { code: "1. a fox  2. a wolf", text: "1. a fox, side view\n2. a wolf, side view", says: w("a numbered or bulleted list: one prompt per item") },
  { code: "\\{ \\| \\}", text: null, says: w("a brace or a bar you mean as written") },
];
type Way = (typeof WAYS)[number];
const sayWay = (way: Way): string => tw(way.says);

// What the field's hint says of how a paste was read.
const modeLine = (mode: OwnReading["mode"]): string => ({
  numbered: t("a numbered list: one prompt per item"),
  blank: t("blank lines between: one prompt per block"),
  lines: t("one prompt per line"),
  one: "",
})[mode];

type MadeListProps = { made: MadeRow[]; off: Set<string>; onFlip: (prompt: string, on: boolean) => void };

// The prompts the field adds, each with its box; one already in the batch is shown, left out.
function MadeList({ made, off, onFlip }: MadeListProps): JSX.Element {
  return <div class="own-list">{made.map((row, i) => <div key={i}
    class={"own-item" + (row.twin !== undefined || off.has(row.prompt) ? " off" : "")}>
    <Check ariaLabel={t("add prompt {n}", { n: i + 1 })} disabled={row.twin !== undefined}
      checked={row.twin === undefined && !off.has(row.prompt)} onChange={(event) => onFlip(row.prompt, checkedOf(event))} />
    <span class="own-item-label">{row.label || t("no label")}</span>
    <span class="own-item-text">{row.prompt}
      {row.twin !== undefined && <span class="hint"> · {row.twin === null
        ? t("repeated above") : t("already in the batch ({label})", { label: row.twin })}</span>}</span>
  </div>)}</div>;
}

type AddsProps = Omit<MadeListProps, "made"> & { read: OwnReading; chosen: number; sure: number; onSure: (count: number) => void };

// "adds N prompts": the list, or why there is none, and the tick a big matrix waits for.
function Adds({ read, chosen, off, sure, onFlip, onSure }: AddsProps): JSX.Element {
  const isTooMany = read.count > MATRIX_MAX;
  return <div role="group" aria-label={t("what will be added")}>
    <div class="own-adds-head">
      <span class="field-cap">{tn(chosen, "adds {n} prompt", "adds {n} prompts")}</span>
      <span class="grow"></span>
      {read.made.length > 1 && <span class="hint">{t("untick one to leave it out")}</span>}
    </div>
    {isTooMany
      ? <EmptyState inline needs title={t("{n} prompts is too many", { n: read.count })}>{t("At most {max} at once: take a choice out.", { max: MATRIX_MAX })}</EmptyState>
      : read.made.length === 0
      ? <EmptyState inline icon={IconText} title={t("nothing yet")}>{t("type a prompt above, or paste a list")}</EmptyState>
      : <MadeList made={read.made} off={off} onFlip={onFlip} />}
    {read.count > MATRIX_ASK && !isTooMany && <Check
      label={t("yes, all {n}: each is rendered as many times as generate says", { n: read.count })}
      checked={sure === read.count} onChange={(event) => onSure(checkedOf(event) ? read.count : 0)} />}
  </div>;
}

type HelperProps = { onTry: (text: string) => void; onHide: () => void };

// The card of ways to write several at once, each with a "try".
function Helper({ onTry, onHide }: HelperProps): JSX.Element {
  return <aside class="own-help" aria-label={t("ways to write several")}>
    <div class="own-help-head"><span class="field-cap">{t("ways to write several")}</span><span class="grow"></span>
      <button type="button" class="btn text small" onClick={onHide}>{t("hide")}</button></div>
    {WAYS.map((way) => <div class="own-way" key={way.code}>
      <code>{way.code}</code>
      {way.text
        ? <button type="button" class="btn text small" aria-label={t("try {code}", { code: way.code })}
            onClick={() => way.text && onTry(way.text)}>{t("try")}</button>
        : <span></span>}
      <span class="hint">{sayWay(way)}</span>
    </div>)}
    <p class="hint">{t("Labels come from the chosen words (fire · fox); a typed label goes in front. At most {max} at once.", { max: MATRIX_MAX })}</p>
  </aside>;
}

type OwnOptions = { tags: string[]; save: boolean };

// What was written and not added yet. `off`: left out by their words, so a row stays unticked while
// the field changes around it. `sure`: the count of a big matrix that was agreed to.
type OwnDraft = OwnOptions & { text: string; label: string; off: string[]; sure: number };
const NOT_WRITTEN: OwnDraft = { text: "", label: "", tags: [], save: false, off: [], sure: 0 };
const ownDrafts = createDrafts<OwnDraft>({ asks: (kept) => !!kept.text });

// The dialog's fields and what they make: the text and label, the rows left out, the tick a big
// matrix waits for, and whether "add" can go.
function useOwnPrompts(rows: ReadonlyArray<{ prompt: string; label: string }>) {
  const { draft: { text, label, tags, save, sure, ...draft }, set, forget } = useDraft(ownDrafts, "own", NOT_WRITTEN);
  const off = new Set(draft.off);
  const read = readOwn(text, label.trim(), rows);
  const chosen = read.made.filter((row) => row.twin === undefined && !off.has(row.prompt));
  const isTooMany = read.count > MATRIX_MAX;
  const isUnsure = read.count > MATRIX_ASK && sure !== read.count;
  return { text, label, tags, save, off, sure, read, chosen, forget,
    isTooMany, isUnsure, isBlocked: chosen.length === 0 || isTooMany || isUnsure,
    setText: (next: string) => set({ text: next }), setLabel: (next: string) => set({ label: next }),
    setTags: (change: (now: string[]) => string[]) => set((now) => ({ tags: change(now.tags) })),
    setSave: (next: boolean) => set({ save: next }), setSure: (count: number) => set({ sure: count }),
    flip: (prompt: string, on: boolean) => set((now) => ({ off: [...toggled(new Set(now.off), prompt, !on)] })),
    tryText: (example: string) => set({ text: example, off: [] }) };
}

type OwnPromptsDialogProps = {
  rows: ReadonlyArray<{ prompt: string; label: string }>;
  knownTags?: ReadonlyArray<string>;
  onAdd: (items: OwnRow[], options: OwnOptions) => void;
  onClose: () => void;
};

// The dialog. `rows` the batch now (a prompt already in it is left out); `knownTags` offered
// when typing a tag; `onAdd(items, {tags, save})` adds them, and keeps them in the game's saved
// prompts too when `save`.
export function OwnPromptsDialog({ rows, knownTags = [], onAdd, onClose }: OwnPromptsDialogProps): JSX.Element {
  const own = useOwnPrompts(rows);
  const [isHelperShown, setHelperShown] = usePref("prompts.own.helper", true, { scope: "global" });
  const handleAdd = () => {
    if (own.isBlocked) return;
    onAdd(own.chosen.map(({ label, prompt, axes }) => ({ label, prompt, axes })), { tags: own.tags, save: own.save });
    own.forget();
  };
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) { event.preventDefault(); handleAdd(); }
  };
  const said = modeLine(own.read.mode);

  return <Dialog size="tool" label={t("add your own prompts")} onClose={onClose}>
    <DialogHeader title={t("add your own prompts")} onClose={onClose} />
    <div class="dialog-body own-body" onKeyDown={handleKeyDown}>
      <div class="own-main">
        <TextArea label={t("prompt")} ariaLabel={t("your prompt")} rows="3" value={own.text} autoFocus
          placeholder={t("A 2D pixel art sprite of a deer, side view, carrying a lantern")}
          onInput={(event) => own.setText(event.currentTarget.value)} hint={said || null} />
        {!isHelperShown && <button type="button" class="btn text small own-ways" onClick={() => setHelperShown(true)}>{t("ways to write several")}</button>}
        <Adds read={own.read} chosen={own.chosen.length} off={own.off} sure={own.sure} onFlip={own.flip} onSure={own.setSure} />
        <div class="own-fields">
          <label class="field"><span>{t("label (optional)")}</span>
            <TextField bare value={own.label} ariaLabel={t("label (optional)")}
              placeholder={own.read.braces ? t("from the words") : t("Variation N")}
              onInput={(event) => own.setLabel(event.currentTarget.value)} /></label>
          <div><TagEditor tags={own.tags} suggestions={knownTags}
            onAdd={(tag) => own.setTags((now) => [...now, tag])} onRemove={(tag) => own.setTags((now) => now.filter((x) => x !== tag))} /></div>
        </div>
        <Check label={t("also add them to the game's saved prompts")} checked={own.save}
          onChange={(event) => own.setSave(checkedOf(event))} />
      </div>
      {isHelperShown && <Helper onTry={own.tryText} onHide={() => setHelperShown(false)} />}
    </div>
    <DialogFoot outcome={t("added as they are, no model involved")} onCancel={onClose} disabled={own.isBlocked}
      title={own.isTooMany ? t("at most {max} prompts at once", { max: MATRIX_MAX }) : own.isUnsure ? t("tick that you want all of them first") : ""}
      onCommit={handleAdd} commit={tn(own.chosen.length, "add {n} prompt", "add {n} prompts")} />
  </Dialog>;
}

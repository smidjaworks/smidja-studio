// Prompts you write yourself, with no model involved (prompts canvas 2026-10-31, O1B2): *+ my own*
// on the prompts step opens one dialog with one field. What the field makes is decided from what
// is in it, never by a switch: a choice in braces, "{fire|ice} {fox|wolf} mage", is a matrix
// (canvas G3) that adds every combination, each row labelled and kept with the words it took; a
// pasted list (numbered, bulleted, one a line or blank lines between) adds one prompt per item.
// Under the field the prompts it adds, each with a box to leave it out. The reading is
// own_prompts_model.ts's.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { usePref } from "../../lib/prefs.js";
import { EmptyState } from "../../ui/empty.js";
import { IconText } from "../../ui/icons.js";
import { Check } from "../../ui/toggles.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { toggled } from "../../lib/collections.js";
import { TagEditor } from "../../shared/tag_editor.js";
import { MATRIX_ASK, MATRIX_MAX, readOwn } from "./own_prompts_model.js";
import type { MadeRow, OwnReading, OwnRow } from "./own_prompts_model.js";

export { MATRIX_ASK, MATRIX_MAX, detectMode, expand, matrixRows, readOwn, splitPasted } from "./own_prompts_model.js";

const checkedOf = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

// The ways the helper card offers, each with what to put in the field.
const WAYS = [
  { code: "{red|blue} slime", text: "{red|blue} slime", says: "a choice in braces: one prompt for each word" },
  { code: "{fire|ice} {fox|wolf}", text: "{fire|ice} {fox|wolf} mage", says: "two choices: every pair, 2 × 2 = 4" },
  { code: "{big|} slime", text: "{big|} slime", says: "an empty word: with it and without" },
  { code: "1. a fox  2. a wolf", text: "1. a fox, side view\n2. a wolf, side view", says: "a numbered or bulleted list: one prompt per item" },
  { code: "\\{ \\| \\}", text: null, says: "a brace or a bar you mean as written" },
];
type Way = (typeof WAYS)[number];
const sayWay = (way: Way): string => ({
  "a choice in braces: one prompt for each word": t("a choice in braces: one prompt for each word"),
  "two choices: every pair, 2 × 2 = 4": t("two choices: every pair, 2 × 2 = 4"),
  "an empty word: with it and without": t("an empty word: with it and without"),
  "a numbered or bulleted list: one prompt per item": t("a numbered or bulleted list: one prompt per item"),
  "a brace or a bar you mean as written": t("a brace or a bar you mean as written"),
} as Record<string, string>)[way.says];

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
  return <div class="own-adds" role="group" aria-label={t("what will be added")}>
    <div class="own-adds-head">
      <span class="field-cap">{tn(chosen, "adds {n} prompt", "adds {n} prompts")}</span>
      <span class="grow"></span>
      {read.made.length > 1 && <span class="hint">{t("untick one to leave it out")}</span>}
    </div>
    {isTooMany
      ? <EmptyState inline needs title={t("{n} prompts is too many", { n: read.count })}>{t("At most {max} at once: take a choice out.", { max: MATRIX_MAX })}</EmptyState>
      : read.made.length === 0
      ? <EmptyState inline icon={IconText} title={t("nothing yet")}>{t("Type a prompt above, or paste a list.")}</EmptyState>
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

// The dialog's fields and what they make: the text and label, the rows left out, the tick a big
// matrix waits for, and whether "add" can go.
function useOwnPrompts(rows: ReadonlyArray<{ prompt: string; label: string }>) {
  const [text, setText] = useState("");
  const [label, setLabel] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [save, setSave] = useState(false);
  // Left out by their words, so a row stays unticked while the field changes around it.
  const [off, setOff] = useState<Set<string>>(() => new Set());
  const [sure, setSure] = useState(0);
  const read = readOwn(text, label.trim(), rows);
  const chosen = read.made.filter((row) => row.twin === undefined && !off.has(row.prompt));
  const isTooMany = read.count > MATRIX_MAX;
  const isUnsure = read.count > MATRIX_ASK && sure !== read.count;
  const flip = (prompt: string, on: boolean) => setOff((now) => toggled(now, prompt, !on));
  const tryText = (example: string) => { setText(example); setOff(new Set()); };
  return { text, setText, label, setLabel, tags, setTags, save, setSave, off, sure, setSure, read, chosen,
    isTooMany, isUnsure, isBlocked: chosen.length === 0 || isTooMany || isUnsure, flip, tryText };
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
  };
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) { event.preventDefault(); handleAdd(); }
  };
  const said = modeLine(own.read.mode);

  return <Dialog size="large" className="own-dialog" label={t("add your own prompts")} onClose={onClose}>
    <DialogHeader title={t("add your own prompts")} step={t("added as they are, no model involved")} onClose={onClose}>
      <span class="grow"></span>
      {!isHelperShown && <button type="button" class="btn text small" onClick={() => setHelperShown(true)}>{t("ways to write several")}</button>}
    </DialogHeader>
    <div class="dialog-body own-body" onKeyDown={handleKeyDown}>
      <div class="own-main">
        <TextArea label={t("prompt")} ariaLabel={t("your prompt")} rows="3" value={own.text} autoFocus
          placeholder={t("A 2D pixel art sprite of a deer, side view, carrying a lantern")}
          onInput={(event) => own.setText(event.currentTarget.value)} hint={said || null} />
        <Adds read={own.read} chosen={own.chosen.length} off={own.off} sure={own.sure} onFlip={own.flip} onSure={own.setSure} />
        <div class="own-fields">
          <label class="field own-label"><span>{t("label (optional)")}</span>
            <TextField bare value={own.label} ariaLabel={t("label (optional)")}
              placeholder={own.read.braces ? t("from the words") : t("Variation N")}
              onInput={(event) => own.setLabel(event.currentTarget.value)} /></label>
          <div class="own-tags"><TagEditor tags={own.tags} suggestions={knownTags}
            onAdd={(tag) => own.setTags((now) => [...now, tag])} onRemove={(tag) => own.setTags((now) => now.filter((x) => x !== tag))} /></div>
        </div>
        <Check label={t("also add them to the game's saved prompts")} checked={own.save}
          onChange={(event) => own.setSave(checkedOf(event))} />
      </div>
      {isHelperShown && <Helper onTry={own.tryText} onHide={() => setHelperShown(false)} />}
    </div>
    <div class="dialog-footer">
      <span class="hint grow"><kbd>Ctrl Enter</kbd> {t("adds")} · <kbd>Esc</kbd> {t("closes")}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={own.isBlocked}
        title={own.isTooMany ? t("at most {max} prompts at once", { max: MATRIX_MAX }) : own.isUnsure ? t("tick that you want all of them first") : ""}
        onClick={handleAdd}>{tn(own.chosen.length, "add {n} prompt", "add {n} prompts")}</button>
    </div>
  </Dialog>;
}

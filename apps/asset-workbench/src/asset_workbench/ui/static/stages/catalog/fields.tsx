// The pieces every catalog form is made of: a captioned field, and the status, priority, notes and
// tags that characters, cells, scenes, backgrounds and assets all carry; and the delete that asks once.

import type { ComponentChildren, JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { PRIORITIES, STATUS_OPTIONS } from "../../shared/catalog_status.js";
import { IconMore, IconTrash } from "../../ui/icons.js";
import { useAction } from "../../ui/action.js";
import { MenuButton } from "../../ui/menus.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { TextArea } from "../../ui/fields.js";
import { TagEditor } from "../../shared/tag_editor.js";
import { listText, t } from "../../lib/i18n.js";

type FieldProps = { label?: ComponentChildren; hint?: string; as?: "div" | "label"; children?: ComponentChildren };

// A control under its caption, `hint` beside the caption. `as="label"` when it holds one input.
export function Field({ label, hint = "", as = "div", children }: FieldProps): JSX.Element {
  const head = label != null && <span class="knob-label">{label}{hint && <> <span class="hint">{hint}</span></>}</span>;
  return as === "label"
    ? <label class="knob cat-field">{head}{children}</label>
    : <div class="knob cat-field">{head}{children}</div>;
}

type StatusFieldProps = { value: string; onChange: (status: string) => void; none?: string | null; mixed?: boolean };

// `none` adds a first option for no status of its own (an asset falls back to its type's);
// `mixed` when what it is for has several (the value is then "").
export function StatusField({ value, onChange, none = null, mixed = false }: StatusFieldProps): JSX.Element {
  return (
    <Field label={t("status")}>
      <SelectBox label={t("status")} value={value} placeholder={none || (mixed ? t("mixed") : undefined)}
        options={none ? [{ value: "", label: none }, ...STATUS_OPTIONS] : STATUS_OPTIONS}
        onChange={(e) => onChange(e.currentTarget.value)} /></Field>
  );
}

type PriorityFieldProps = { value: string; onChange: (priority: string) => void; wide?: boolean; mixed?: boolean };

export function PriorityField({ value, onChange, wide = false, mixed = false }: PriorityFieldProps): JSX.Element {
  return (
    <Field label={t("priority")} hint={mixed ? t("mixed") : ""}>
      <Segmented wide={wide} label={t("priority")} value={value} onChange={onChange} options={PRIORITIES.map((p) => [p.id, p.label])} /></Field>
  );
}

type NotesFieldProps = { value: string; onChange: (notes: string) => void; label?: string; rows?: number; placeholder?: string };

export function NotesField({ value, onChange, label = t("notes"), rows = 3, placeholder }: NotesFieldProps): JSX.Element {
  return (
    <Field as="label" label={label}>
      <TextArea bare className="notes-box" rows={rows} label={label} value={value} placeholder={placeholder} onInput={(e) => onChange(e.currentTarget.value)} /></Field>
  );
}

type TagsFieldProps = { tags: string[]; onChange: (tags: string[]) => void; clean?: (tag: string) => string };

// `clean(tag)` is applied to a tag added (characters keep theirs lower case).
export function TagsField({ tags, onChange, clean = (tag) => tag }: TagsFieldProps): JSX.Element {
  const box = useRef<HTMLInputElement | null>(null);
  return (
    <Field>
      <TagEditor tags={tags} inputRef={box}
        onAdd={(tag) => onChange([...new Set([...tags, clean(tag)])])}
        onAddAll={(list) => onChange([...new Set([...tags, ...list.map(clean)])])} onRemove={(tag) => onChange(tags.filter((kept) => kept !== tag))} /></Field>
  );
}

type ConfirmButtonProps = { what: string; kind?: string; used?: string; onConfirm: () => unknown };

const sentence = (words: string): string => (words ? words[0].toUpperCase() + words.slice(1) + "." : "");

// remove… for a catalog item (canvas 2026-10-23, 4A): red text at the start of a drawer's foot or
// after a form's save and cancel, asking with RemoveAsk. `what` names it in the question ("this
// background") and `kind` on the button ("remove background"; without one, `what` less its "this");
// `used` says what uses it.
export function ConfirmButton({ what, kind, used = "", onConfirm }: ConfirmButtonProps): JSX.Element {
  const [isAsking, setAsking] = useState(false);
  return (
    <>
      <button type="button" class="btn text remove" onClick={() => setAsking(true)}>{t("remove…")}</button>
      {isAsking && <RemoveAsk what={what} kind={kind} used={used} onConfirm={onConfirm} onClose={() => setAsking(false)} />}
    </>
  );
}

export type RemoveAskProps = { what: string; kind?: string; used?: string; onConfirm: () => unknown; onClose: () => void };

// The shared RemoveDialog (canvas 2026-10-24, 1A) for a catalog item: what uses it said as a
// sentence under the question. A setup row's ⋯ asks with it too.
export function RemoveAsk({ what, kind, used = "", onConfirm, onClose }: RemoveAskProps): JSX.Element {
  return <RemoveDialog what={what} kind={kind ?? what.replace(/^(this|the) /, "")} stays={sentence(used) || undefined} onConfirm={onConfirm} onClose={onClose} />;
}

// What a form says while it holds something save has not written, and the way back: a character's
// and an area's head, a drawer's.
export function Unsaved({ onRevert }: { onRevert: () => void }): JSX.Element {
  return (
    <>
      <span class="hint" role="status"><span class="tabstrip-dot" aria-hidden="true"></span> {t("not saved")}</span>
      <button type="button" class="btn text small" title={t("put the form back as it is saved")} onClick={onRevert}>{t("revert")}</button>
    </>
  );
}

// The dot a list's row carries while its form holds something unsaved.
export const UnsavedDot = (): JSX.Element => <span class="tabstrip-dot" title={t("unsaved changes")} aria-label={t("unsaved changes")}></span>;

type RemoveInMoreProps = { name: string; dialog: (onClose: () => void) => JSX.Element };

// A thing's head ⋯ (TODO canvas 2026-12-19, ok-a3): "remove…" lives in it, never beside save, and
// opens the `dialog` that asks: a character's and an area's is CatalogRemoveDialog, which counts
// what goes with it on the server.
export function RemoveInMore({ name, dialog }: RemoveInMoreProps): JSX.Element {
  const [isAsking, setAsking] = useState(false);
  return (
    <>
      <MenuButton icon={<IconMore size="md" />} label={t("more for {name}", { name })} title={t("more")}
        items={[{ id: "remove", label: t("remove…"), danger: true, icon: <IconTrash size="md" /> }]} onPick={() => setAsking(true)} />
      {isAsking && dialog(() => setAsking(false))}
    </>
  );
}

// A count and how it is said, for usedBy: `say(n)` is its tn().
export const counted = (count: number, say: (n: number) => string): readonly [number, string] => [count, say(count)];

// What uses a catalog item, as the confirm says it ("3 animations use it"), or "" when nothing
// does: `counts` is [[n, "{n} thing" said for n], ...].
export function usedBy(counts: ReadonlyArray<readonly [number, string]>): string {
  const some = counts.filter(([count]) => count > 0);
  if (some.length === 0) return "";
  const things = listText(some.map(([, words]) => words));
  return some.length === 1 && some[0][0] === 1 ? t("{things} uses it", { things }) : t("{things} use it", { things });
}

type FormActionsProps = { canSave?: boolean; saveLabel?: string; onSave: () => unknown; onCancel: () => void; children?: ComponentChildren };

// Save and cancel under an inline form; `children` (its delete) after them. `onSave` answers its
// promise: until it settles a second press is ignored, so nothing is added twice.
export function FormActions({ canSave = true, saveLabel, onSave, onCancel, children }: FormActionsProps): JSX.Element {
  const saving = useAction();
  return (
    <div class="cat-row">
      <button type="button" class="btn filled" disabled={!canSave || saving.busy} aria-busy={saving.busy} onClick={() => saving.run(onSave)}>{saveLabel ?? t("save")}</button>
      <button type="button" class="btn text" onClick={onCancel}>{t("cancel")}</button>
      {children}
    </div>
  );
}

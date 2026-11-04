// A dialog's script (dialog.tsx): a column of rows, one line each, drawn by its kind, and the
// field a row turns into when clicked. Enter keeps the text and opens a new row under it, Escape
// leaves it, leaving the field keeps a change. The row at the foot adds lines at the end; × on a
// row takes it out.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { TextField } from "../../ui/fields.js";
import { EmptyState } from "../../ui/empty.js";
import { IconQuote, IconX } from "../../ui/icons.js";
import { Avatar } from "../../shared/catalog_status.js";
import { GLYPH } from "./flow_model.js";
import { portraitUrl } from "./model.js";
import type { DialogLine, DialogView } from "./model.js";

const WHAT: Record<string, () => string> = { background: () => t("background"), music: () => t("music"), sound: () => t("sound") };
const OWED_WORDS: Record<string, () => string> = {
  character: () => t("no such character"),
  portrait: () => t("no portrait"),
  background: () => t("no picture"),
  area: () => t("no such area"),
  dialog: () => t("no such dialog"),
};
const NEW_LINE_HINT = (): string => t("Name: words · ♪ ▣ 🔊 · ‣ · == · → · ends");

type LineInputProps = { value: string; label: string; placeholder?: string; onKeep: (text: string) => void; onLeave: () => void; autoFocus?: boolean };

// A row's text as it is written (the grammar), kept with Enter or on leaving, left with Escape.
function LineInput({ value, label, placeholder, onKeep, onLeave, autoFocus = true }: LineInputProps): JSX.Element {
  const [text, setText] = useState(value);
  const box = useRef<HTMLInputElement | null>(null);
  // Enter kept the text already: the blur that follows must not keep it again.
  const isKept = useRef(false);
  useEffect(() => { if (autoFocus) box.current?.focus(); }, []);
  const handleEnter = (): void => { const clean = text.trim(); if (!clean) return; isKept.current = true; onKeep(clean); setText(""); };
  const handleBlur = (): void => {
    if (isKept.current) { isKept.current = false; return; }
    const clean = text.trim();
    if (clean && clean !== value) onKeep(clean);
    else onLeave();
  };
  return <TextField bare={true} className="script-input mono" label={label} value={text} placeholder={placeholder} inputRef={box} maxLength={2200}
    onInput={(e) => setText(e.currentTarget.value)} onEnter={handleEnter}
    onKeyDown={(e) => { if (e.key === "Escape") { e.preventDefault(); isKept.current = true; onLeave(); } }} onBlur={handleBlur} />;
}

type LineBodyProps = { line: DialogLine; owed: JSX.Element[]; dialogs: DialogView["dialogs"]; onOpenDialog: (id: string) => void };

function SayBody({ line, owed }: LineBodyProps): JSX.Element {
  return (
    <>
      <span class="script-speaker">
        {line.who ? <Avatar name={line.who.name} size="s" src={portraitUrl(line.who)} /> : null}
        <b>{line.speaker}</b>
        {line.expression && <span class="chip">{line.expression}</span>}
        {line.cue && <span class="chip">🔊 {line.cue}</span>}
        {owed}
      </span>
      <span class="script-words">{line.text || <span class="hint">{t("(no words yet)")}</span>}</span>
    </>
  );
}

function JumpBody({ line, owed, dialogs, onOpenDialog }: LineBodyProps): JSX.Element {
  const target = dialogs.find((dialog) => dialog.id === line.target);
  return (
    <span class="script-jump">→ <b>{line.text}</b>
      {line.condition && <i class="hint">{t("if {condition}", { condition: line.condition })}</i>}
      {target ? <button type="button" class="btn text small" onClick={(e) => { e.stopPropagation(); onOpenDialog(target.id); }}>{t("open")}</button> : owed}</span>
  );
}

// A row's body, drawn by its kind.
function LineBody(props: LineBodyProps): JSX.Element {
  const { line, owed } = props;
  if (line.kind === "say") return <SayBody {...props} />;
  if (line.kind === "state") {
    return <span class="script-state"><span class="mono">{GLYPH[line.what]}</span><span class="micro">{WHAT[line.what] ? WHAT[line.what]() : line.what}</span><b>{line.text}</b>{owed}</span>;
  }
  if (line.kind === "choice") {
    return (
      <span class="script-choice">‣ “{line.text}”
        {line.target && <span class="hint">→ {line.target}</span>}
        {line.condition && <i class="hint">{t("if {condition}", { condition: line.condition })}</i>}</span>
    );
  }
  if (line.kind === "label") return <span class="script-label"><b class="mono">== {line.text}</b></span>;
  if (line.kind === "jump") return <JumpBody {...props} />;
  return <span class="script-end"><b>{t("ends")}</b>{line.gives.length > 0 && <span class="hint">· {t("gives {flags}", { flags: line.gives.join(", ") })}</span>}</span>;
}

type RowProps = {
  line: DialogLine;
  isLit: boolean;
  isEditing: boolean;
  dialogs: DialogView["dialogs"];
  onEdit: () => void;
  onKeep: (text: string) => void;
  onLeave: () => void;
  onRemove: () => void;
  onOpenDialog: (id: string) => void;
};

// One row of the script, drawn by its kind; a click edits it.
function Row({ line, isLit, isEditing, onEdit, onKeep, onLeave, onRemove, onOpenDialog, dialogs }: RowProps): JSX.Element {
  const owed = line.owed.map((item) => <span key={item.kind + item.id} class="chip warn" title={item.name}>{OWED_WORDS[item.kind] ? OWED_WORDS[item.kind]() : item.kind}</span>);
  return (
    <div id={"line-" + line.id} class={"script-row " + line.kind + (isLit ? " lit" : "") + (isEditing ? " editing" : "")} role="listitem"
      aria-label={t("line {n}", { n: line.position + 1 })} onClick={isEditing ? undefined : onEdit}>
      <span class="script-n mono hint">{line.position + 1}</span>
      <span class="script-body">{isEditing
        ? <LineInput value={line.text_line} label={t("line {n}", { n: line.position + 1 })} onKeep={onKeep} onLeave={onLeave} />
        : <LineBody line={line} owed={owed} dialogs={dialogs} onOpenDialog={onOpenDialog} />}</span>
      {!isEditing && <button type="button" class="icon-btn script-x" title={t("take the line out")} aria-label={t("take line {n} out", { n: line.position + 1 })}
        onClick={(e) => { e.stopPropagation(); onRemove(); }}><IconX size="xs" /></button>}
    </div>
  );
}

// A row for a new line: after another (opened by Enter), or at the foot.
function NewRow({ label, autoFocus, onKeep, onLeave }: { label: string; autoFocus?: boolean; onKeep: (text: string) => void; onLeave: () => void }): JSX.Element {
  return (
    <div class="script-row new" role="listitem" aria-label={t("a new line")}><span class="script-n mono hint">+</span><span class="script-body">
      <LineInput value="" autoFocus={autoFocus} label={label} placeholder={NEW_LINE_HINT()} onKeep={onKeep} onLeave={onLeave} /></span></div>
  );
}

export type ScriptProps = {
  data: DialogView;
  blocks: Map<string, string | null>;
  picked: string | null;
  editing: string | null;
  adding: { after: string } | null;
  onEdit: (line: DialogLine) => void;
  onKeep: (line: DialogLine, text: string) => void;
  onLeave: () => void;
  onRemove: (line: DialogLine) => void;
  onAdd: (text: string, after: string | null) => void;
  onStopAdding: () => void;
  onOpenDialog: (id: string) => void;
};

export function Script({ data, blocks, picked, editing, adding, onEdit, onKeep, onLeave, onRemove, onAdd, onStopAdding, onOpenDialog }: ScriptProps): JSX.Element {
  return (
    <div class="script" role="list" aria-label={t("the script")}>
      {data.lines.length === 0 && !adding && <EmptyState inline icon={IconQuote} title={t("no lines yet")}>{t("Write the first line below: a name, a colon, the words. ♪ ▣ 🔊 change the music, the background or play a sound; ‣ is a choice, == a label, → a jump, ends the end.")}</EmptyState>}
      {data.lines.map((line) => <div key={line.id}>
        <Row line={line} isLit={!!picked && blocks.get(line.id) === picked} isEditing={editing === line.id} dialogs={data.dialogs}
          onEdit={() => onEdit(line)} onKeep={(text) => onKeep(line, text)} onLeave={onLeave} onRemove={() => onRemove(line)} onOpenDialog={onOpenDialog} />
        {adding && adding.after === line.id && <NewRow label={t("a new line after line {n}", { n: line.position + 1 })}
          onKeep={(text) => onAdd(text, line.id)} onLeave={onStopAdding} />}
      </div>)}
      {!adding && <NewRow autoFocus={data.lines.length === 0} label={t("a new line")} onKeep={(text) => onAdd(text, null)} onLeave={() => {}} />}
      <span class="hint script-hint">{t("a name and a colon adds a line · (expression) [cue] after the name · ♪ ▣ 🔊 a state change · ‣ a choice, → where it goes, if … its condition · == a label · → a jump · ends · gives …")}</span>
    </div>
  );
}

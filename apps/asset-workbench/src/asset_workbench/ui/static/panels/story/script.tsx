// A dialog's script (dialog.tsx): a column of rows, one line each, drawn by its kind, and the
// field a row turns into when clicked. Enter keeps the text and opens a new row under it, Escape
// leaves it, leaving the field keeps a change; a line that is refused stays in its field. The row at
// the foot adds lines at the end; × on a row takes it out.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { TextField } from "../../ui/fields.js";
import { EmptyState } from "../../ui/empty.js";
import { IconQuote, IconX } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { SaidLine, ScriptRow, owedMarks } from "../../shared/story_rows.js";
import { GLYPH } from "./flow_model.js";
import type { DialogLine, DialogView } from "./model.js";

const WHAT: Record<string, () => string> = { background: () => t("background"), music: () => t("music"), sound: () => t("sound") };
const NEW_LINE_HINT = (): string => t("Name: words · ♪ ▣ 🔊 · ‣ · == · → · ends");

// Keeps a row's text, answering whether it was; `goesOn` (Enter) opens a new row under it.
type KeepText = (text: string, goesOn: boolean) => Promise<boolean>;
type LineInputProps = { value: string; label: string; placeholder?: string; onKeep: KeepText; onLeave: () => void; autoFocus?: boolean };

// A row's text as it is written (the grammar), kept with Enter or on leaving, left with Escape.
function LineInput({ value, label, placeholder, onKeep, onLeave, autoFocus = true }: LineInputProps): JSX.Element {
  const [text, setText] = useState(value);
  const box = useRef<HTMLInputElement | null>(null);
  // The text was sent, and neither refused nor typed over since: a blur or another Enter sends nothing.
  const isSent = useRef(false);
  const isLeft = useRef(false); // Escape: the blur that follows keeps nothing
  useEffect(() => { if (autoFocus) box.current?.focus(); }, []);
  // A new row's field is free for the next line at once; a refused text comes back into it.
  const keep = (clean: string, goesOn: boolean): void => {
    isSent.current = true;
    if (!value) setText("");
    onKeep(clean, goesOn).then((isKept) => {
      if (isKept) return;
      isSent.current = false;
      setText((now) => now || clean);
    });
  };
  const handleInput = (typed: string): void => { isSent.current = false; isLeft.current = false; setText(typed); };
  const handleEnter = (): void => { const clean = text.trim(); if (clean && !isSent.current) keep(clean, true); };
  const handleBlur = (): void => {
    if (isLeft.current || isSent.current) { isLeft.current = false; return; }
    const clean = text.trim();
    if (clean && clean !== value) keep(clean, false);
    else onLeave();
  };
  return <TextField bare={true} className="script-input mono" label={label} value={text} placeholder={placeholder} inputRef={box} maxLength={2200}
    onInput={(e) => handleInput(e.currentTarget.value)} onEnter={handleEnter}
    onKeyDown={(e) => { if (e.key === "Escape") { e.preventDefault(); isLeft.current = true; onLeave(); } }} onBlur={handleBlur} />;
}

type LineBodyProps = { line: DialogLine; owed: JSX.Element[]; dialogs: DialogView["dialogs"]; onOpenDialog: (id: string) => void };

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
  if (line.kind === "say") return <SaidLine who={line.who} speaker={line.speaker} expression={line.expression} intent={line.intent} cue={line.cue} text={line.text} owed={owed} />;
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
  onKeep: KeepText;
  onLeave: () => void;
  onRemove: () => void;
  onOpenDialog: (id: string) => void;
};

// One row of the script, drawn by its kind; a click edits it.
function Row({ line, isLit, isEditing, onEdit, onKeep, onLeave, onRemove, onOpenDialog, dialogs }: RowProps): JSX.Element {
  const label = t("line {n}", { n: line.position + 1 });
  const remove = <IconButton icon={IconX} size="xs" className="script-x" label={t("remove line {n}…", { n: line.position + 1 })} hint={t("remove the line…")}
    onClick={(e) => { e.stopPropagation(); onRemove(); }} />;
  return (
    <ScriptRow id={"line-" + line.id} n={line.position + 1} kind={line.kind} label={label} className={(isLit ? "lit" : "") + (isEditing ? " editing" : "")}
      onClick={isEditing ? undefined : onEdit} tail={isEditing ? null : remove}>
      {isEditing
        ? <LineInput value={line.text_line} label={label} onKeep={onKeep} onLeave={onLeave} />
        : <LineBody line={line} owed={owedMarks(line.owed)} dialogs={dialogs} onOpenDialog={onOpenDialog} />}
    </ScriptRow>
  );
}

// A row for a new line: after another (opened by Enter), or at the foot.
function NewRow({ label, autoFocus, onKeep, onLeave }: { label: string; autoFocus?: boolean; onKeep: KeepText; onLeave: () => void }): JSX.Element {
  return (
    <div class="script-row new" role="listitem" aria-label={t("a new line")}><span class="script-n mono hint">+</span><span class="script-body">
      <LineInput value="" autoFocus={autoFocus} label={label} placeholder={NEW_LINE_HINT()} onKeep={onKeep} onLeave={onLeave} /></span></div>
  );
}

type ScriptProps = {
  data: DialogView;
  blocks: Map<string, string | null>;
  picked: string | null;
  editing: string | null;
  adding: { after: string } | null;
  onEdit: (line: DialogLine) => void;
  onKeep: (line: DialogLine, text: string, goesOn: boolean) => Promise<boolean>;
  onLeave: () => void;
  onRemove: (line: DialogLine) => void;
  onAdd: (text: string, after: string | null, goesOn: boolean) => Promise<boolean>;
  onStopAdding: () => void;
  onOpenDialog: (id: string) => void;
};

export function Script({ data, blocks, picked, editing, adding, onEdit, onKeep, onLeave, onRemove, onAdd, onStopAdding, onOpenDialog }: ScriptProps): JSX.Element {
  return (
    <div class="script" role="list" aria-label={t("the script")}>
      {data.lines.length === 0 && !adding && <EmptyState inline icon={IconQuote} title={t("no lines yet")}>{t("Write the first line below: a name, a colon, the words. ♪ ▣ 🔊 change the music, the background or play a sound; ‣ is a choice, == a label, → a jump, ends the end.")}</EmptyState>}
      {data.lines.map((line) => <div key={line.id}>
        <Row line={line} isLit={!!picked && blocks.get(line.id) === picked} isEditing={editing === line.id} dialogs={data.dialogs}
          onEdit={() => onEdit(line)} onKeep={(text, goesOn) => onKeep(line, text, goesOn)} onLeave={onLeave} onRemove={() => onRemove(line)} onOpenDialog={onOpenDialog} />
        {adding && adding.after === line.id && <NewRow label={t("a new line after line {n}", { n: line.position + 1 })}
          onKeep={(text, goesOn) => onAdd(text, line.id, goesOn)} onLeave={onStopAdding} />}
      </div>)}
      {!adding && <NewRow autoFocus={data.lines.length === 0} label={t("a new line")} onKeep={(text, goesOn) => onAdd(text, null, goesOn)} onLeave={() => {}} />}
      <span class="hint script-hint">{t("a name and a colon adds a line · (expression, intent) [cue] after the name · ♪ ▣ 🔊 a state change · ‣ a choice, → where it goes, if … its condition · == a label · → a jump · ends · gives …")}</span>
    </div>
  );
}

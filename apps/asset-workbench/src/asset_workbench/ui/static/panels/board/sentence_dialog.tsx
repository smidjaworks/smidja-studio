// "start from a sentence…" (sentence dialog canvas 2026-10-27, B): one line in, notes and a palette
// out, listed under the line first. Each note is ticked to land, each colour pressed to stay in the
// swatch; the page places what is kept. The line stays, so "write again" asks once more.
//
// The writer may also read things on the board (sentence context canvas 2026-10-27, B): `reads`,
// the ids of what was selected when the dialog opened, shown as chips. "pick on the board…" folds
// the dialog into a bar over the board (`picking`), where a click ticks a thing; done or Enter
// brings the dialog back as it was. Pictures are described first; the writer builds on what it
// reads and offers no colour the board's swatches have.

import type { JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { defineKeys, keyOf, useKeymap } from "../../lib/keymap.js";
import { useAction } from "../../ui/action.js";
import { Check } from "../../ui/toggles.js";
import { TextArea } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Chip } from "../../ui/chip.js";
import { IconNote, IconPage, IconPalette, IconRectDashed } from "../../ui/icons.js";
import { useProgress } from "../../state/progress.js";
import { membersOf, ownName, pictureUrl } from "./model.js";
import type { BoardDoc, BoardItem } from "./model.js";
import { isContainer, kindFor } from "./kinds.js";
import { describePictures } from "./make.js";
import { chipName, describedOf, ideaOf, partsOf, readsSummary, scopeOf } from "./making.js";
import { t, tn, w } from "../../lib/i18n.js";

const MAX_SENTENCE = 600;
const MAX_CONTEXT = 12000;

// The bar's keys while things are ticked on the board (settings › keys).
defineKeys("board.pick", {
  done: { keys: ["enter", "escape"], label: w("back to the sentence"), fixed: true },
});

// What the writer wrote: notes, and the palette's colours.
export type Started = Answer<"startBoardFromSentence">;

// A chip's icon for what it names: a picture's thumbnail, a group, a swatch, a page or a note (the chat's chips too).
export function ChipIcon({ item }: { item: BoardItem }): JSX.Element {
  if (item.kind === "picture") return <img class="bd-reads-thumb" src={pictureUrl(item, 40)} alt="" />;
  if (isContainer(item)) return <IconRectDashed size="sm" />;
  if (kindFor(item).reads === "colours") return <IconPalette size="sm" />;
  return item.kind === "note" && item.page ? <IconPage size="sm" /> : <IconNote size="sm" />;
}

type PickBarProps = { count: number; summary: string; onNone: () => void; onDone: () => void };

// The dialog folded: a bar over the board while things are ticked there.
function PickBar({ count, summary, onNone, onDone }: PickBarProps): JSX.Element {
  useKeymap("board.pick", { done: (e) => { e.preventDefault(); onDone(); } });
  return (
    <div class="bd-bar bd-pick-bar" role="toolbar" aria-label={t("what the writer reads")} onPointerDown={(e) => e.stopPropagation()}>
      <span>{t("the writer reads")} <b>{tn(count, "{n} thing", "{n} things")}</b></span>
      {summary && <span class="hint">{summary}</span>}
      <span class="hint bd-pick-how">{t("click a thing to tick it; a group takes what it holds")}</span>
      <button type="button" class="btn text small" disabled={!count} onClick={onNone}>{t("none")}</button>
      <button type="button" class="btn filled small" title={`${t("done")} (${keyOf("board.pick", "done")})`} onClick={onDone}>{t("done")}</button>
    </div>
  );
}

export type SentenceDialogProps = {
  doc: BoardDoc;
  reads: ReadonlySet<string>;
  onReads: (reads: ReadonlySet<string>) => void;
  picking: boolean;
  onPicking: (isPicking: boolean) => void;
  onStarted: (started: Started) => void;
  onClose: () => void;
};

const flipped = <T,>(set: ReadonlySet<T>, key: T): Set<T> => (set.has(key) ? new Set([...set].filter((k) => k !== key)) : new Set([...set, key]));

// The line, what the writer wrote of it and what of that is kept, and the write: the pictures not
// described yet are described first (kept for "write again"), then the writer reads the board.
function useSentence({ doc, reads }: SentenceDialogProps) {
  const track = useProgress();
  const [sentence, setSentence] = useState("");
  const [wrote, setWrote] = useState<Started | null>(null);
  const [offNotes, setOffNotes] = useState<ReadonlySet<number>>(new Set());
  const [offColours, setOffColours] = useState<ReadonlySet<string>>(new Set());
  const [isPaletteOn, setPaletteOn] = useState(true);
  const [step, setStep] = useState("");
  // What each picture was described as, kept for "write again".
  const saidRef = useRef<Record<string, string>>({});
  const action = useAction({ inline: true });
  const scope = scopeOf(doc.items, reads);
  const parts = partsOf(doc, scope);
  const toDescribe = parts.pictures.filter((p) => !saidRef.current[p.id]);
  const write = () => action.run(async () => {
    if (toDescribe.length) {
      setStep(t("describing the pictures…"));
      Object.assign(saidRef.current, await describePictures(track, toDescribe));
    }
    setStep(t("writing…"));
    const context = ideaOf({
      name: (scope.group && ownName(scope.group)) || "", notes: parts.notes, described: describedOf(parts.pictures, saidRef.current),
      relations: parts.relations, colours: parts.colours, colourNames: parts.colourNames,
    }).slice(0, MAX_CONTEXT);
    return api.board.fromSentence(sentence.trim(), context);
  }, {
    onDone: (data) => { setWrote(data); setOffNotes(new Set()); setOffColours(new Set()); setPaletteOn(true); },
  });
  const notes = wrote ? wrote.notes.filter((_, i) => !offNotes.has(i)) : [];
  const colours = wrote && isPaletteOn ? wrote.colours.filter((colour) => !offColours.has(colour)) : [];
  return {
    sentence, setSentence, wrote, offNotes, flipNote: (at: number) => setOffNotes(flipped(offNotes, at)),
    offColours, flipColour: (colour: string) => setOffColours(flipped(offColours, colour)), isPaletteOn, setPaletteOn,
    step, action, scope, parts, toDescribe, write, notes, colours,
  };
}

type Sentence = ReturnType<typeof useSentence>;

// What the writer reads on the board: a chip each, none, and pick on the board….
function ReadsField({ props, sentence }: { props: SentenceDialogProps; sentence: Sentence }): JSX.Element {
  const { doc, reads, onReads, onPicking } = props;
  const { parts, scope, action: { busy } } = sentence;
  const owners = doc.items.filter((it) => reads.has(it.id));
  const summary = readsSummary(scope.things);
  const drop = (id: string) => onReads(new Set([...reads].filter((k) => k !== id)));
  return (
    <div class="handoff-field bd-reads">
      <div class="bd-reads-head">
        <span class="cap grow">{owners.length ? t("the writer also reads {things}", { things: summary || tn(owners.length, "{n} thing", "{n} things") })
          : t("the writer reads nothing on the board")}</span>
        {owners.length > 0 && <button type="button" class="btn text small" disabled={busy} onClick={() => onReads(new Set())}>{t("none")}</button>}
        <button type="button" class="btn tonal small" disabled={busy} onClick={() => onPicking(true)}>{t("pick on the board…")}</button>
      </div>
      {owners.length > 0 && <div class="bd-reads-chips" role="list" aria-label={t("what the writer reads")}>
        {owners.map((it) => <Chip key={it.id} label={chipName(it)} removeLabel={t("leave {name} out", { name: chipName(it) })}
          count={isContainer(it) ? membersOf(doc.items, it.id).length : null} onRemove={busy ? undefined : () => drop(it.id)}>
          <ChipIcon item={it} /><span class="bd-reads-name">{chipName(it)}</span></Chip>)}
      </div>}
      {(parts.pictures.length > 0 || parts.relations.length > 0) && <span class="hint">{[
        parts.pictures.length ? tn(parts.pictures.length, "{n} picture is described first.", "{n} pictures are described first.") : "",
        parts.relations.length ? tn(parts.relations.length, "{n} relation goes with them.", "{n} relations go with them.") : "",
      ].filter(Boolean).join(" ")}</span>}
    </div>
  );
}

// What lands on the board: the notes the writer wrote, each ticked, and its palette, each colour pressed.
function WroteList({ sentence, wrote }: { sentence: Sentence; wrote: Started }): JSX.Element {
  const { offNotes, flipNote, offColours, flipColour, isPaletteOn, setPaletteOn, action: { busy } } = sentence;
  return (
    <div class="handoff-field"><span class="cap">{t("what lands on the board")}</span>
      <ul class="bd-start-list" aria-label={t("what the writer wrote")}>
        {wrote.notes.map((note, i) => <li key={i} class={`bd-start-row${offNotes.has(i) ? " off" : ""}`}>
          <Check checked={!offNotes.has(i)} disabled={busy} ariaLabel={note.title || t("a note")} onChange={() => flipNote(i)}
            label={<span class="bd-start-text"><b>{note.title || t("a note")}</b><span class="hint">{note.text}</span></span>} /></li>)}
        {wrote.colours.length > 0 && <li class={`bd-start-row${isPaletteOn ? "" : " off"}`}>
          <Check checked={isPaletteOn} disabled={busy} ariaLabel={t("the palette")} onChange={() => setPaletteOn(!isPaletteOn)}
            label={<span class="bd-start-text"><b>{t("the palette")}</b>
              <span class="hint">{t("{kept} of {all} colours · press a colour to leave it out", { kept: wrote.colours.length - offColours.size, all: wrote.colours.length })}</span></span>} />
          <div class="bd-start-colours" role="group" aria-label={t("the colours")}>
            {wrote.colours.map((colour) => <button type="button" key={colour} class={`bd-colour${offColours.has(colour) ? " off" : ""}`}
              style={{ background: colour }} disabled={busy || !isPaletteOn} aria-pressed={!offColours.has(colour)} title={colour}
              aria-label={colour} onClick={() => flipColour(colour)}></button>)}
          </div></li>}
      </ul>
    </div>
  );
}

// The footer's yes: write (describing first), or add what is kept.
function yesOf({ wrote, toDescribe, notes, colours }: Sentence): string {
  if (!wrote) return toDescribe.length ? tn(toDescribe.length, "describe {n} picture, then write", "describe {n} pictures, then write") : t("write notes");
  if (notes.length && colours.length) return tn(notes.length, "add {n} note and the palette", "add {n} notes and the palette");
  if (notes.length) return tn(notes.length, "add {n} note", "add {n} notes");
  return colours.length ? t("add the palette") : t("add to the board");
}

export function SentenceDialog(props: SentenceDialogProps): JSX.Element {
  const { doc, reads, onReads, picking, onPicking, onStarted, onClose } = props;
  const sentence = useSentence(props);
  const { wrote, notes, colours, step, write, action: { busy, problem } } = sentence;
  const clean = sentence.sentence.trim();
  if (picking) {
    const owners = doc.items.filter((it) => reads.has(it.id));
    return <PickBar count={owners.length} summary={readsSummary(sentence.scope.things)} onNone={() => onReads(new Set())} onDone={() => onPicking(false)} />;
  }
  return (
    <Dialog label={t("start from a sentence")} className="bd-make-dialog" locked={busy} onClose={onClose}>
      <DialogHeader title={t("start from a sentence")} disabled={busy} onClose={onClose} />
      <div class="dialog-body bd-make">
        <label class="handoff-field"><span class="cap">{t("what is the game about?")}</span>
          <TextArea bare className="cat-notes bd-sentence" rows="3" label={t("the game in a sentence")} value={sentence.sentence}
            maxLength={MAX_SENTENCE} autoFocus disabled={busy}
            placeholder={t("a cozy platformer about a fox who carries lanterns through a forest at dusk")}
            onInput={(e) => sentence.setSentence(e.currentTarget.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && clean) { e.preventDefault(); write(); } }} />
          <span class="bd-count mono">{sentence.sentence.length} / {MAX_SENTENCE}</span></label>
        {doc.items.length > 0 && <ReadsField props={props} sentence={sentence} />}
        {wrote ? <>
          <WroteList sentence={sentence} wrote={wrote} />
          <span class="hint">{t("What is ticked lands in the middle of the board, selected. Change or remove any of it there.")}</span></>
          : <span class="hint">{t("The writer turns it into a few notes and a palette, listed here first: tick what should land on the board.")}</span>}
        {problem && <div class="note-error" role="alert">{problem}</div>}
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{busy ? step : wrote ? tn(wrote.notes.length, "the writer wrote {n} note", "the writer wrote {n} notes") : ""}</span>
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
        {wrote && <button type="button" class="btn tonal" disabled={busy || !clean} onClick={write}>{t("write again")}</button>}
        <button type="button" class="btn filled" disabled={busy || !clean || (!!wrote && !notes.length && !colours.length)}
          onClick={wrote ? () => onStarted({ notes, colours }) : write}>{yesOf(sentence)}</button>
      </div>
    </Dialog>
  );
}

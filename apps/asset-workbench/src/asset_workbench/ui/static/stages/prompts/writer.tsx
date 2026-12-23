// The prompts step's top (prompts.tsx): the writer is one line over the batch (what to write
// about, the target model, how many, and the button that adds, refills or replaces), its rules and
// axes folded under it; for a video pipeline that starts from a picture, the pictures to write
// clip prompts from above it.

import type { JSX } from "preact";
import { t, tn, tw, tx } from "../../lib/i18n.js";
import { ModelNotice } from "../../shared/model_status.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Knob, NumberField, TextArea, TextField } from "../../ui/fields.js";
import { SplitButton } from "../../ui/menus.js";
import { FoldSection } from "../../ui/fold_section.js";
import { targetOptions } from "../../lib/target_models.js";
import { pipelineFileName } from "../../lib/format.js";
import { IconImage } from "../../ui/icons.js";
import { Thumb } from "../../shared/thumb.js";
import * as api from "../../lib/api.js";
import { ClipPanel, picturesOf } from "../clip_sources.js";
import type { PipelineShape } from "../clip_sources.js";
import { SONG_MODES } from "./prompt_song.js";
import { axesOf, foldSummary } from "./prompts_model.js";
import type { BatchRow, DescribeUndo, SourcePicture, WriteMode } from "./prompts_model.js";
import type { ClipPictures } from "./use_clips.js";
import type { WriterLine } from "./use_writer.js";

type KindNoteProps = { shape: PipelineShape; rows: BatchRow[]; clips: ClipPictures; isWriting: boolean };

// A batch written for pictures, under a pipeline that makes clips from a picture: turn them into clip prompts.
export function KindNote({ shape, rows, clips, isWriting }: KindNoteProps): JSX.Element | null {
  if (!shape.fromPictures || clips.isKindNoteShut || !rows.some((row) => !row.culled) || rows.some((row) => row.source)) return null;
  const pictures = picturesOf(rows, clips.images);
  const kept = rows.filter((row) => !row.culled).length;
  const pipeline = <b>{pipelineFileName(shape.preset?.name)}</b>;
  return <div class="kind-note" role="status">
    <IconImage size="lg" />
    <span>{pictures.length
      ? tx("These {kept} prompts were written for pictures. {pipeline} makes a clip from a picture, and {n} of their renders are here to start from.", { kept, n: pictures.length, pipeline })
      : tx("These {kept} prompts were written for pictures. {pipeline} makes a clip from a picture.", { kept, pipeline })}</span>
    <span class="grow"></span>
    <button type="button" class="btn tonal small" disabled={isWriting}
      onClick={() => { clips.setWordsOpen(false); clips.setClipPics(picturesOf(rows, clips.images)); clips.setPicking("clips"); }}>{t("turn them into clip prompts")}</button>
    <button type="button" class="btn text small" onClick={() => clips.setKindNoteShut(true)}>{t("keep them as they are")}</button>
  </div>;
}

export function Clips({ clips, isWriting }: { clips: ClipPictures; isWriting: boolean }): JSX.Element {
  return <ClipPanel images={clips.images} chosen={clips.clipPics} note={clips.motion} onNote={clips.setMotion}
    bases={clips.bases} onBase={clips.setBase}
    disabled={isWriting} onChoose={() => { clips.loadImages(); clips.setPicking("clips"); }}
    kept={clips.keep.kept} onFiles={clips.addClipFiles}
    onRemove={(id) => clips.setClipPics((now) => now.filter((x) => x !== id))} />;
}

type MadeFromProps = {
  fromPrompt: string | null;
  reference: SourcePicture | null;
  isReferenceGone: boolean;
  describeUndo: DescribeUndo | null;
  onGone: () => void;
  onAskAgain: () => void;
  onUndo: () => void;
};

// What the anchor was made from: a prompt of the batch, or a picture described (to ask again), and its undo.
export function MadeFrom({ fromPrompt, reference, isReferenceGone, describeUndo, onGone, onAskAgain, onUndo }: MadeFromProps): JSX.Element | null {
  if (!fromPrompt && !reference) return null;
  return <div class="writer-from">
    {fromPrompt
      ? <span class="hint">{tx("made from {source}", { source: <b>{fromPrompt}</b> })}</span>
      : reference && <>{!isReferenceGone && <Thumb src={api.prompts.referenceUrl(reference.file, 64)} lazy={false} onError={onGone} />}
        <span class="hint">{tx("made from {source}", { source: <b>{reference.name}</b> })}{reference.origin ? ` · ${reference.origin}` : ""}</span>
        {isReferenceGone
          ? <span class="hint">{t("image no longer stored")}</span>
          : <button type="button" class="btn text small" onClick={onAskAgain}>{t("ask again")}</button>}</>}
    {describeUndo && <button type="button" class="btn text small" onClick={onUndo}>{t("undo insert")}</button>}
  </div>;
}

type IdeaFieldProps = { line: WriterLine; cue: string; anchorRef: { current: HTMLTextAreaElement | null }; onDescribe: () => void };

// What to write about, and "from an image".
function IdeaField({ line, cue, anchorRef, onDescribe }: IdeaFieldProps): JSX.Element {
  return <label class="writer-idea">
    <span class="writer-cue">{cue}</span>
    <TextArea bare inputRef={anchorRef} rows="1" value={line.anchor} label={cue === t("write about") ? t("anchor prompt (or a rough idea)") : cue}
      onInput={(event) => line.setAnchor(event.currentTarget.value)}
      placeholder={line.isMusic ? t("a calm temple theme for a fox spirit platformer, female alto, koto and soft strings")
        : t("a deer, side view, pixel art")} />
    <button type="button" class="btn text small" onClick={onDescribe}>
      <IconImage size="sm" /> {t("from an image")}</button>
  </label>;
}

export type WriteButton = { label: string; items: MenuItem[]; isDanger: boolean; canWrite: boolean; isMenuDisabled: boolean; onWrite: () => void; onMode: (mode: WriteMode) => void };

type WriterProps = Omit<IdeaFieldProps, "cue"> & {
  idea: string;
  isFromPictures: boolean;
  clips: ClipPictures;
  shape: PipelineShape;
  toWrite: number;
  isRefill: boolean;
  button: WriteButton;
  madeFrom: JSX.Element | null;
  fold: Omit<Parameters<typeof FoldSection>[0], "title" | "summary" | "changed" | "children">;
};

// The writer's line, then the song's mode, what the anchor was made from, and the rules and axes.
export function Writer({ line, idea, anchorRef, onDescribe, isFromPictures, clips, shape, toWrite, isRefill, button, madeFrom, fold }: WriterProps): JSX.Element {
  const axes = axesOf(line.axes);
  return <section class="writer" aria-label={t("write prompts")}>
    <ModelNotice what={t("writing prompts")} />
    <div class="writer-line">
      {isFromPictures
        ? <div class="writer-idea"><span class="hint">{tn(clips.clipPics.length, "one prompt per picture · {n} picture", "one prompt per picture · {n} pictures")}</span>
            <span class="grow"></span>
            <button type="button" class="btn text small" onClick={() => clips.setWordsOpen(true)}>{t("or start from words")}</button></div>
        : <IdeaField line={line} cue={idea} anchorRef={anchorRef} onDescribe={onDescribe} />}
      <div class="writer-model"><SelectBox label={t("target model")} value={line.target} options={targetOptions(line.forges)}
        onChange={(event) => line.pickTarget(event.currentTarget.value)} /></div>
      {!isFromPictures && <div class="writer-count"><NumberField hideLabel label={t("how many")} min="1"
        value={toWrite} disabled={isRefill}
        onInput={(event) => line.setCount(event.currentTarget.value)} /></div>}
      <SplitButton filled danger={button.isDanger} label={button.label}
        disabled={!button.canWrite} onClick={button.onWrite}
        menuLabel={t("what generate does")} menuDisabled={button.isMenuDisabled}
        items={button.items} onPick={(mode) => button.onMode(mode as WriteMode)} />
    </div>
    {shape.fromPictures && clips.isWordsOpen && <button type="button" class="btn text small words-fold"
      onClick={() => clips.setWordsOpen(false)}>{t("back to pictures")}</button>}
    {line.isMusic && <Knob label={t("what the writer is given")} className="song-mode">
      <Segmented label={t("what the writer is given")} value={line.song} onChange={line.setSong}
        options={SONG_MODES.map(([value, label, title]) => ({ value, label: tw(label), title: tw(title) }))} />
    </Knob>}
    {madeFrom}
    <FoldSection title={t("rules and axes")} summary={foldSummary(line.rules, axes)} changed={!!(line.rules.trim() || axes.length)} {...fold}>
      <TextArea label={t("rules for the writer (optional)")} value={line.rules} onInput={(event) => line.setRules(event.currentTarget.value)}
        placeholder={t("keep each prompt under 40 words, no background description, no wings")}
        hint={t("length, style, things to leave out; applied to every variation")} />
      <TextField label={t("axes (optional, comma-separated)")} value={line.axes}
        placeholder={t("element, rarity tier")}
        onInput={(event) => line.setAxes(event.currentTarget.value)} />
    </FoldSection>
  </section>;
}

// Make moves' first step (moves.tsx): the picture and which way it faces, what every move's words
// end with, the clip pipeline and its seeds, and a row per anim type with its length and words.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { Check, Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextArea } from "../../ui/fields.js";
import { SEED_LIMIT, pipelineLabel, startEdit } from "../../shared/edit_render.js";
import { Thumb } from "../../shared/thumb.js";
import * as api from "../../lib/api.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { FACES, KEEPS, LENGTHS, SEEDS, canClip, facedRows, instructionOf, isLengthy, lengthOverride, wayOf } from "./moves_model.js";
import type { AnimType, AskedMove, MoveRow } from "./moves_model.js";
import type { Moves } from "./moves.js";

const NO_ROW: MoveRow = { on: false, length: 2, text: "" };

// What the ask works out from the session and the knobs, and what it does.
export function useAsk(moves: Moves) {
  const { source, session, update, types, knobs } = moves;
  const [isDrafting, setDrafting] = useState(false);
  const clips = (knobs.workflows || []).filter(canClip);
  const row = (id: string): MoveRow => (session.rows || {})[id] || NO_ROW;
  const setRow = (id: string, change: Partial<MoveRow>) =>
    update((now) => ({ rows: { ...now.rows, [id]: { ...(now.rows || {})[id], ...change } } }));
  const chosen = types.filter((type) => row(type.id).on);
  const hasSeed = source.seed != null;
  const canSeed = hasSeed && source.seed! + knobs.seeds <= SEED_LIMIT; // hasSeed: the seed is a number
  const isReady = !!knobs.workflow && clips.some((wf) => wf.ref === knobs.workflow) && chosen.length > 0
    && chosen.every((type) => row(type.id).text.trim());
  return {
    clips, row, setRow, chosen, hasSeed, canSeed, isReady, isDrafting, setDrafting,
    isLengthy: isLengthy(knobs.lengthKnobs), fromSeed: knobs.sameSeed && canSeed,
    faceTo: (faces: string) => update((now) => facedRows(now, types, faces)),
  };
}

export type Ask = ReturnType<typeof useAsk>;

// Each chosen move's words asked of the writer, from the picture's name and the way it faces.
function draftAll(moves: Moves, ask: Ask) {
  const { source, session, showBanner } = moves;
  ask.setDrafting(true);
  Promise.all(ask.chosen.map((type) => api.prompts.motion({
    still: `${source.name}, facing ${wayOf(session.faces).replace(/^(to|towards|away from) the /, "")}`,
    note: `${type.name}: ${ask.row(type.id).text.trim()}`,
  }).then((made) => ask.setRow(type.id, { text: made.prompt.replace(/^the character /i, "") }))))
    .catch((error) => showBanner.error(error))
    .finally(() => ask.setDrafting(false));
}

// Every chosen move asked onto the render line; a library picture is copied into the project
// first, so the render line can load it. The dialog then closes: the jobs pill follows the clips.
function begin(moves: Moves, ask: Ask) {
  const { source, character, session, update, knobs, track, runKey, action, launch } = moves;
  return action.run(async () => {
    const image = source.render || (await api.generate.keepSource({ library_id: source.library })).id;
    const asked: AskedMove[] = ask.chosen.map((type) => ({
      id: type.id, name: type.name, loops: !!type.loops, instruction: instructionOf(ask.row(type.id).text, session.keeps),
    }));
    for (const move of asked) {
      const length = ask.isLengthy ? lengthOverride(knobs.lengthKnobs, ask.row(move.id).length) : null;
      startEdit(track, runKey(move.id), {
        workflow: knobs.workflow, images: [image], instruction: move.instruction, seeds: knobs.seeds,
        ...(ask.fromSeed ? { seed: source.seed } : {}),
        ...(length ? { overrides: length } : {}),
        label: `${source.name} · ${move.name} · clip`,
        tags: ["moves", move.name, ...(character ? [character.name] : [])],
      }, t("{name} · {move} clip", { name: source.name, move: move.name }), knobs.seeds);
    }
    update({ phase: "pick", asked, picks: {}, ranges: {}, image });
    launch(tn(asked.length * knobs.seeds, "rendering {n} clip of {name}. Carry on; it is followed in the title bar.",
      "rendering {n} clips of {name}. Carry on; they are followed in the title bar.", { name: source.name }));
  });
}

type StepProps = { moves: Moves; ask: Ask };

export function AskBody({ moves, ask }: StepProps): JSX.Element {
  return (
    <div class="moves-ask">
      <AskPicture moves={moves} ask={ask} />
      <div class="moves-form">
        <AskKnobs moves={moves} ask={ask} />
        <div class="moves-head">
          <span class="fedit-cap">{t("moves · the game's animation types")}</span>
          <span class="grow"></span>
          <button type="button" class="btn text small" disabled={ask.isDrafting || !ask.chosen.length}
            title={t("ask the writer for each chosen move's words")} onClick={() => draftAll(moves, ask)}>
            {ask.isDrafting ? t("drafting…") : t("draft all with the writer")}</button>
        </div>
        <div class="move-rows" role="list" aria-label={t("moves")}>
          {moves.types.map((type) => <MoveRowLine key={type.id} type={type} ask={ask} />)}
        </div>
        <div class="moves-knobs">
          {ask.hasSeed && <Check label={t("start from its seed ({seed})", { seed: moves.source.seed })} checked={ask.fromSeed}
            disabled={!ask.canSeed} title={ask.canSeed ? "" : t("too high to count on from")}
            // Check's change comes from its checkbox
            onChange={(e) => moves.knobs.setSameSeed((e.currentTarget as HTMLInputElement).checked)} />}
        </div>
      </div>
    </div>
  );
}

// The picture every move starts from, the way it faces, and what every move's words end with.
function AskPicture({ moves, ask }: StepProps): JSX.Element {
  const { source, session, update } = moves;
  return (
    <div class="fedit-in">
      <span class="fedit-cap">{t("every move starts from")}</span>
      <div class="moves-source"><Thumb src={source.thumb} alt={t("the picture every move starts from")} lazy={false} /></div>
      <div class="rot-field"><span class="rot-cap">{t("this picture faces")}</span>
        <SelectBox label={t("this picture faces")} value={session.faces}
          options={FACES.map((face) => ({ value: face.value, label: tw(face.label) }))}
          onChange={(e) => ask.faceTo(e.currentTarget.value)} /></div>
      <span class="hint">{t("the other way is a mirrored copy, made on the sheet step")}</span>
      <div class="moves-keeps" role="group" aria-label={t("for sprites, added to every move")}>
        <span class="fedit-cap">{t("for sprites, added to every move")}</span>
        {KEEPS.map((keep) => <Check key={keep.id} label={tw(keep.label)} checked={session.keeps[keep.id] !== false}
          // Check's change comes from its checkbox
          onChange={(e) => { const isOn = (e.currentTarget as HTMLInputElement).checked; update((now) => ({ keeps: { ...now.keeps, [keep.id]: isOn } })); }} />)}
      </div>
    </div>
  );
}

// The clip pipeline (or where to import one) and the seeds each move gets.
function AskKnobs({ moves, ask }: StepProps): JSX.Element {
  const { knobs } = moves;
  return (
    <div class="moves-knobs">
      {knobs.workflows && !ask.clips.length
        ? <EmptyState inline needs title={t("needs a video pipeline that starts from a picture")}
            action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an image-to-video workflow, like MiniMax H3.")}</EmptyState>
        : <div class="rot-field grow"><span class="rot-cap">{t("clip pipeline")}</span>
            <SelectBox label={t("clip pipeline")} value={knobs.workflow}
              options={ask.clips.map((wf) => ({ value: wf.ref, label: pipelineLabel(wf) }))}
              onChange={(e) => knobs.setWorkflow(e.currentTarget.value)} /></div>}
      <div class="rot-knob"><span class="rot-cap">{t("seeds each")}</span>
        <Segmented label={t("seeds each")} value={knobs.seeds} onChange={knobs.setSeeds}
          options={SEEDS.map((count) => [count, String(count)])} /></div>
    </div>
  );
}

// A move's row: chosen, its name, its length, its words.
function MoveRowLine({ type, ask }: { type: AnimType; ask: Ask }): JSX.Element {
  const row = ask.row(type.id);
  return (
    <div role="listitem" class={"move-row" + (row.on ? "" : " off")}>
      <Check ariaLabel={type.name} checked={row.on}
        // Check's change comes from its checkbox
        onChange={(e) => ask.setRow(type.id, { on: (e.currentTarget as HTMLInputElement).checked })} />
      <span class="move-name"><b>{type.name}</b><span>{type.loops ? t("loops") : t("once")}</span></span>
      {ask.isLengthy
        ? <Segmented className="move-length" label={t("{move} length", { move: type.name })} value={row.length}
            onChange={(length: number) => ask.setRow(type.id, { length })} options={LENGTHS.map((count) => [count, `${count} s`])} />
        : <span class="hint">{t("the pipeline's length")}</span>}
      <TextArea bare rows={1} label={t("how {move} moves", { move: type.name })} value={row.text}
        onInput={(e) => ask.setRow(type.id, { text: e.currentTarget.value })} />
    </div>
  );
}

export function AskFoot({ moves, ask }: StepProps): JSX.Element {
  const { source, knobs, action, onClose } = moves;
  const { chosen } = ask;
  return (
    <>
      <span class="hint grow">{chosen.length
        ? `${tn(chosen.length, "{n} move", "{n} moves")} × ${tn(knobs.seeds, "{n} seed", "{n} seeds")} = ${tn(chosen.length * knobs.seeds, "{n} clip", "{n} clips")} · ${t("kept in assets as {label}", { label: `${source.name} · ${chosen[0].name} · clip` })}`
        : t("no move chosen")}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={action.busy || !ask.isReady} onClick={() => begin(moves, ask)}>{action.busy ? t("starting…")
        : tn(chosen.length, "render {n} move", "render {n} moves")}</button>
    </>
  );
}

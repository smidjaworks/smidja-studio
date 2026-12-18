// Make moves' asking (moves.tsx), in two steps (TODO canvas 2026-11-16, P2 + W1): the picture
// (moves_picture.tsx: the clip's canvas and what every move shares), then the moves, here: the
// first step summed up in one line, the clip pipeline and its seeds, and a row per anim type with
// its length and words (moves_row.tsx), which unfolds to the whole text its clip is asked with:
// the plain words, or what the writer wrote for MiniMax H3 (moves_h3.ts).

import type { JSX } from "preact";
import { EmptyState } from "../../ui/empty.js";
import { GoToPipelines } from "../../shared/pipeline_needs.js";
import { SelectBox } from "../../ui/select.js";
import { Captioned } from "../../ui/fields.js";
import { SEED_LIMIT, pipelineLabel, startEdit } from "../../shared/edit_render.js";
import * as api from "../../lib/api.js";
import { RenderOptions } from "../../shared/render_options.js";
import { ModelNotice } from "../../shared/model_status.js";
import { sizeText } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { useComfyDown } from "../../state/comfy.js";
import {
  MAX_SENT, canClip, facedRows, isLengthy, isWritten, lengthOverride, mergedOverrides, negativeOverride, sentOf, unwantedOf,
} from "./moves_model.js";
import type { AskedMove, MoveRow } from "./moves_model.js";
import { MoveRowLine } from "./moves_row.js";
import { UnwantedField, useSaid } from "./moves_shared.js";
import { useH3Writer } from "./moves_h3.js";
import { canvasBody, canvasSize } from "./moves_canvas.js";
import { useClipPicture } from "./moves_canvas_view.js";
import { PictureSummary } from "./moves_picture.js";
import type { Moves } from "./use_moves.js";

const NO_ROW: MoveRow = { on: false, length: 2, text: "" };

// What the ask works out from the session and the knobs, and what it does.
export function useAsk(moves: Moves) {
  const { source, session, update, types, knobs } = moves;
  const clips = (knobs.workflows || []).filter(canClip);
  const row = (id: string): MoveRow => (session.rows || {})[id] || NO_ROW;
  const setRow = (id: string, change: Partial<MoveRow>) =>
    update((now) => ({ rows: { ...now.rows, [id]: { ...(now.rows || {})[id], ...change } } }));
  const chosen = types.filter((type) => row(type.id).on);
  const hasSeed = source.seed != null;
  const canSeed = hasSeed && source.seed! + knobs.seeds <= SEED_LIMIT; // hasSeed: the seed is a number
  const sent = (id: string): string => sentOf(row(id), session);
  const tooLong = chosen.find((type) => sent(type.id).trim().length > MAX_SENT) || null;
  const picture = useClipPicture(source);
  // A canvas round the picture is sent once the picture's size is read.
  const isSet = (session.canvas.preset === "picture" || !!picture.size) && !!knobs.workflow && clips.some((wf) => wf.ref === knobs.workflow);
  // Whether a move can be asked for: the pipeline and the canvas are known, and it has words that fit.
  const canAsk = (id: string): boolean => isSet && isWorded(row(id)) && sent(id).trim().length <= MAX_SENT;
  const isReady = chosen.length > 0 && chosen.every((type) => canAsk(type.id));
  const isAllOpen = chosen.length > 0 && chosen.every((type) => row(type.id).open);
  return {
    picture, canvas: canvasBody(session.canvas, picture.size),
    clipSize: picture.size ? canvasSize(session.canvas, picture.size) : null,
    clips, row, setRow, chosen, hasSeed, canSeed, canAsk, isReady, sent, tooLong, isAllOpen, h3: useH3Writer(moves, row, setRow),
    isLengthy: isLengthy(knobs.lengthKnobs), fromSeed: knobs.sameSeed && canSeed, negative: knobs.negative,
    said: useSaid(moves),
    faceTo: (faces: string) => update((now) => facedRows(now, types, faces)),
    // Every chosen move unfolded to what is sent for it, or folded again.
    openAll: (isOpen: boolean) => update((now) => ({ rows: openedRows(now.rows || {}, isOpen) })),
  };
}

// A move has words to send: what was written for H3, its own text when it was changed by hand,
// else how it moves.
const isWorded = (row: MoveRow): boolean => !!(row.h3 ?? row.sent ?? row.text).trim();

// The chosen rows unfolded (or folded); the others are left as they are.
const openedRows = (rows: Record<string, MoveRow>, isOpen: boolean): Record<string, MoveRow> =>
  Object.fromEntries(Object.entries(rows).map(([id, row]) => [id, row.on ? { ...row, open: isOpen } : row]));

export type Ask = ReturnType<typeof useAsk>;

/** The picture as the render line loads it: a library picture is copied into the project first. */
export const heldPicture = async ({ render, library }: Moves["source"]): Promise<string> =>
  render || (await api.generate.keepSource({ library_id: library })).id;

/** The edit that renders a move's clips from `image`: its words, its length, the canvas, and what
 * is not wanted as the pipeline's negative prompt. */
export function clipBody(moves: Moves, ask: Ask, move: { id: string; name: string }, image: string) {
  const { source, character, session, knobs } = moves;
  const row = ask.row(move.id);
  const overrides = mergedOverrides(ask.isLengthy ? lengthOverride(knobs.lengthKnobs, row.length) : null,
    negativeOverride(knobs.negative, unwantedOf(row, session)));
  return {
    maker: "moves", workflow: knobs.workflow, images: [image], instruction: ask.sent(move.id).trim(), seeds: knobs.seeds,
    ...(ask.fromSeed ? { seed: source.seed } : {}),
    ...(overrides ? { overrides } : {}),
    ...(ask.canvas ? { canvas: ask.canvas } : {}),
    label: `${source.name} · ${move.name} · clip`,
    tags: ["moves", move.name, ...(character ? [character.name] : [])],
  };
}

// Every chosen move asked onto the render line; a library picture is copied into the project
// first, so the render line can load it. The dialog then closes: the jobs pill follows the clips.
function begin(moves: Moves, ask: Ask) {
  const { source, update, knobs, track, runKey, action, launch } = moves;
  return action.run(async () => {
    const image = await heldPicture(source);
    const asked: AskedMove[] = ask.chosen.map((type) => ({
      id: type.id, name: type.name, loops: !!type.loops, instruction: ask.sent(type.id).trim(),
    }));
    for (const move of asked) {
      startEdit(track, runKey(move.id), clipBody(moves, ask, move, image), t("{name} · {move} clip", { name: source.name, move: move.name }), knobs.seeds);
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
      <PictureSummary moves={moves} ask={ask} />
      <div class="moves-form">
        <AskKnobs moves={moves} ask={ask} />
        <div class="moves-head">
          <span class="field-cap">{t("moves · the game's animation types")}</span>
          <span class="grow"></span>
          <button type="button" class="btn text small" disabled={!ask.chosen.length} aria-pressed={ask.isAllOpen}
            title={t("the whole text each chosen move's clip is asked with")} onClick={() => ask.openAll(!ask.isAllOpen)}>
            {ask.isAllOpen ? t("fold what is sent") : t("show what is sent for each")}</button>
          {ask.h3.writesH3 && <button type="button" class="btn text small" disabled={ask.h3.isAnyWriting || !ask.chosen.length}
            title={t("the writer turns each chosen move, the character and the ticks into MiniMax H3's three parts")}
            onClick={() => ask.h3.write(ask.chosen)}>
            {ask.h3.isAnyWriting ? t("writing…") : t("write all for H3")}</button>}
        </div>
        {ask.h3.writesH3 && (ask.h3.isAnyWriting || ask.chosen.some((type) => isWritten(ask.row(type.id))))
          && <ModelNotice what={t("writing for H3")} />}
        <div class="move-rows" role="list" aria-label={t("moves")}>
          {moves.types.map((type) => <MoveRowLine key={type.id} type={type} ask={ask} />)}
        </div>
        <RenderOptions seeds={moves.knobs.seeds} onSeeds={moves.knobs.setSeeds} each
          fromSeed={ask.hasSeed ? { seed: moves.source.seed, checked: ask.fromSeed, fits: ask.canSeed, onChange: moves.knobs.setSameSeed } : null}>
          <UnwantedField moves={moves} ask={ask} />
        </RenderOptions>
      </div>
    </div>
  );
}

// The clip pipeline (or where to import one) and the seeds each move gets.
export function AskKnobs({ moves, ask }: StepProps): JSX.Element {
  const { knobs } = moves;
  return (
    <div class="moves-knobs">
      {knobs.workflows && !ask.clips.length
        ? <EmptyState inline needs title={t("needs a video pipeline that starts from a picture")}
            action={<GoToPipelines />}>{t("Import an image-to-video workflow, like MiniMax H3.")}</EmptyState>
        : <Captioned label={t("clip pipeline")} className="grow">
            <SelectBox label={t("clip pipeline")} value={knobs.workflow}
              options={ask.clips.map((wf) => ({ value: wf.ref, label: pipelineLabel(wf) }))}
              onChange={(e) => knobs.setWorkflow(e.currentTarget.value)} /></Captioned>}
    </div>
  );
}

export function AskFoot({ moves, ask }: StepProps): JSX.Element {
  const { source, knobs, action, onClose } = moves;
  const { chosen, clipSize } = ask;
  const isComfyDown = useComfyDown(); // the clips render: off while ComfyUI is down, the notice says why
  return (
    <>
      <span class={"hint grow" + (ask.tooLong ? " warn" : "")}>{ask.tooLong
        ? t("what is sent for {move} is over {max} characters; shorten it", { move: ask.tooLong.name, max: MAX_SENT })
        : chosen.length ? `${tn(chosen.length, "{n} move", "{n} moves")} × ${tn(knobs.seeds, "{n} seed", "{n} seeds")} = ${tn(chosen.length * knobs.seeds, "{n} clip", "{n} clips")}${clipSize ? ` ${t("at {size}", { size: sizeText(clipSize.w, clipSize.h) })}` : ""} · ${t("kept in assets as {label}", { label: `${source.name} · ${chosen[0].name} · clip` })}`
        : t("no move chosen")}</span>
      <button type="button" class="btn text" onClick={() => moves.setAskStep(1)}>{t("← the picture")}</button>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={action.busy || !ask.isReady || isComfyDown} onClick={() => begin(moves, ask)}>{action.busy ? t("starting…")
        : tn(chosen.length, "render {n} move", "render {n} moves")}</button>
    </>
  );
}

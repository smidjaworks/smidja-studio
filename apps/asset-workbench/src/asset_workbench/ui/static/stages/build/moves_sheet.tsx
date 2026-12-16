// Make moves' sheet (M4, moves.tsx): each picked clip runs extract, pick and remove background (the
// clip lane's steps, with the knobs each build page last remembered) as a frame set of its own;
// the moves that went through are packed onto one sheet, the first move's set holding it and the
// others joining it as sets. A move that needs a person stops there; the others go on.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Captioned, TextField } from "../../ui/fields.js";
import { DialogError } from "../../ui/dialog_error.js";
import * as api from "../../lib/api.js";
import * as buildApi from "./api.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import { laneKnobs } from "./lane.js";
import { heightSpread } from "./clip_lane.js";
import { MAX_FRAMES, slug } from "./moves_model.js";
import { freeName, takenNames } from "../../shared/replace_set.js";
import type { FrameSet, LineStatus, SheetLine, SheetMove, SheetState } from "./moves_model.js";
import { AssignMoves } from "./moves_assign.js";
import type { Moves } from "./use_moves.js";
import { beginWork } from "../../state/page_work.js";
import type { WorkReport } from "../../state/page_work.js";

// What each move's line says of its status.
const STATUS: Record<LineStatus, () => string> = {
  waiting: () => t("waiting"),
  running: () => t("running"),
  done: () => t("on the sheet"),
  ready: () => t("ready"),
  stopped: () => t("needs you"),
};

type Knobs = ReturnType<typeof laneKnobs>;
// A move that went through, and the frame set it reached.
type ReadyMove = { move: SheetMove; set: string; result: FrameSet };

// The sheet's state as a run changes it: each change handed to the dialog's session at once.
function sheetRun(name: string, moves: SheetMove[], onState: (state: SheetState) => void) {
  const lines = Object.fromEntries(moves.map((move): [string, SheetLine] => [move.id, { status: "waiting", text: "" }]));
  let now: SheetState = { name, lines, result: null, sheet: null, failed: null };
  const set = (change: Partial<SheetState>) => { now = { ...now, ...change }; onState(now); };
  return {
    set, now: () => now,
    line: (id: string, status: LineStatus, text = "") => set({ lines: { ...now.lines, [id]: { ...now.lines[id], status, text } } }),
    // A line that keeps the frame set it reached, so a stopped move's button can open it.
    lineWith: (id: string, status: LineStatus, text: string, result: FrameSet) => set({ lines: { ...now.lines, [id]: { status, text, result } } }),
  };
}

type SheetRun = ReturnType<typeof sheetRun>;

// One move through the lane's steps: extracted, picked, cut out; null where it stopped.
async function throughLane(run: SheetRun, move: SheetMove, knobs: Knobs, taken: Set<string>): Promise<ReadyMove | null> {
  // The first name free, counting on from the wanted one; it is then taken for the next move.
  const name = freeName(`${run.now().name}-${move.name}`, taken);
  taken.add(name);
  // Imported without a progress id, nothing can cancel it: the answer is the frame set.
  const made = await api.build.importFrames({
    source: "video", render_id: move.clip, name, mode: "new", max_frames: MAX_FRAMES,
    ...(move.range ? { start: move.range.start, end: move.range.end } : {}),
  }) as FrameSet;
  run.line(move.id, "running", t("{n} frames · picking", { n: made.frames.length }));
  const grouped = await buildApi.pick.group(knobs.pick);
  const picks = grouped.frames.filter((frame) => frame.suggested).map((frame) => frame.index);
  if (picks.length < 2) {
    run.lineWith(move.id, "stopped", tn(picks.length, "only {n} frame stands out: pick them by hand", "only {n} frames stand out: pick them by hand"), made);
    return null;
  }
  await buildApi.pick.save(picks);
  run.line(move.id, "running", t("picked {n} · removing the background", { n: picks.length }));
  // The remembered key knobs, as the derive route takes them.
  const cut = await api.build.derive({ op: "remove-background", knobs: knobs.background as BodyOf<"deriveFrameSet">["knobs"] });
  const sizes = await api.getJson<Answer<"getPickSizes">>("/build/pick/sizes.json");
  const spread = heightSpread(sizes.frames);
  if (spread > sizes.flag) {
    run.lineWith(move.id, "stopped", t("heights differ by {spread}%: look before packing", { spread }), cut);
    return null;
  }
  run.lineWith(move.id, "ready", t("picked {n} · cut out", { n: picks.length }), cut);
  return { move, set: cut.name, result: cut };
}

// The moves that went through, packed onto one sheet: the first move's set holds it.
async function packMoves(run: SheetRun, ready: ReadyMove[], knobs: Knobs): Promise<void> {
  const [first, ...rest] = ready;
  await api.build.open(first.set);
  const saved = await api.postJson<Answer<"saveSheet">>("/build/pack/save", {
    ...knobs.pack,
    own_animation: first.move.name,
    sets: rest.map((other) => ({ set: other.set, animation: other.move.name })),
  });
  for (const one of ready) run.line(one.move.id, "done", (run.now().lines[one.move.id] || {}).text);
  run.set({ result: first.result, sheet: { set: first.set, file: saved.output, moves: ready.map((one) => one.move.name) } });
}

// Every move in turn, then the sheet of those that went through. The build runs in this page: it
// says how far it is to the jobs bar (state/page_work.ts), and a stop asked there is heard
// between two moves (the move it is on finishes; the frame sets made so far stay).
async function buildSheet(run: SheetRun, moves: SheetMove[], work: WorkReport): Promise<void> {
  const knobs = laneKnobs();
  const taken = await takenNames();
  const ready: ReadyMove[] = [];
  for (const [at, move] of moves.entries()) {
    if (work.isStopped()) { run.set({ failed: t("stopped before {move}", { move: move.name }) }); return; }
    work.step(at, moves.length, move.name);
    run.line(move.id, "running", t("extracting the frames"));
    try {
      const reached = await throughLane(run, move, knobs, taken);
      if (reached) ready.push(reached);
    } catch (error) {
      run.line(move.id, "stopped", errorText(error));
    }
  }
  work.step(moves.length, moves.length, t("packing the sheet"));
  if (!ready.length) { run.set({ failed: t("no move reached the sheet") }); return; }
  try {
    await packMoves(run, ready, knobs);
  } catch (error) {
    run.set({ failed: errorText(error) });
  }
}

// The picked moves, with their clips and loops.
const sheetMovesOf = (moves: Moves): SheetMove[] => moves.session.asked
  .filter((move) => moves.session.picks[move.id])
  .map((move) => ({ ...move, clip: moves.session.picks[move.id], range: moves.session.ranges[move.id] || null }));

export function MovesSheet({ moves }: { moves: Moves }): JSX.Element {
  const { source, character, catalog, session, update } = moves;
  const state = session.sheet;
  const picked = sheetMovesOf(moves);
  const [name, setName] = useState(() => state?.name || slug(source.name) + "-moves");
  const [owner, setOwner] = useState(character ? character.id : "");
  const started = state && state.lines ? state : null;
  const isStarted = !!started;
  const start = () => {
    const run = sheetRun(name.trim(), picked, (sheet) => update({ sheet }));
    run.set({});
    const work = beginWork("sheet:" + moves.id, t("build the sheet · {name}", { name: source.name }),
      { total: picked.length, canStop: true, open: { label: t("open"), onClick: moves.onReopen } });
    void buildSheet(run, picked, work).finally(work.end);
  };
  return (
    <div class="moves-build">
      <div class="moves-build-main">
        <div class="moves-knobs">
          <Captioned label={t("frame sets and sheet")} className="grow">
            <TextField bare label={t("frame sets and sheet")} value={name} disabled={isStarted} maxLength={80}
              onInput={(e) => setName(e.currentTarget.value)} /></Captioned>
          {!isStarted && <button type="button" class="btn filled" disabled={!name.trim()} onClick={start}>
            {tn(picked.length, "build {n} move", "build {n} moves")}</button>}
        </div>
        <span class="hint">{t("Each clip is extracted, thinned to the frames that stand out and cut out, as a frame set of its own, with the knobs each build page last remembered; the moves that went through share one sheet, an animation each.")}</span>
        <SheetLines moves={picked} state={started} />
        <DialogError error={started && started.failed} />
        {started && started.sheet && <AssignMoves sheet={started.sheet} types={catalog ? catalog.anim_types : []}
          characters={catalog ? catalog.characters : []} character={character} owner={owner} onOwner={setOwner} faces={session.faces} />}
      </div>
    </div>
  );
}

// Each move's line on the way to the sheet; all waiting until the build starts.
function SheetLines({ moves, state }: { moves: SheetMove[]; state: SheetState | null }): JSX.Element {
  return (
    <ol class="lane-steps" aria-label={t("moves to the sheet")}>
      {moves.map((move, i) => {
        const now: SheetLine = state ? state.lines[move.id] : { status: "waiting", text: "" };
        return <li key={move.id} class={"lane-step " + (now.status === "ready" ? "running" : now.status)}>
          <span class="lane-num" aria-hidden="true">{i + 1}</span>
          <span class="lane-text"><b>{move.name}</b>{now.text && <span class="hint">{now.text}</span>}</span>
          <span class="lane-status">{STATUS[now.status]()}</span>
        </li>;
      })}
    </ol>
  );
}

export const isBuilding = (state: SheetState | null): boolean => !!(state && state.lines && !state.sheet && !state.failed);

// How far the sheet is, and the ways on to the build half: the set of a move that stopped, and the
// sheet once it is packed. `children` stand between what it says and the ways on.
export function SheetStatus({ moves, onOpen: open, children }: { moves: Moves; onOpen: Moves["onOpen"]; children?: ComponentChildren }): JSX.Element {
  const state = moves.session.sheet;
  const isRunning = isBuilding(state);
  const stopped = state && state.lines ? Object.values(state.lines).find((line) => line.status === "stopped" && line.result) : null;
  // A stopped line kept its set (found by it), and a built sheet its first move's set.
  const stoppedSet = stopped ? stopped.result! : null;
  return (
    <>
      <span class="hint grow">{!state || !state.lines ? t("it stops at a move that needs you and goes on with the others")
        : isRunning ? t("building…") : state.sheet ? t("the sheet holds {moves}", { moves: state.sheet.moves.join(", ") }) : ""}</span>
      {children}
      {open && stoppedSet && !isRunning && <button type="button" class="btn text"
        onClick={() => open(stoppedSet, "pick")}>{t("open {set} →", { set: stoppedSet.name })}</button>}
      {open && state?.sheet && <button type="button" class="btn text" onClick={() => open(state.result!, "pack")}>{t("open the sheet →")}</button>}
    </>
  );
}

export function SheetFoot({ moves }: { moves: Moves }): JSX.Element {
  const { session, update, finish, onOpen } = moves;
  const state = session.sheet;
  // The build half opened on a set, the dialog done with.
  const open = onOpen && ((result: FrameSet, stage: string) => { finish(); onOpen(result, stage); });
  return (
    <>
      <SheetStatus moves={moves} onOpen={open}>
        {!state?.lines && <button type="button" class="btn text" onClick={() => update({ phase: "pick" })}>{t("← pick")}</button>}
      </SheetStatus>
      <button type="button" class="btn text" disabled={isBuilding(state)} onClick={finish}>{t("close")}</button>
    </>
  );
}

// Make moves' picking (M3, moves.tsx): a column per move, its clips under it, two to a row and as
// wide as the column; a clip plays while pointed at, its tick picks it, a click enlarges it, and
// the move's head compares them (shared/edit_tiles.tsx). A looping move shows its seam, and a big
// one offers to end the move where its first pose comes back.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useEditRun } from "../../shared/edit_render.js";
import { EditTiles, RunCompare } from "../../shared/edit_tiles.js";
import { Thumb } from "../../shared/thumb.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { SEAM_FLAG, findLoop, seamOf } from "./moves_seam.js";
import type { ClipSeam } from "./moves_seam.js";
import type { AskedMove, LoopRange } from "./moves_model.js";
import type { Moves } from "./use_moves.js";

// The moves a clip has been picked for.
const pickedOf = (moves: Moves): AskedMove[] => moves.session.asked.filter((move) => moves.session.picks[move.id]);

export function PickBody({ moves }: { moves: Moves }): JSX.Element {
  const { source, session, update, runKey } = moves;
  const pick = (id: string, image: string) => update((now) => ({ picks: { ...now.picks, [id]: image }, ranges: { ...now.ranges, [id]: null } }));
  const setRange = (id: string, range: LoopRange | null) => update((now) => ({ ranges: { ...now.ranges, [id]: range } }));
  return (
    <>
      <div class="rot-cols">
        <section class="rot-col here" aria-label={t("the picture")}>
          <div class="rot-col-head"><h4>{t("start")}</h4><span class="rot-head">{t("this picture")}</span></div>
          <div class="rot-big"><Thumb src={source.thumb} lazy={false} /></div>
          <span class="hint">{t("every clip starts from it")}</span>
        </section>
        {session.asked.map((move) => <MovePick key={move.id} move={move} runKey={runKey(move.id)}
          chosen={session.picks[move.id] || null} range={session.ranges[move.id] || null}
          onPick={(image) => pick(move.id, image)} onRange={(range) => setRange(move.id, range)} />)}
      </div>
      <p class="hint">{t("Point at a clip to play it; its tick picks it, a click enlarges it. The clips not picked stay in assets. The renders go on if you close this.")}</p>
    </>
  );
}

export function PickFoot({ moves }: { moves: Moves }): JSX.Element {
  const { session, update, action, finish, showBanner } = moves;
  const picked = pickedOf(moves);
  const keep = () => action.run(() => api.library.keep(picked.map((move) => session.picks[move.id])), {
    onDone: () => { finish(); showBanner.done(tn(picked.length, "kept {n} clip in assets", "kept {n} clips in assets")); },
  });
  return (
    <>
      <span class="hint grow">{t("{picked} / {asked} picked", { picked: picked.length, asked: session.asked.length })}</span>
      <button type="button" class="btn text" onClick={() => { moves.setAskStep(2); update({ phase: "ask" }); }}>{t("← moves")}</button>
      <button type="button" class="btn tonal" disabled={action.busy || !picked.length} onClick={keep}>{t("keep {n} in assets", { n: picked.length })}</button>
      <button type="button" class="btn filled" disabled={action.busy || !picked.length} aria-busy={action.busy} title={picked.length ? "" : t("pick a clip first")}
        onClick={() => update({ phase: "sheet", sheet: null })}>{t("keep and build the sheet…")}</button>
    </>
  );
}

type SeamProps = { move: { loops: boolean }; chosen: string | null; range: LoopRange | null; onRange: (range: LoopRange | null) => void };
type MovePickProps = SeamProps & { move: AskedMove; runKey: string; onPick: (image: string) => void };

// The seam of a looping move's picked clip, and the loop found in it on asking.
function useSeam({ move, chosen, onRange }: SeamProps) {
  const [seam, setSeam] = useState<ClipSeam | null>(null);
  const [isLooking, setLooking] = useState(false);
  // An answer for a clip picked before is dropped, so the seam is always the picked clip's.
  useEffect(() => {
    setSeam(null);
    if (!chosen || !move.loops) return undefined;
    let isCurrent = true;
    seamOf(chosen).then((found) => { if (isCurrent) setSeam(found); }).catch(() => { if (isCurrent) setSeam(null); });
    return () => { isCurrent = false; };
  }, [chosen]);
  const find = () => {
    setLooking(true);
    findLoop(chosen!, seam!) // offered only with a clip picked and its seam measured
      .then((found) => onRange({ start: 0, end: found.end, seam: found.seam }))
      .catch(() => onRange(null)).finally(() => setLooking(false));
  };
  return { seam, isLooking, find };
}

function MovePick(props: MovePickProps): JSX.Element {
  const { move, runKey, chosen, onPick } = props;
  const run = useEditRun(runKey);
  // A move with one clip has nothing to choose between: it is picked as it lands.
  const only = run && run.done && run.ids.length === 1 ? run.ids[0] : null;
  useEffect(() => { if (only && !chosen) onPick(only); }, [only]);
  return (
    <section class="rot-col" aria-label={t("{move} clips", { move: move.name })}>
      <div class="rot-col-head"><h4>{move.name}</h4><span class="mono hint">{move.loops ? t("loops") : t("once")}</span><span class="grow"></span>
        {run && <span class={"hint" + (chosen ? " rot-ok" : "")}>{run.failed ? t("failed: {why}", { why: run.failed })
          : chosen ? t("picked") : run.done ? t("pick one") : t("{done} of {total}", { done: run.ids.length, total: run.total })}</span>}
        {run && <RunCompare run={run} />}</div>
      {run ? <EditTiles run={run} chosen={chosen} onChoose={onPick} />
        : <p class="hint">{t("no longer on the render line; what it made is in assets")}</p>}
      {chosen && move.loops && <MoveSeam {...props} />}
      <span class="hint rot-ask-line one-line" title={move.instruction}>{move.instruction}</span>
    </section>
  );
}

// A looping move's seam, the loop found in it, and the buttons to find it or use the whole clip.
export function MoveSeam(props: SeamProps): JSX.Element {
  const { range, onRange } = props;
  const { seam, isLooking, find } = useSeam(props);
  const shown = range ? range.seam : seam ? seam.seam : null;
  return (
    <div class="moves-seam row gap-8">
      {shown !== null
        ? <span class={"seam " + (shown > SEAM_FLAG ? "warn" : "ok")} title={t("how far the last frame is from the first")}>{t("seam {n} %", { n: shown })}</span>
        : <span class="hint">{t("measuring the seam…")}</span>}
      {range && <span class="mono hint">{t("loop 0 – {end} s", { end: range.end.toFixed(2) })}</span>}
      {seam && seam.seam > SEAM_FLAG && !range && <button type="button" class="btn text small" disabled={isLooking}
        onClick={find}>{isLooking ? t("looking…") : t("find the loop in it")}</button>}
      {range && <button type="button" class="btn text small" onClick={() => onRange(null)}>{t("use the whole clip")}</button>}
    </div>
  );
}

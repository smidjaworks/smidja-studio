// One direction's run in the missing-directions dialog (directions_dialog.tsx): the seeds of its
// view, one to pick, and where its clip lands.

import type { JSX } from "preact";
import { useEditRun } from "../../shared/edit_render.js";
import { EditTiles, RunCompare } from "../../shared/edit_tiles.js";
import { directionText } from "../../shared/catalog_status.js";
import type { DirectionRow } from "./directions.js";
import { t } from "../../lib/i18n.js";

type ViewPickProps = { direction: string; runKey: string; row: DirectionRow; onPick: (pick: string) => void };

export function ViewPick({ direction: d, runKey, row, onPick }: ViewPickProps): JSX.Element {
  const run = useEditRun(runKey);
  return (
    <section class="dirs-pick" aria-label={t("{side} view", { side: directionText(d) })}>
      <h4>{directionText(d)} · <span class="hint">{row.instruction}</span></h4>
      {run ? (
        <>
          <EditTiles run={run} chosen={row.pick} onChoose={onPick} />
          <span class="hint">{run.failed ? t("did not run: {why}", { why: run.failed }) : run.done ? (row.pick ? t("picked") : t("tick the view to use")) : t("{n} of {count}", { n: run.ids.length, count: run.total })}</span>
          <RunCompare run={run} />
        </>
      ) : <p class="hint">{t("no longer on the render line; what it made is in assets")}</p>}
    </section>
  );
}

type ClipLandingProps = { direction: string; runKey: string };

export function ClipLanding({ direction: d, runKey }: ClipLandingProps): JSX.Element {
  const run = useEditRun(runKey);
  return (
    <section class="dirs-pick" aria-label={t("{side} clip", { side: directionText(d) })}>
      <h4>{directionText(d)} · <span class="hint">{t("clip")}</span></h4>
      {run && (
        <>
          <EditTiles run={run} />
          <span class="hint">{run.failed ? t("did not run: {why}", { why: run.failed }) : run.done ? t("in assets") : t("rendering…")}</span>
        </>
      )}
    </section>
  );
}

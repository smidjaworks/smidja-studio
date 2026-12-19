// A line's heading row in the jobs page's table (TODO canvas 2026-12-19, JG): its name and count,
// the work left on it as the server reckons it (`left`, GET /renders and GET /recipe-runs), or
// that it waits for you, and the line's own pause (resume while it is held). The render line's
// pause is the provider's (state/progress.tsx); the recipes line's is asked here.

import type { JSX } from "preact";
import { useContext } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { durationText } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { JobContext } from "../../state/progress_context.js";
import { useBanner } from "../../ui/banner.js";
import { LINE_WORDS } from "./facts.js";
import type { LineId } from "./facts.js";
import { useRecipeLine } from "./recipe_line.js";

type LineLeft = Schema<"LineLeft">;
type Hold = { paused: boolean; left: LineLeft | null; pause: () => Promise<unknown>; resume: () => Promise<unknown> };

// The line's hold and controls: the render line's and the recipes line's; other work has none.
function useHold(line: LineId): Hold | null {
  const { line: renders, renders: controls } = useContext(JobContext);
  const recipes = useRecipeLine();
  if (line === "render") return renders && { paused: renders.paused, left: renders.left ?? null, pause: controls.pause, resume: controls.resume };
  if (line !== "recipe") return null;
  const asked = (what: () => Promise<unknown>) => () => what().finally(recipes.reload);
  return { paused: recipes.hold.paused, left: recipes.hold.left ?? null, pause: asked(api.recipes.pause), resume: asked(api.recipes.resume) };
}

// "about 13 min of work", while the line has done a job to reckon by.
const leftText = (left: LineLeft | null): string =>
  (left && left.jobs && left.seconds ? t("about {time} of work", { time: durationText(left.seconds) }) : "");

type LineHeadProps = { line: LineId; count: number; isWaitingForYou: boolean };

export function LineHead({ line, count, isWaitingForYou }: LineHeadProps): JSX.Element {
  const hold = useHold(line);
  const showBanner = useBanner();
  const ask = (what: () => Promise<unknown>) => { what().catch((error) => showBanner.error(error)); };
  return (
    <span class="jobs-line-head">
      <span class="field-cap">{LINE_WORDS[line]()} · <span class="mono">{count}</span></span>
      <span class="hint">{isWaitingForYou ? t("waits for you") : leftText(hold?.left ?? null)}</span>
      <span class="grow"></span>
      {hold && (hold.paused
        ? <button type="button" class="btn text small" onClick={() => ask(hold.resume)}>{t("resume")}</button>
        : <button type="button" class="btn text small" title={t("nothing new starts on this line")} onClick={() => ask(hold.pause)}>{t("pause")}</button>)}
    </span>
  );
}

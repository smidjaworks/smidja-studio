// A recipe run waiting for the person: the one band (recipes canvas, C2; the `.replace-ask`
// look) drawn under the recipes place's steps and at the head of assets. `WaitBand` is the
// band itself: what waits, what to do, its buttons. `RunAskBand` is the assets place's: it
// reads the recipes line (recipe_runs.ts, as the recipes place does; nothing while that place is
// off or the tab hidden) and shows the newest parked run, with go on.

import type { ComponentChildren, JSX } from "preact";
import * as api from "../lib/api.js";
import { useAction } from "../ui/action.js";
import { IconAlert } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { useRecipeRuns } from "./recipe_runs.js";

type Run = Schema<"RecipeRun">;

// Assets only needs to see a run park; it reads the line less often than the recipes place.
const LIVE_MS = 2500;

type WaitBandProps = { title: ComponentChildren; detail: ComponentChildren; className?: string; children?: ComponentChildren };

// The band: a warning glyph, what waits (bold) and what to do, then the buttons (children).
export function WaitBand({ title, detail, className = "", children }: WaitBandProps): JSX.Element {
  return (
    <div class={"replace-ask wait-band" + (className ? " " + className : "")} role="status">
      <IconAlert size="lg" />
      <div class="replace-ask-text"><b>{title}</b><span>{detail}</span></div>
      {children}
    </div>
  );
}

// What a parked run says of itself: why it waits, in the person's words. The server says why in
// English with no code (recipes/steps.py's Wait.why); the one it says today is matched by its words.
export function parkedDetail(run: Run): string {
  const parked = (run.parked || {}) as { at?: string; why?: string };
  if ((parked.at || "").endsWith(":after")) return t("look at what it made, then go on");
  if (parked.why === "keep what fits") return t("keep what fits in assets, then go on");
  return parked.why || "";
}

// `onRecipes` opens the recipes place; null while that place is off, and then the band reads nothing.
type RunAskBandProps = { onRecipes: (() => void) | null };

export function RunAskBand({ onRecipes }: RunAskBandProps): JSX.Element | null {
  const { runs, reload } = useRecipeRuns({ isOn: !!onRecipes, liveMs: LIVE_MS });
  const { busy, run } = useAction();
  const parked = runs.filter((entry) => entry.state === "parked").reverse();
  const first = parked[0];
  if (!onRecipes || !first) return null;
  const goOn = () => run(() => api.recipes.goOn(first.id), { onDone: reload });
  const title = parked.length > 1 ? t("{n} recipe runs wait for you", { n: parked.length }) : t("the run {name} waits for you", { name: first.label });
  return (
    <WaitBand className="run-ask" title={title} detail={parkedDetail(first)}>
      <button type="button" class="btn text small" onClick={onRecipes}>{t("open recipes →")}</button>
      <button type="button" class="btn filled small" disabled={busy} onClick={goOn}>{t("go on")}</button>
    </WaitBand>
  );
}

// A recipe run waiting for the person: the one band (recipes canvas, C2; the `.replace-ask`
// look) drawn under the recipes place's steps and at the head of assets. `WaitBand` is the
// band itself: what waits, what to do, its buttons. `RunAskBand` is the assets place's: it
// reads the recipes line (recipe_runs.ts, as the recipes place does; nothing while that place is
// off or the tab hidden) and shows the newest parked run, with go on.

import type { ComponentChildren, JSX } from "preact";
import * as api from "../lib/api.js";
import { classes } from "../lib/format.js";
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
    <div class={classes("replace-ask wait-band", className)} role="status">
      <IconAlert size="lg" />
      <div class="replace-ask-text"><b>{title}</b><span>{detail}</span></div>
      {children}
    </div>
  );
}

type Parked = { at?: string; why?: string; code?: string; round?: number };

// Why a run waits, by the code the server gives (recipes/steps.py's Wait.code).
const PARKED_WORDS: Record<string, (parked: Parked) => string> = {
  "recipe.wait.keep": () => t("keep what fits in assets, then go on"),
  "recipe.wait.look": () => t("look at what it made, then go on"),
  "recipe.wait.round": (parked) => t("round {n} is done; go round again, or finish the loop", { n: parked.round ?? "" }),
};

// A run parked after a loop's round: go on is another round (`again`), or the loop ends there.
export const isRoundWait = (run: Run): boolean => ((run.parked || {}) as Parked).code === "recipe.wait.round";

// What a parked run says of itself: why it waits, in the person's words; a reason the page has no
// words for reads as the server's English.
export function parkedDetail(run: Run): string {
  const parked = (run.parked || {}) as Parked;
  const words = PARKED_WORDS[parked.code || ""];
  return words ? words(parked) : parked.why || "";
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
  const finish = () => run(() => api.recipes.goOn(first.id, { again: false }), { onDone: reload });
  const title = parked.length > 1 ? t("{n} recipe runs wait for you", { n: parked.length }) : t("the run {name} waits for you", { name: first.label });
  return (
    <WaitBand className="run-ask" title={title} detail={parkedDetail(first)}>
      <button type="button" class="btn text small" onClick={onRecipes}>{t("open recipes →")}</button>
      {isRoundWait(first) && <button type="button" class="btn text small" disabled={busy} onClick={finish}>{t("finish the loop")}</button>}
      <button type="button" class="btn filled small" disabled={busy} aria-busy={busy} onClick={goOn}>{isRoundWait(first) ? t("another round") : t("go on")}</button>
    </WaitBand>
  );
}

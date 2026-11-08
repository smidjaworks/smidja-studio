// The band at the head of assets while a recipe run waits for you to keep what fits (recipes
// canvas, C2): which run, what to do, and go on, so the review and the run meet where the
// renders are. Read off the recipes line every few seconds while the place is open.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconAlert } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

type Run = Schema<"RecipeRun">;

const LOOK_MS = 2500;

type Parked = { run: Run; why: string };

// The runs parked for the person, newest first.
function useParkedRuns(): [Parked[], () => void] {
  const [parked, setParked] = useState<Parked[]>([]);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    const look = () =>
      api.recipes.runs()
        .then((line) => { if (live) setParked(line.entries.filter((run) => run.state === "parked").reverse().map((run) => ({ run, why: String((run.parked as { why?: string } | null)?.why || "") }))); })
        .catch(() => { if (live) setParked([]); });
    look();
    const timer = setInterval(look, LOOK_MS);
    return () => { live = false; clearInterval(timer); };
  }, [tick]);
  return [parked, () => setTick((n) => n + 1)];
}

type RunAskBandProps = { onRecipes: (() => void) | null };

export function RunAskBand({ onRecipes }: RunAskBandProps): JSX.Element | null {
  const showBanner = useBanner();
  const [parked, reload] = useParkedRuns();
  const first = parked[0];
  if (!first) return null;
  const goOn = () => api.recipes.goOn(first.run.id).then(reload).catch((e) => showBanner.error(e));
  const keeps = first.why === "keep what fits";
  return (
    <div class="replace-ask rc-parked run-ask" role="status">
      <IconAlert size="lg" />
      <div class="replace-ask-text">
        <b>{parked.length > 1 ? t("{n} recipe runs wait for you", { n: parked.length }) : t("the run {name} waits for you", { name: first.run.label })}</b>
        <span>{keeps ? t("keep what fits here, then go on") : first.why}</span>
      </div>
      {onRecipes && <button type="button" class="btn text small" onClick={onRecipes}>{t("open recipes →")}</button>}
      <button type="button" class="btn filled small" onClick={goOn}>{t("go on")}</button>
    </div>
  );
}

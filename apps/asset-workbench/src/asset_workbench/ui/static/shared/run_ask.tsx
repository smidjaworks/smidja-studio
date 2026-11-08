// A recipe run waiting for the person: the one band (recipes canvas, C2; the `.replace-ask`
// look) drawn under the recipes place's steps and at the head of assets. `WaitBand` is the
// band itself: what waits, what to do, its buttons. `RunAskBand` is the assets place's: it
// reads the recipes line every few seconds and shows the newest parked run, with go on.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconAlert } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

type Run = Schema<"RecipeRun">;

const LOOK_MS = 2500;

type WaitBandProps = { title: ComponentChildren; detail: ComponentChildren; className?: string; children?: ComponentChildren };

// The band: a warning glyph, what waits (bold) and what to do, then the buttons (children).
export function WaitBand({ title, detail, className = "", children }: WaitBandProps): JSX.Element {
  return (
    <div class={"replace-ask rc-parked" + (className ? " " + className : "")} role="status">
      <IconAlert size="lg" />
      <div class="replace-ask-text"><b>{title}</b><span>{detail}</span></div>
      {children}
    </div>
  );
}

// What a parked run says of itself: why it waits, in the person's words.
export function parkedDetail(run: Run): string {
  const parked = (run.parked || {}) as { at?: string; why?: string };
  if ((parked.at || "").endsWith(":after")) return t("look at what it made, then go on");
  if (parked.why === "keep what fits") return t("keep what fits in assets, then go on");
  return parked.why || "";
}

type Parked = { run: Run };

// The runs parked for the person, newest first, read again every few seconds.
function useParkedRuns(): [Parked[], () => void] {
  const [parked, setParked] = useState<Parked[]>([]);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    const look = () =>
      api.recipes.runs()
        .then((line) => { if (live) setParked(line.entries.filter((run) => run.state === "parked").reverse().map((run) => ({ run }))); })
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
  const title = parked.length > 1 ? t("{n} recipe runs wait for you", { n: parked.length }) : t("the run {name} waits for you", { name: first.run.label });
  return (
    <WaitBand className="run-ask" title={title} detail={parkedDetail(first.run)}>
      {onRecipes && <button type="button" class="btn text small" onClick={onRecipes}>{t("open recipes →")}</button>}
      <button type="button" class="btn filled small" onClick={goOn}>{t("go on")}</button>
    </WaitBand>
  );
}

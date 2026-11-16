// The folds under the essentials (generate.tsx): the palette, the sweep and the workflow's optional
// parameters, each folded to a line saying what it is set to, open and pinned as the person left them.

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { FoldSection } from "../../ui/fold_section.js";
import type { FoldProps } from "../../ui/fold_section.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import type { Unit } from "../../shared/pipeline_kind.js";
import { ParamFields } from "../../shared/render_params.js";
import { PalettePanel, paletteSummary } from "../generate_palette.js";
import { SweepPanel, sweepSummary } from "../generate_sweep.js";
import type { AxisDraft, SweepAxis } from "../generate_sweep.js";
import type { Render } from "./generate_model.js";
import type { Params, Settings } from "./use_settings.js";

type RenderFoldsProps = {
  pipeline: string;
  settings: Settings;
  params: Params;
  hasPaletteSlot: boolean;
  images: Render[];
  fold: (id: string) => FoldProps;
  sweepAxes: AxisDraft[];
  onSweepAxes: (axes: AxisDraft[]) => void;
  renders: number;
  unit: Unit;
  isBlocked: boolean;
  skipped: string[];
  onSweep: (axes: SweepAxis[]) => void;
};

export function RenderFolds(props: RenderFoldsProps): JSX.Element {
  const { pipeline, settings, params, hasPaletteSlot, fold, sweepAxes } = props;
  const paletteLine = paletteSummary(settings.palette, hasPaletteSlot);
  const sweepLine = sweepSummary(sweepAxes);
  const paramsLine = params.changed.length
    ? { summary: tn(params.changed.length, "{n} changed", "{n} changed"), changed: true }
    : { summary: t("the workflow's saved values"), changed: false };
  return <div class="render-folds">
    {settings.kind !== "video" && !settings.isAudio && <FoldSection title={t("palette")} className="render-fold-palette"
      summary={paletteLine.summary} changed={paletteLine.changed} {...fold("palette")}>
      <PalettePanel value={settings.palette} onChange={settings.setPalette} hasSlot={hasPaletteSlot} pictures={props.images.filter(isPicture)} />
    </FoldSection>}
    <FoldSection title={t("sweep")} summary={sweepLine.summary} changed={sweepLine.changed} {...fold("sweep")}>
      <SweepPanel pipeline={pipeline} open={fold("sweep").open} axes={sweepAxes} onAxes={props.onSweepAxes}
        renders={props.renders} unit={props.unit} disabled={props.isBlocked} onSweep={props.onSweep} />
    </FoldSection>
    <FoldSection title={t("optional parameters")} summary={paramsLine.summary} changed={paramsLine.changed} {...fold("params")}>
      <div class="adv-params">
        <p class="hint">{t("these come from the loaded workflow; change one to override its saved value (steps, cfg, sampler, negative prompt)")}</p>
        <ParamFields params={params} skipped={props.skipped} />
      </div>
    </FoldSection>
  </div>;
}

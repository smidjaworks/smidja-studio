// The refine panel's right column (refine_panel.tsx), in the order it is decided: what you want, the picture to match, the lines
// to keep, and how each round runs (images, seed, describe pipeline).

import type { JSX } from "preact";
import { EmptyState } from "../../ui/empty.js";
import { Segmented } from "../../ui/toggles.js";
import { Select, SelectBox } from "../../ui/select.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { IconCheck } from "../../ui/icons.js";
import { describeOption } from "../../shared/pipeline_kind.js";
import { NoDescribePipeline } from "../../shared/pipeline_needs.js";
import { Chip } from "../../ui/chip.js";
import { Thumb } from "../../shared/thumb.js";
import { COUNTS } from "./refine_model.js";
import type { PanelPicture } from "./refine_model.js";
import { t, tn } from "../../lib/i18n.js";

// The panel's fields and their setters (refine_panel.tsx's useWantForm).
export type WantForm = {
  target: string;
  setTarget: (target: string) => void;
  picture: PanelPicture | null;
  setPicture: (picture: PanelPicture | null) => void;
  keep: string[];
  toggleKeep: (line: string) => void;
  typedKeep: string;
  setTypedKeep: (text: string) => void;
  addKeep: () => void;
  per: number;
  setPer: (per: number) => void;
  sameSeed: boolean;
  setSameSeed: (same: boolean) => void;
  pipelines: Schema<"Workflow">[] | null;
  workflow: string;
  setWorkflow: (workflow: string) => void;
  isWithoutPipeline: boolean;
};

type WantProps = { want: WantForm; isBusy: boolean };
// How many rounds *auto-run* runs without asking: a setting of the round, so it sits with the
// others (dialog consistency canvas 2026-11-18, 6A), and auto-run itself beside its number
// (approved 2026-12-19, D23), so the foot is close, use round n and run round n+1.
export type AutoRounds = { count: number; most: number; onCount: (count: number) => void; canRun: boolean; onRun: () => void };

// The rounds auto-run runs unasked, captioned as the round's other settings, and auto-run beside it.
function AutoRoundsField({ auto, isBusy }: { auto: AutoRounds; isBusy: boolean }): JSX.Element {
  return <div class="dsc-seg-field"><div class="field-cap">{t("rounds to run unasked")}</div>
    <div class="rf-auto-row">
      <SelectBox className="rf-auto" size="sm" label={t("rounds to run unasked")} value={String(auto.count)} disabled={isBusy}
        options={Array.from({ length: auto.most }, (_, k): Choice => [String(k + 1), `${k + 1}×`])}
        onChange={(event) => auto.onCount(Number(event.currentTarget.value))} />
      <button type="button" class="btn tonal small" disabled={isBusy || !auto.canRun} onClick={auto.onRun}
        title={tn(auto.count, "run {n} round without asking", "run {n} rounds without asking")}>
        {tn(auto.count, "auto-run {n} round", "auto-run {n} rounds")}</button>
    </div></div>;
}

// The lines to keep, as chips that stop keeping one, and a field to type another.
function KeepLines({ want, isBusy }: WantProps): JSX.Element {
  return <>
    <div class="field-cap">{t("keep these")}</div>
    <div class="tag-row" aria-label={t("lines to keep")}>
      {want.keep.map((line) => <Chip key={line} on={true} title={t("stop keeping this")}
        disabled={isBusy} onClick={() => want.toggleKeep(line)}><IconCheck size="xs" /> {line.length > 40 ? line.slice(0, 40) + "…" : line}</Chip>)}
      {want.keep.length === 0 && <EmptyState inline icon={IconCheck} title={t("nothing kept yet")}>{t("Press keep on a line the model saw, or type one below.")}</EmptyState>}
    </div>
    <TextField bare label={t("add a line to keep")} placeholder={t("type one and press Enter, or press keep on a line the model saw")}
      value={want.typedKeep} disabled={isBusy} onInput={(event) => want.setTypedKeep(event.currentTarget.value)} onEnter={want.addKeep} />
  </>;
}

// How each round runs: images per round, the seed, and the describe pipeline when there is a choice.
function RoundOptions({ want, isBusy, auto }: WantProps & { auto: AutoRounds }): JSX.Element {
  return <div class="rf-opts stack gap-8">
    <div class="dsc-seg-field"><div class="field-cap">{t("images per round")}</div>
      <Segmented label={t("images per round")} value={want.per} disabled={isBusy} onChange={want.setPer} options={COUNTS.map((count): Segment => [count, count])} /></div>
    <div class="dsc-seg-field"><div class="field-cap">{t("seed")}</div>
      <Segmented label={t("seed")} value={want.sameSeed} disabled={isBusy} onChange={want.setSameSeed}
        options={[[true, t("same every round")], [false, t("new each round")]]} /></div>
    {want.pipelines && want.pipelines.length > 1 && <Select label={t("describe pipeline")} value={want.workflow} disabled={isBusy}
      title={t("the vision model that describes the renders and the picture to match")}
      options={want.pipelines.map(describeOption)} onChange={(event) => want.setWorkflow(event.currentTarget.value)} />}
    <AutoRoundsField auto={auto} isBusy={isBusy} />
  </div>;
}

export function WantColumn({ want, isBusy, auto, onChoose }: WantProps & { auto: AutoRounds; onChoose: () => void }): JSX.Element {
  return <div class="rf-want stack gap-10">
    <div class="field-cap">{t("what you want")}</div>
    <TextArea label={t("target")} ariaLabel={t("what you want")} rows="4" value={want.target} disabled={isBusy}
      placeholder={t("a hooded deer carrying a lantern, muted forest-green palette, side view")}
      onInput={(event) => want.setTarget(event.currentTarget.value)} />
    <div class="rf-pic">
      {want.picture
        ? <><Thumb src={want.picture.preview} lazy={false} /><span class="hint grow"><b>{want.picture.name}</b><br />{t("the picture to match")}</span>
            <button type="button" class="btn text small" disabled={isBusy} onClick={() => want.setPicture(null)}>{t("remove")}</button></>
        : <button type="button" class="btn tonal small" disabled={isBusy} onClick={onChoose}>{t("or choose a picture to match")}</button>}
    </div>
    <KeepLines want={want} isBusy={isBusy} />
    <RoundOptions want={want} isBusy={isBusy} auto={auto} />
    <p class="hint">{t("The same seed means a change in the picture comes from the prompt, not the dice.")}</p>
    {want.isWithoutPipeline && <NoDescribePipeline />}
  </div>;
}

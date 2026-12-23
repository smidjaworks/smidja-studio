// How it renders (`.ask-how`; in the window canvas 2026-12-16, rows a and "7 more"): the panel the
// ask bar's chip opens over it. The pipeline, how many, the seed and the longest side sent, the
// two ticks, then the rest of the pipeline's own settings behind "N more", as many as it has. A
// changed one is said in the chip while the panel is shut, and can be put back here. A whole
// prompt (ask_prompt.tsx) goes as it stands, so the enhancer has no tick then.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Captioned } from "../ui/fields.js";
import { Combo, SelectBox } from "../ui/select.js";
import { Segmented } from "../ui/toggles.js";
import { IconChevronDown, IconChevronRight } from "../ui/icons.js";
import { joined } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { editPipelineChoices } from "./edit_render.js";
import type { EditForm } from "./edit_pictures.js";
import { changedWords } from "./edit_knobs.js";
import { ParamInputs, SIZES, paramKey } from "./render_params.js";
import { SendSideField } from "./send_side.js";
import { BackdropField } from "./backdrop_field.js";
import { EnhancerTick, SEED_CHOICES, SnapTick } from "./render_options.js";

// The pipeline the form renders with, by its title; its file's name when the list has none.
const pipelineOf = ({ edits, workflow }: EditForm): string => {
  const choice = editPipelineChoices(edits || []).find((one) => (one as { value: string }).value === workflow) as { label?: string } | undefined;
  return choice?.label || t("choose a pipeline");
};

// What the chip says: the pipeline, how many each, and every setting changed from the workflow's.
export function howSummary(form: EditForm): string {
  const { params, size } = form.knobs;
  return joined(pipelineOf(form), String(form.seeds), size.trim(),
    ...params.changed.map((field) => changedWords(field, params.values[paramKey(field)])));
}

function SeedChoice({ form }: { form: EditForm }): JSX.Element {
  const options = [{ value: "new", label: t("new each time") },
    ...(form.hasSeed && form.isSeedFree ? [{ value: "own", label: t("from its seed, {seed}", { seed: form.one?.seed }) }] : [])];
  return (
    <Captioned label={t("seed")}><SelectBox label={t("seed")} value={form.fromSeed ? "own" : "new"} options={options}
      onChange={(event) => form.setSameSeed(event.currentTarget.value === "own")} /></Captioned>
  );
}

// What everyone asks: which pipeline, how many, from which seed, sent how large. `isOneEach`: several
// frames of a set are drawn once each, so how many is not asked.
function MainSettings({ form, isOneEach }: { form: EditForm; isOneEach: boolean }): JSX.Element {
  return (
    <div class="ask-how-grid">
      <Captioned label={t("pipeline")}><SelectBox label={t("pipeline")} value={form.workflow} options={editPipelineChoices(form.edits || [])}
        onChange={(event) => form.setWorkflow(event.currentTarget.value)} /></Captioned>
      <Captioned label={t("pictures")}><Segmented label={t("pictures")} value={form.seeds} onChange={form.setSeeds}
        options={SEED_CHOICES.map((count) => ({ value: count, label: String(count), disabled: isOneEach && count !== form.seeds,
          title: isOneEach ? t("one of each frame, all from one seed, so they stay alike") : undefined }))} /></Captioned>
      <SeedChoice form={form} />
      <SendSideField send={form.knobs.send} />
    </div>
  );
}

// The rest the pipeline has, and the ones changed from what it has saved, to put back at once.
function MoreSettings({ form }: { form: EditForm }): JSX.Element {
  const { size, setSize, send, params } = form.knobs;
  const putBack = () => params.changed.forEach((field) => params.setValue(paramKey(field), field.value));
  return (
    <div class="ask-more">
      <div class="ask-how-grid">
        <Combo label={t("size back")} value={size} placeholder={send.side ? t("as sent") : t("as the source")} options={SIZES}
          onInput={(event) => setSize(event.currentTarget.value)} />
        <ParamInputs params={params} />
      </div>
      {params.changed.length > 0 && <div class="ask-how-row row">
        <span class="hint">{t("in this pipeline: {what}", { what: params.changed.map((field) => changedWords(field, field.value)).join(" · ") })}</span>
        <button type="button" class="btn text small" onClick={putBack}>{t("put it back")}</button></div>}
    </div>
  );
}

export function AskHow({ form, isOneEach = false }: { form: EditForm; isOneEach?: boolean }): JSX.Element {
  const [isMore, setMore] = useState(false);
  const count = form.knobs.params.optional.length + 1; // and the size back
  return (
    <div class="ask-how" role="group" aria-label={t("how it renders")}>
      <MainSettings form={form} isOneEach={isOneEach} />
      <div class="ask-how-row row">
        <span class="ropt-seeds"><span class="ropt-cap">{t("background")}</span>
          <BackdropField backdrop={form.backdrop} prompts={[form.instruction]} none={t("keep its background")} /></span>
        <SnapTick checked={form.snap} onChange={form.setSnap} />
        {form.isEnhanced && !form.mode.isVariant && <EnhancerTick checked={form.skipEnhancer} onChange={form.setSkipEnhancer} />}
        <span class="grow"></span>
        <button type="button" class="btn text small" aria-expanded={isMore} onClick={() => setMore(!isMore)}>
          {isMore ? <IconChevronDown size="sm" /> : <IconChevronRight size="sm" />} {isMore ? t("less") : tn(count, "{n} more", "{n} more")}</button>
      </div>
      {isMore && <MoreSettings form={form} />}
    </div>
  );
}

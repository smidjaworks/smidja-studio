// How it renders (`.ask-how`; in the window canvas 2026-12-16, rows a and "7 more"): the panel the
// ask bar's chip opens over it. The pipeline, how many, the seed and the longest side sent, the
// two ticks, then the rest of the pipeline's own settings behind "N more", as many as it has. A
// changed one is said in the chip while the panel is shut, and can be put back here. Last, for
// one picture, the prompt it was made with, which "edit this instead" puts in the bar.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Captioned } from "../ui/fields.js";
import { Combo, SelectBox } from "../ui/select.js";
import { Check, Segmented } from "../ui/toggles.js";
import { IconChevronDown, IconChevronRight } from "../ui/icons.js";
import { t, tn } from "../lib/i18n.js";
import { editPipelineChoices } from "./edit_render.js";
import type { EditForm } from "./edit_pictures.js";
import { changedWords } from "./edit_knobs.js";
import { ParamInputs, SIZES, paramKey } from "./render_params.js";
import { SendSideField } from "./send_side.js";
import { EnhancerTick, SEED_CHOICES, SnapTick } from "./render_options.js";

// The pipeline the form renders with, by its title; its file's name when the list has none.
const pipelineOf = ({ edits, workflow }: EditForm): string => {
  const choice = editPipelineChoices(edits || []).find((one) => (one as { value: string }).value === workflow) as { label?: string } | undefined;
  return choice?.label || t("choose a pipeline");
};

// What the chip says: the pipeline, how many each, and every setting changed from the workflow's.
export function howSummary(form: EditForm): string {
  const { params, size } = form.knobs;
  return [pipelineOf(form), String(form.each), size.trim(),
    ...params.changed.map((field) => changedWords(field, params.values[paramKey(field)]))].filter(Boolean).join(" · ");
}

function SeedChoice({ form }: { form: EditForm }): JSX.Element {
  const options = [{ value: "new", label: t("new each time") },
    ...(form.hasSeed && form.seedFits ? [{ value: "own", label: t("from its seed, {seed}", { seed: form.one?.seed }) }] : [])];
  return (
    <Captioned label={t("seed")}><SelectBox label={t("seed")} value={form.fromSeed ? "own" : "new"} options={options}
      onChange={(event) => form.setSameSeed(event.currentTarget.value === "own")} /></Captioned>
  );
}

// What everyone asks: which pipeline, how many, from which seed, sent how large.
function MainSettings({ form }: { form: EditForm }): JSX.Element {
  return (
    <div class="ask-how-grid">
      <Captioned label={t("pipeline")}><SelectBox label={t("pipeline")} value={form.workflow} options={editPipelineChoices(form.edits || [])}
        onChange={(event) => form.setWorkflow(event.currentTarget.value)} /></Captioned>
      <Captioned label={t("pictures")}><Segmented label={t("pictures")} value={form.each} onChange={form.setSeeds}
        options={SEED_CHOICES.map((count) => [count, String(count)] as [number, string])} /></Captioned>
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
      {params.changed.length > 0 && <div class="ask-how-row">
        <span class="hint">{t("in this pipeline: {what}", { what: params.changed.map((field) => changedWords(field, field.value)).join(" · ") })}</span>
        <button type="button" class="btn text small" onClick={putBack}>{t("put it back")}</button></div>}
    </div>
  );
}

// The prompt the picture was made with; `isPrompt` while the bar holds it to be rewritten.
function MadeWith({ form, isPrompt, onPrompt }: { form: EditForm; isPrompt: boolean; onPrompt: (isPrompt: boolean) => void }): JSX.Element | null {
  const own = form.own.own;
  if (!own || own.origin === "none") return null;
  return (
    <div class="ask-how-sent">
      <div class="ask-how-row"><span class="field-cap">{t("the prompt it was made with")}</span><span class="grow"></span>
        <button type="button" class="btn text small" onClick={() => onPrompt(!isPrompt)}>{isPrompt ? t("say what to change instead") : t("edit this instead")}</button></div>
      <p>{own.prompt}</p>
    </div>
  );
}

type AskHowProps = { form: EditForm; isPrompt: boolean; onPrompt: ((isPrompt: boolean) => void) | null };

export function AskHow({ form, isPrompt, onPrompt }: AskHowProps): JSX.Element {
  const [isMore, setMore] = useState(false);
  const count = form.knobs.params.optional.length + 1; // and the size back
  return (
    <div class="ask-how" role="group" aria-label={t("how it renders")}>
      <MainSettings form={form} />
      <div class="ask-how-row">
        <SnapTick checked={form.snap} onChange={form.setSnap} />
        {form.isEnhanced && <EnhancerTick checked={form.skipEnhancer} onChange={form.setSkipEnhancer} />}
        <span class="grow"></span>
        <button type="button" class="btn text small" aria-expanded={isMore} onClick={() => setMore(!isMore)}>
          {isMore ? <IconChevronDown size="sm" /> : <IconChevronRight size="sm" />} {isMore ? t("less") : tn(count, "{n} more", "{n} more")}</button>
      </div>
      {isMore && <MoreSettings form={form} />}
      {onPrompt && <MadeWith form={form} isPrompt={isPrompt} onPrompt={onPrompt} />}
    </div>
  );
}

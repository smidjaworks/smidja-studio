// Generate's knobs in the render options of the variant dialog (edit_pictures.tsx, variant canvas
// VA) and of change view (rotate_ask.tsx), the same state through one hook (useEditKnobs):
// the size (the source's own unless one is typed), the seed strategy and the pipeline's optional
// parameters (steps, cfg, sampler, scheduler, negative, denoise), the same fields generate draws
// (render_params.tsx). The parameters show only when the pipeline exposes them; only what was
// changed from the workflow's saved value is sent, and the fold's bar says what is set.
// The longest side sent (send_side.tsx, canvas R2) comes first: the size is then what comes
// back ("size back"), as sent unless one is typed.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Combo, Select } from "../ui/select.js";
import { Loading } from "../ui/empty.js";
import { usePref, isChoiceOf } from "../lib/prefs.js";
import { t, tn } from "../lib/i18n.js";
import { SendSideField, SendSideHint, sendBody, sendSummary, useSendSide } from "./send_side.js";
import type { Workflow } from "./pipelines_model.js";
import { ParamInputs, ParamsUnread, SIZES, SavedValuesNotice, STRATEGIES, paramKey, paramOverrides, sizeBody, useRenderParams } from "./render_params.js";
import type { Overrides, RenderField, RenderParams } from "./render_params.js";

// An edit's seeds all start the pictures alike, so "the same seed every image" would make one
// picture several times: it has the others only.
const EDIT_STRATEGIES = STRATEGIES.filter(([id]) => id !== "fixed");
const isStrategy = isChoiceOf(EDIT_STRATEGIES);
// The size the body asks for when none is typed: the first picture's own.
const SOURCE_SIZE = "source";
const NOTHING_HIDDEN: ReadonlySet<string> = new Set<string>();

// What the knobs read beside the pipeline: the pipelines it is one of (a Qwen-Image one sends
// 1024 px to start with) and the picture that goes in at its own size (fullPictureUrl).
type KnobsFrom = { pipelines?: ReadonlyArray<Workflow> | null; src?: string | null };

// The knobs' state for `workflow`; the seed strategy is remembered under the dialog's own prefs,
// `<prefs>.strategy` (`picture_edit` for a variant and edit with a pipeline, `rotate` for change view).
export function useEditKnobs(workflow: string | null | undefined, prefs = "picture_edit", { pipelines = null, src = null }: KnobsFrom = {}) {
  // Typed per edit: "as the source" is the start every time.
  const [size, setSize] = useState("");
  const [strategy, setStrategy] = usePref(`${prefs}.strategy`, "increment", { valid: isStrategy });
  const params = useRenderParams(workflow, true, NOTHING_HIDDEN);
  const send = useSendSide(workflow, pipelines, src);
  return { size, setSize, strategy, setStrategy, params, send };
}

type EditKnobs = ReturnType<typeof useEditKnobs>;
// What the edit's body takes of them (FrameEditBody's size, max_side, seed_strategy and overrides).
export type KnobsBody = { size: string; max_side?: number; seed_strategy?: string; overrides?: Overrides };

// A changed parameter as the fold's bar says it: "20 steps", "cfg 4.5", "negative changed".
export function changedWords(field: RenderField, value: unknown): string {
  if (field.widget === "steps") return tn(Number(value), "{n} step", "{n} steps");
  if (field.kind === "text") return t("{what} changed", { what: field.label });
  if (value === "") return t("{what} changed", { what: field.label }); // emptied: there is no value to say
  return `${field.label} ${String(value)}`;
}

// What the fold's bar says of these knobs, in the order they are drawn.
// A size left empty is said only when nothing is sent smaller: "sent at 1024 px" says it then.
function knobsSummary({ size, strategy, params, send }: EditKnobs): string[] {
  const sized = size.trim() ? size.trim().replace(/\s*x\s*/i, "×") : send.side ? "" : t("as the source");
  return [
    sendSummary(send),
    sized,
    strategy === "random" ? t("random seeds") : "",
    ...params.changed.map((field) => changedWords(field, params.values[paramKey(field)])),
  ].filter(Boolean);
}

// What the edit's body takes of them: the size, the strategy and the changed parameters.
export function knobsBody({ size, strategy, params, send }: EditKnobs): KnobsBody {
  const overrides = paramOverrides(params.changed, params.values);
  return {
    size: sizeBody(size) || SOURCE_SIZE,
    ...sendBody(send),
    ...(strategy !== "increment" ? { seed_strategy: strategy } : {}),
    ...(Object.keys(overrides).length ? { overrides } : {}),
  };
}

// Why the pipeline's own fields are not there yet, or that they are only its saved values.
function ParamsNote({ params }: { params: RenderParams }): JSX.Element | null {
  if (params.isLoading) return <Loading inline>{t("reading the workflow…")}</Loading>;
  if (params.unread) return <ParamsUnread unread={params.unread} />;
  if (params.optional.length && !params.isLive) {
    return <SavedValuesNotice />;
  }
  return null;
}

function EditKnobFields({ knobs }: { knobs: EditKnobs }): JSX.Element {
  const { size, setSize, strategy, setStrategy, params, send } = knobs;
  return <>
    <div class="fields">
      <SendSideField send={send} />
      <Combo label={t("size back")} value={size} placeholder={send.side ? t("as sent") : t("as the source")} options={SIZES}
        title={t("left empty, the results are the size of the picture that goes in")}
        onInput={(event) => setSize(event.currentTarget.value)} />
      <Select label={t("seed strategy")} value={strategy} options={EDIT_STRATEGIES}
        onChange={(event) => setStrategy(event.currentTarget.value)} />
      <ParamInputs params={params} />
    </div>
    <SendSideHint sizeBack />
    <ParamsNote params={params} />
  </>;
}

// The knobs as RenderOptions takes them: what its bar says of them, and their fields.
export const knobsOption = (knobs: EditKnobs): { summary: string[]; fields: JSX.Element } =>
  ({ summary: knobsSummary(knobs), fields: <EditKnobFields knobs={knobs} /> });

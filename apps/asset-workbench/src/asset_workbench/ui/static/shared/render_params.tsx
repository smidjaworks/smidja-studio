// A pipeline's optional parameters (steps, cfg, sampler, scheduler, denoise, the negative), read
// from its loaded workflow, and the size and seed strategy choices: what generate's essentials
// and its "optional parameters" fold ask (stages/generate/), and the variant dialog's render
// options too (edit_knobs.tsx). Only what was changed from the workflow's saved value is sent.

import type { JSX } from "preact";
import { useMemo, useState } from "../vendor/hooks.module.js";
import { CouldNotLoad, Loading } from "../ui/empty.js";
import { ServiceNotice } from "../ui/service_notice.js";
import * as api from "../lib/api.js";
import { unreadOf, useAnswer } from "../lib/hooks.js";
import type { Unread } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";
import { AddParam, useAddedKeys } from "./added_params.js";
import type { MoreField } from "./added_params.js";
import { ParamMarks } from "./param_marks.js";
import { paramKind } from "./param_kinds.js";
import type { ParamField } from "./param_kinds.js";

// The sampler's and the negative prompt's; or, added by name, any other value of the workflow.
export type RenderField = Schema<"RenderField"> | MoreField;
// Values patched into the graph, {node: {widget: value}}.
export type Overrides = Record<string, Record<string, unknown>>;

// Suggestions only: the size box accepts any W×H, typed with × or x.
export const SIZES = ["512×512", "768×768", "1024×1024", "768×1152", "1152×768"];

// A size as typed (768×768, 768x768, "768 x 768") as the server takes it, 768x768; "" for none.
export const sizeBody = (typed: string): string => typed.trim().replace(/\s*[x×]\s*/i, "x");
export const STRATEGIES: [string, string, string][] = [
  ["increment", t("increment"), t("seed + 1 per image")],
  ["fixed", t("fixed"), t("same seed every image")],
  ["random", t("random"), t("new seed each time")],
];

export const paramKey = (field: { node: string; widget: string }): string => `${field.node}::${field.widget}`;

// Only what was changed from the workflow's saved value is sent; the rest renders as saved.
export const isChanged = (field: RenderField, values: Record<string, unknown>): boolean =>
  String(values[paramKey(field)] ?? "") !== String(field.value ?? "");

// The changed parameters as overrides on their nodes. A text emptied is sent empty; a number left
// empty or unreadable is not sent.
export function paramOverrides(changed: ReadonlyArray<RenderField>, values: Record<string, unknown>): Overrides {
  const overrides: Overrides = {};
  for (const field of changed) {
    const raw = values[paramKey(field)];
    if (raw == null) continue;
    // a field's value is what its input typed; a choice goes back as ComfyUI lists it, a number as one
    const value = field.options?.find((option) => String(option) === String(raw)) ?? paramKind(field.kind).parse(raw as string);
    if (value === undefined) continue;
    (overrides[field.node] || (overrides[field.node] = {}))[field.widget] = value;
  }
  return overrides;
}

const NO_FIELDS: RenderField[] = [];
const NO_MORE: MoreField[] = [];

// Whether the card shows this value already: itself, or another input it is set along with.
const isShownElsewhere = (field: MoreField, hidden: ReadonlySet<string>): boolean =>
  hidden.has(paramKey(field)) || field.also.some((other) => hidden.has(paramKey(other)));

// Which of the workflow's other values are shown: the `keys` added for this pipeline, and those
// `start` sets, so nothing goes with a render unseen, but for the ones put `away` since.
type Shown = { hidden: ReadonlySet<string>; keys: ReadonlyArray<string>; start: Overrides | null; away: ReadonlyArray<string> };

// The workflow's other values: those shown, and those still to add.
export function splitMore(more: ReadonlyArray<MoreField>, { hidden, keys, start, away }: Shown) {
  const offered = more.filter((field) => !isShownElsewhere(field, hidden));
  const isStarted = (field: MoreField) => start?.[field.node]?.[field.widget] !== undefined && !away.includes(paramKey(field));
  const isAdded = (field: MoreField) => keys.includes(paramKey(field)) || isStarted(field);
  return { added: offered.filter(isAdded), addable: offered.filter((field) => !isAdded(field)) };
}

type ParamsRead = Answer<"getRenderFields"> & { pipeline: string };
type Values = Record<string, unknown>;

const savedValues = (read: ParamsRead | null, start: Overrides | null): Values => {
  const all: RenderField[] = [...(read?.fields ?? []), ...(read?.more ?? [])];
  return Object.fromEntries(all.map((field) => [paramKey(field), start?.[field.node]?.[field.widget] ?? field.value]));
};

// The values shown: what was typed (and put `away`) over the ones they started from. Another
// workflow's, or the same read again, start afresh, so a value typed for one never goes with another.
function useValues(read: ParamsRead | null, start: Overrides | null) {
  const saved = useMemo(() => savedValues(read, start), [read, start]);
  const [held, setHeld] = useState<{ over: Values; typed: Values; away: string[] }>({ over: saved, typed: {}, away: [] });
  const nowOf = (now: typeof held) => (now.over === saved ? now : { over: saved, typed: {}, away: [] });
  const { typed, away } = nowOf(held);
  const setValue = (key: string, value: unknown) => setHeld((now) => ({ ...nowOf(now), typed: { ...nowOf(now).typed, [key]: value } }));
  const setAway = (key: string, isAway: boolean) =>
    setHeld((now) => ({ ...nowOf(now), away: [...nowOf(now).away.filter((each) => each !== key), ...(isAway ? [key] : [])] }));
  return { values: { ...saved, ...typed }, away, setValue, setAway };
}

// The fields of `pipeline`, read once `isWanted` and kept after, so what was changed still goes
// with the render; `hidden` are the keys shown elsewhere (generate's clip knobs), `start` the
// values to start on in place of the workflow's saved ones (an asset's, "more like this").
export function useRenderParams(pipeline: string | null | undefined, isWanted: boolean, hidden: ReadonlySet<string>, start: Overrides | null = null) {
  const isAsked = isWanted && !!pipeline;
  const read = useAnswer<ParamsRead>(() => (pipeline && isWanted ? api.generate.params(pipeline).then((answer) => ({ ...answer, pipeline })) : null), [pipeline, isWanted],
    { empty: null });
  // The last answer stays while another pipeline is read: it is not this one's.
  const answer = read.answer?.pipeline === pipeline ? read.answer : null;
  const { values, away, setValue, setAway } = useValues(answer, start);
  const { keys, add, putAway } = useAddedKeys(pipeline);
  const fields = answer?.fields ?? NO_FIELDS;
  const own = fields.filter((field) => !hidden.has(paramKey(field)));
  const { added, addable } = splitMore(answer?.more ?? NO_MORE, { hidden, keys, start, away });
  const optional: RenderField[] = [...own, ...added];
  return { fields, values, isLive: answer?.live ?? true, isLoading: isAsked && !read.error && (read.loading || !answer), unread: unreadOf(read), own, added, addable, optional,
    changed: optional.filter((field) => isChanged(field, values)), setValue,
    add: (key: string) => { setAway(key, false); add(key); },
    // Put away, it renders as saved: a value nobody sees is never sent.
    putAway: (field: RenderField) => { const key = paramKey(field); setValue(key, field.value); setAway(key, true); putAway(key); } };
}

export type RenderParams = ReturnType<typeof useRenderParams>;

// The fields of the optional parameters (or the `fields` given of them), one per field, each with
// its way back to the saved value, an added one with its ×.
export function ParamInputs({ params, fields = params.optional }: { params: RenderParams; fields?: ReadonlyArray<RenderField> }): JSX.Element {
  return <>{fields.map((field) => {
    const key = paramKey(field);
    const { Field } = paramKind(field.kind);
    const isAdded = params.added.some((each) => paramKey(each) === key);
    const marks = <ParamMarks label={field.label} saved={field.value} isChanged={isChanged(field, params.values)}
      onBack={() => params.setValue(key, field.value)} onAway={isAdded ? () => params.putAway(field) : null} />;
    // a RenderField is a ParamField, and its value is what was typed or saved
    return <Field key={key} field={field as ParamField} value={(params.values[key] ?? "") as string} onChange={(raw) => params.setValue(key, raw)} marks={marks} />;
  })}</>;
}

// While ComfyUI does not answer the fields are the workflow's saved values, not what ComfyUI
// offers: the compact ServiceNotice, said where the fields are (generate's fold, edit's knobs).
export function SavedValuesNotice(): JSX.Element {
  return <ServiceNotice state="saved" compact>{t("ComfyUI is not reachable, so these are the saved values; sampler and scheduler are free text.")}</ServiceNotice>;
}

// The parameters that could not be read, and the way to read them again.
export function ParamsUnread({ unread }: { unread: Unread }): JSX.Element {
  return <CouldNotLoad inline title={t("the workflow's parameters could not be read")} error={unread.error} onRetry={unread.retry} />;
}

// The optional parameters' fields, or why there are none.
export function ParamFields({ params, skipped = [] }: { params: RenderParams; skipped?: string[] }): JSX.Element {
  if (params.isLoading) return <Loading inline>{t("reading the workflow…")}</Loading>;
  if (params.unread) return <ParamsUnread unread={params.unread} />;
  if (params.fields.length === 0 && !params.added.length && !params.addable.length) return <p class="hint">{t("this workflow exposes no overridable parameters")}</p>;
  return <>
    {!params.isLive && <SavedValuesNotice />}
    <div class="fields"><ParamInputs params={params} fields={params.own} /></div>
    {params.added.length > 0 && <>
      <div class="param-group"><span class="card-label">{t("added to this pipeline")}</span><span class="hint">{t("they stay here for its next run")}</span></div>
      <div class="fields"><ParamInputs params={params} fields={params.added} /></div>
    </>}
    <AddParam fields={params.addable} keyOf={paramKey} onAdd={params.add} />
    {skipped.length > 0 && <p class="note">{t("note: left {fields} unchanged — the mapped node has no such widget. Pin it in the pipeline step.",
      { fields: skipped.join(", ") })}</p>}
  </>;
}

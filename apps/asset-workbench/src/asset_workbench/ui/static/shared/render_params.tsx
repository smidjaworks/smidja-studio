// A pipeline's optional parameters (steps, cfg, sampler, scheduler, denoise, the negative), read
// from its loaded workflow, and the size and seed strategy choices: what generate's essentials
// and its "optional parameters" fold ask (stages/generate/), and the variant dialog's render
// options too (edit_knobs.tsx). Only what was changed from the workflow's saved value is sent.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { CouldNotLoad, Loading } from "../ui/empty.js";
import { ServiceNotice } from "../ui/service_notice.js";
import * as api from "../lib/api.js";
import { unreadOf, useAnswer } from "../lib/hooks.js";
import type { Unread } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";
import { paramKind } from "./param_kinds.js";
import type { ParamField } from "./param_kinds.js";

export type RenderField = Schema<"RenderField">;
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

// The changed parameters as overrides on their nodes; one left empty or unreadable is not sent.
export function paramOverrides(changed: ReadonlyArray<RenderField>, values: Record<string, unknown>): Overrides {
  const overrides: Overrides = {};
  for (const field of changed) {
    const raw = values[paramKey(field)];
    if (raw === "" || raw == null) continue;
    const value = paramKind(field.kind).parse(raw as string); // a field's value is what its input typed
    if (value === undefined) continue;
    (overrides[field.node] || (overrides[field.node] = {}))[field.widget] = value;
  }
  return overrides;
}

const NO_FIELDS: RenderField[] = [];

// The fields of `pipeline`, read once `isWanted` and kept after, so what was changed still goes
// with the render; `hidden` are the keys shown elsewhere (generate's clip knobs), `start` the
// values to start on in place of the workflow's saved ones (an asset's, "more like this").
export function useRenderParams(pipeline: string | null | undefined, isWanted: boolean, hidden: ReadonlySet<string>, start: Overrides | null = null) {
  const isAsked = isWanted && !!pipeline;
  const read = useAnswer(() => (pipeline && isWanted ? api.generate.params(pipeline) : null), [pipeline, isWanted],
    { empty: null });
  const [values, setValues] = useState<Record<string, unknown>>({});
  useEffect(() => {
    setValues(Object.fromEntries((read.answer?.fields ?? []).map((field) => [paramKey(field), start?.[field.node]?.[field.widget] ?? field.value])));
  }, [read.answer, start]);
  const fields = read.answer?.fields ?? NO_FIELDS;
  const isLive = read.answer?.live ?? true;
  const isLoading = isAsked && read.loading;
  const optional = fields.filter((field) => !hidden.has(paramKey(field)));
  return { fields, values, isLive, isLoading, unread: unreadOf(read), optional, changed: optional.filter((field) => isChanged(field, values)),
    setValue: (key: string, value: unknown) => setValues((now) => ({ ...now, [key]: value })) };
}

export type RenderParams = ReturnType<typeof useRenderParams>;

// The fields of the optional parameters, one per field.
export function ParamInputs({ params }: { params: RenderParams }): JSX.Element {
  return <>{params.optional.map((field) => {
    const key = paramKey(field);
    const { Field } = paramKind(field.kind);
    // a RenderField is a ParamField whose options may be null (none), and its value is what was typed or saved
    return <Field key={key} field={field as ParamField} value={(params.values[key] ?? "") as string} onChange={(raw) => params.setValue(key, raw)} />;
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
  if (params.fields.length === 0) return <p class="hint">{t("this workflow exposes no overridable parameters")}</p>;
  return <>
    {!params.isLive && <SavedValuesNotice />}
    <div class="fields"><ParamInputs params={params} /></div>
    {skipped.length > 0 && <p class="note">{t("note: left {fields} unchanged — the mapped node has no such widget. Pin it in the pipeline step.",
      { fields: skipped.join(", ") })}</p>}
  </>;
}

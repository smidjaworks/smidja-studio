// Every other value of a pipeline's workflow (canvas 2026-12-27, C): added to its optional
// parameters by name, from a searched list, and kept for that pipeline until put away. Which were
// added is the person's own choice, one list per pipeline, the same in every game.

import type { JSX } from "preact";
import { isFolds, usePref } from "../lib/prefs.js";
import { t } from "../lib/i18n.js";
import { SelectBox } from "../ui/select.js";

export type MoreField = Schema<"RenderParam">;

type Added = Record<string, string[]>;

// The keys added for `pipeline`, and how one is added or put away.
export function useAddedKeys(pipeline: string | null | undefined) {
  const [added, setAdded] = usePref<Added>("render.added", {}, { valid: isFolds, scope: "global" });
  const keys = (pipeline && Array.isArray(added[pipeline]) ? added[pipeline] : []);
  const keep = (next: string[]) => { if (pipeline) setAdded((now) => ({ ...now, [pipeline]: next })); };
  return { keys, add: (key: string) => keep([...keys.filter((each) => each !== key), key]), putAway: (key: string) => keep(keys.filter((each) => each !== key)) };
}

const VALUE_MAX = 28;

function savedShort(value: unknown): string {
  const text = String(value ?? "");
  return text.length > VALUE_MAX ? text.slice(0, VALUE_MAX - 1) + "…" : text;
}

type AddParamProps = { fields: ReadonlyArray<MoreField>; keyOf: (field: MoreField) => string; onAdd: (key: string) => void };

// "add a parameter…": what the workflow's author put forward first, then node by node.
export function AddParam({ fields, keyOf, onAdd }: AddParamProps): JSX.Element | null {
  if (!fields.length) return null;
  const options: Choice[] = fields.map((field) => ({
    value: keyOf(field), label: field.label, desc: savedShort(field.value), search: `${field.title} ${field.widget}`,
    group: field.group === "author" ? t("put forward by the workflow's author") : field.title,
  }));
  return <div class="param-add"><SelectBox label={t("add a parameter")} placeholder={t("add a parameter…")} value="" options={options} searchable
    onChange={(event) => onAdd(event.currentTarget.value)} /></div>;
}

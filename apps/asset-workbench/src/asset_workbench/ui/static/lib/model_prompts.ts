// The words the page builds what a model reads from: a side's view, a move, an edit preset, the
// board's describe question. They are the server's model prompts (model_prompts/<group>/<id>.md,
// docs/spec/model-prompts.md), read once as the page starts (app.tsx waits for
// loadModelPrompts), never written in the page's code.

import * as api from "./api.js";

type ModelPrompt = Schema<"ModelPrompt">;
export type PromptValues = Record<string, string | number | ReadonlyArray<string>>;

const byKey = new Map<string, ModelPrompt>();
let loading: Promise<void> | null = null;

const keyOf = (id: string, variant: string | null | undefined): string => (variant ? `${id}@${variant}` : id);

// Read every model prompt; a page that could not is told so when it first builds a text.
export function loadModelPrompts(): Promise<void> {
  loading ??= api.modelPrompts().then(
    (answer) => { for (const prompt of answer.prompts) byKey.set(keyOf(prompt.id, prompt.variant), prompt); },
    () => { /* no answer: modelPrompt says so where a text is needed */ },
  );
  return loading;
}

// `$name` or `${name}` is a variable, `$$` a dollar sign (Python's string.Template, as the server).
const PLACE = /\$(?:(\$)|\{([_a-z][_a-z0-9]*)\}|([_a-z][_a-z0-9]*))/gi;

function valueText(value: string | number | ReadonlyArray<string>, separator: string): string {
  return typeof value === "string" ? value : typeof value === "number" ? String(value) : value.join(separator);
}

// A model prompt's text (its variant's, when it has one) with `values` put in. A value the
// prompt does not declare is passed over; a required one left out is an error, as on the server.
export function modelPrompt(id: string, values: PromptValues = {}, variant?: string | null): string {
  const prompt = (variant && byKey.get(keyOf(id, variant))) || byKey.get(id);
  if (!prompt) throw new Error(`the model prompt ${id} is not known; was the page's start cut short?`);
  const vars = new Map(prompt.vars.map((one) => [one.name, one]));
  return prompt.text.replace(PLACE, (_match: string, dollar?: string, braced?: string, bare?: string) => {
    if (dollar) return "$";
    const name = (braced || bare) as string;
    const value = values[name];
    if (value !== undefined) return valueText(value, vars.get(name)?.separator ?? "");
    if (vars.get(name)?.required) throw new Error(`the model prompt ${id} needs ${name}`);
    return "";
  });
}

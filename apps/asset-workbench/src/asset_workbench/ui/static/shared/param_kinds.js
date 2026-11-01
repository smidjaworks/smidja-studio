"use strict";

// The kinds a pipeline's own settings come in (/generate/params: int, float, bool, enum, text,
// and a plain line for anything else), one record each: how the field is drawn, how what was
// typed becomes the value sent, and whether a sweep can vary it. A new kind is a record here.
//
//   Field({ field, value, onChange(raw) })   the control, captioned with field.label
//   parse(raw)                               the value to send; undefined when it is not one
//   number(n)                                for a sweepable kind, a typed number made fit (int rounds)

import { html } from "../lib/html.js";
import { Select } from "../ui/select.js";
import { NumberField, TextArea, TextField } from "../ui/fields.js";

const same = (raw) => raw;
const parsed = (read) => (raw) => {
  const v = read(raw);
  return Number.isNaN(v) ? undefined : v;
};
const numberField = (step) => ({ field, value, onChange }) =>
  html`<${NumberField} label=${field.label} value=${value} step=${step} onInput=${(e) => onChange(e.currentTarget.value)} />`;

export const PARAM_KINDS = {
  int: { parse: parsed((raw) => parseInt(raw, 10)), number: Math.round, Field: numberField("1") },
  float: { parse: parsed((raw) => parseFloat(raw)), number: same, Field: numberField("0.1") },
  bool: {
    parse: (raw) => raw === true || raw === "true",
    Field: ({ field, value, onChange }) => html`<${Select} label=${field.label} value=${String(value)}
      options=${["true", "false"]} onChange=${(e) => onChange(e.currentTarget.value)} />`,
  },
  enum: {
    parse: same,
    Field: ({ field, value, onChange }) => html`<${Select} label=${field.label} value=${value} options=${field.options}
      onChange=${(e) => onChange(e.currentTarget.value)} />`,
  },
  text: {
    parse: same,
    Field: ({ field, value, onChange }) => html`<label class="knob param-wide">${field.label}
      <${TextArea} bare label=${field.label} value=${value} onInput=${(e) => onChange(e.currentTarget.value)} />
    </label>`,
  },
  line: {
    parse: same,
    Field: ({ field, value, onChange }) => html`<${TextField} label=${field.label} value=${value}
      onInput=${(e) => onChange(e.currentTarget.value)} />`,
  },
};

// The record for a field (or a kind's name); a plain line when the kind is not known.
export function paramKind(f) {
  return PARAM_KINDS[typeof f === "string" ? f : f && f.kind] || PARAM_KINDS.line;
}

// Whether a sweep can step through a field's values.
export const sweepable = (f) => !!paramKind(f).number;

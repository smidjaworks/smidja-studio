// The kinds a pipeline's own settings come in (/generate/params: int, float, bool, enum, text,
// and a plain line for anything else), one record each: how the field is drawn, how what was
// typed becomes the value sent, and whether a sweep can vary it. A new kind is a record here.
//
//   Field({ field, value, onChange(raw) })   the control, captioned with field.label
//   parse(raw)                               the value to send; undefined when it is not one
//   number(n)                                for a sweepable kind, a typed number made fit (int rounds)

import type { JSX } from "preact";
import { Select } from "../ui/select.js";
import { NumberField, TextArea, TextField } from "../ui/fields.js";

// A pipeline's setting as /generate/params says it.
export type ParamField = { kind?: string; label: string; options?: ReadonlyArray<Choice> };
// What was typed or picked, before it is parsed.
type RawValue = string | number | boolean | null | undefined;

type ParamFieldProps = { field: ParamField; value: RawValue; onChange: (raw: string) => void };

export type ParamKind = {
  parse: (raw: RawValue) => unknown;
  number?: (typed: number) => number;
  Field: (props: ParamFieldProps) => JSX.Element;
};

const same = (raw: RawValue): RawValue => raw;
const parsed = (read: (raw: string) => number) => (raw: RawValue): number | undefined => {
  const value = read(raw as string);
  return Number.isNaN(value) ? undefined : value;
};
const numberField = (step: string) => ({ field, value, onChange }: ParamFieldProps): JSX.Element =>
  <NumberField label={field.label} value={value as string | number | null | undefined} step={step} onInput={(event) => onChange(event.currentTarget.value)} />;

export const PARAM_KINDS: Record<string, ParamKind> = {
  int: { parse: parsed((raw) => parseInt(raw, 10)), number: Math.round, Field: numberField("1") },
  float: { parse: parsed((raw) => parseFloat(raw)), number: (typed) => typed, Field: numberField("0.1") },
  bool: {
    parse: (raw) => raw === true || raw === "true",
    Field: ({ field, value, onChange }) => <Select label={field.label} value={String(value)}
      options={["true", "false"]} onChange={(event) => onChange(event.currentTarget.value)} />,
  },
  enum: {
    parse: same,
    Field: ({ field, value, onChange }) => <Select label={field.label} value={value} options={field.options ?? []}
      onChange={(event) => onChange(event.currentTarget.value)} />,
  },
  text: {
    parse: same,
    Field: ({ field, value, onChange }) => <label class="knob param-wide">{field.label}
      <TextArea bare label={field.label} value={value as string} onInput={(event) => onChange(event.currentTarget.value)} />
    </label>,
  },
  line: {
    parse: same,
    Field: ({ field, value, onChange }) => <TextField label={field.label} value={value as string}
      onInput={(event) => onChange(event.currentTarget.value)} />,
  },
};

// The record for a field (or a kind's name); a plain line when the kind is not known.
export function paramKind(field: ParamField | string | null | undefined): ParamKind {
  const kind = typeof field === "string" ? field : field && field.kind;
  return (kind && PARAM_KINDS[kind]) || PARAM_KINDS.line;
}

// Whether a sweep can step through a field's values.
export const sweepable = (field: ParamField | string | null | undefined): boolean => !!paramKind(field).number;

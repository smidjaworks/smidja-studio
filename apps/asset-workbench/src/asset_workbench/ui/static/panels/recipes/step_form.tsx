// The chosen step's form (recipes canvas, V2): its inputs drawn from the step's own schema with
// the shared fields, an input an earlier step fills shown as a chip, and the "stop for me after
// it" switch. While a run is shown the form is read-only and says what the step answered.

import type { JSX } from "preact";
import { NumberField, TextField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Switch } from "../../ui/toggles.js";
import { Chip } from "../../ui/chip.js";
import { t, tw } from "../../lib/i18n.js";
import { fieldsOf, isLink, stepLabel } from "./model.js";
import type { Field, StepDesc, StripStep } from "./model.js";

type Knobs = Record<string, unknown>;

type FieldRowProps = { field: Field; value: unknown; disabled: boolean; onChange: (value: unknown) => void };

// One input, by what its schema says it is.
function FieldRow({ field, value, disabled, onChange }: FieldRowProps): JSX.Element {
  const label = field.name.replace(/_/g, " ");
  const shown = value ?? field.fallback ?? "";
  if (field.type === "enum") {
    return <Select label={label} title={field.description} value={String(shown)} options={(field.options || []).map((option) => [option, tw(option)])}
      onChange={(event) => onChange((event.target as HTMLSelectElement).value)} disabled={disabled} />;
  }
  if (field.type === "boolean") {
    return <Switch label={label} title={field.description} checked={!!shown} onChange={(event) => onChange((event.target as HTMLInputElement).checked)} disabled={disabled} />;
  }
  if (field.type === "integer" || field.type === "number") {
    return <NumberField label={label} title={field.description} value={shown as number | string} min={field.min} max={field.max} step={field.type === "integer" ? 1 : undefined}
      onInput={(event) => onChange(Number((event.target as HTMLInputElement).value))} disabled={disabled} />;
  }
  return <TextField label={label} title={field.description} value={String(shown)} placeholder={field.description}
    onInput={(event) => onChange((event.target as HTMLInputElement).value)} disabled={disabled} />;
}

type StepFormProps = {
  step: StripStep;
  desc: StepDesc | undefined;
  knobs: Knobs;
  disabled: boolean;
  onKnob: (name: string, value: unknown) => void;
  onStop: (stop: boolean) => void;
};

export function StepForm({ step, desc, knobs, disabled, onKnob, onStop }: StepFormProps): JSX.Element {
  const links = Object.entries(step.args).filter(([, value]) => isLink(value));
  const fields = fieldsOf(desc, step.args);
  return (
    <div class="rc-form">
      <div class="rc-form-head">
        <span class="card-label">{stepLabel(desc, step.step)}</span>
        <span class="chip">{step.step}</span>
        <span class="hint grow">{desc ? t("gives {what}", { what: desc.gives }) : ""}</span>
        {!desc?.stops && <Switch label={t("stop for me after it")} checked={step.stop} onChange={(event) => onStop((event.target as HTMLInputElement).checked)} disabled={disabled} />}
      </div>
      <div class="rc-fields">
        {links.map(([name, value]) => (
          <Chip key={name} title={t("taken from an earlier step")}>{name.replace(/_/g, " ")} · {t("from step {id}", { id: [(value as { from: string | string[] }).from].flat().join(", ") })}</Chip>
        ))}
        {fields.map((field) => <FieldRow key={field.name} field={field} value={knobs[field.name] ?? step.args[field.name]} disabled={disabled} onChange={(value) => onKnob(field.name, value)} />)}
        {fields.length === 0 && links.length === 0 && <span class="hint">{t("this step has nothing to set")}</span>}
      </div>
      {desc?.stops && <span class="hint">{t("this step stops for you")}</span>}
    </div>
  );
}

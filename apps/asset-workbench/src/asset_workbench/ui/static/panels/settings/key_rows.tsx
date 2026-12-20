// The keys and the behaviour sections' rows (settings.tsx). Keys: every place's actions, each key a
// button that takes a new one (ui/key_capture.tsx). Behaviour: each place's knobs, the control its
// kind implies (behaviour canvas 2026-10-27, B1). A search draws the same rows with a crumb.

import type { JSX } from "preact";
import { Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField } from "../../ui/fields.js";
import { SettingRow } from "../../ui/setting_row.js";
import { IconUndo } from "../../ui/icons.js";
import { KeyCapture } from "../../ui/key_capture.js";
import { conflictsOf, keysText, setBinding } from "../../lib/keymap.js";
import type { Binding } from "../../lib/keymap.js";
import { setKnob } from "../../lib/knobs.js";
import type { KnobState } from "../../lib/knobs.js";
import { t, tw } from "../../lib/i18n.js";
import type { KeyScope, KnobScope } from "./sections.js";

type KeyRowProps = { scope: KeyScope; scopes: KeyScope[]; id: string; binding: Binding; crumb?: string | null };

// What else a key does: "<keys> is also “<what>” (<place>)", for each clash.
function clashText(scope: KeyScope, scopes: KeyScope[], id: string): string | null {
  const scopeName = (scopeId: string): string => tw(scopes.find((each) => each.id === scopeId)?.name || scopeId);
  const clash = conflictsOf(scope.id, id);
  return clash.length ? clash.map((each) => t("{keys} is also “{what}” ({scope})", { keys: keysText(each.keys), what: tw(each.label), scope: scopeName(each.scope) })).join(" · ") : null;
}

export function KeyRow({ scope, scopes, id, binding, crumb = null }: KeyRowProps): JSX.Element {
  const label = tw(binding.label);
  const forLabel = t("the key for {what}", { what: label });
  const back = t("back to {keys}", { keys: keysText(binding.defaults) });
  const handleChange = (index: number, chord: string | null): void => {
    const next = binding.keys.slice();
    if (chord === null) next.splice(index, 1); else next[index] = chord;
    setBinding(scope.id, id, next);
  };
  return (
    <SettingRow label={label} crumb={crumb}
      hint={binding.when ? tw(binding.when) : binding.fixed ? t("fixed") : null} warn={clashText(scope, scopes, id)}>
      <span class="set-keys">
        {binding.keys.map((chord, index) => <KeyCapture key={index} value={chord} fixed={!!binding.fixed} label={forLabel} onChange={(next) => handleChange(index, next)} />)}
        {!binding.keys.length && <KeyCapture value={null} label={forLabel} onChange={(next) => setBinding(scope.id, id, next ? [next] : [])} />}
        {binding.changed && <button type="button" class="icon-btn" title={back}
          aria-label={back} onClick={() => setBinding(scope.id, id, null)}><IconUndo size="sm" /></button>}
      </span>
    </SettingRow>
  );
}

// A knob's value in words, for its "back to …".
function knobText(knob: KnobState, value: unknown): string {
  if (knob.kind === "size") { const [width, height] = value as [number, number]; return `${width}×${height}`; } // a size is a pair
  if (knob.kind === "switch") return value ? t("on") : t("off");
  if (knob.kind === "choice") return tw(String((knob.options ?? []).find(([option]) => option === value)?.[1] ?? value));
  return `${value}${knob.unit ? " " + knob.unit : ""}`;
}

type KnobNumberProps = { knob: KnobState; label: string; value: number; unit?: string; onValue: (value: number) => void };

// One number of a knob, passed up only when it is one.
function KnobNumber({ knob, label, value, unit = knob.unit, onValue }: KnobNumberProps): JSX.Element {
  return (
    <span class="set-knob">
      <NumberField label={label} hideLabel value={value} min={knob.min} max={knob.max} step={knob.step} unit={unit}
        onInput={(e) => { const typed = Number(e.currentTarget.value); if (Number.isFinite(typed) && e.currentTarget.value.trim() !== "") onValue(typed); }} />
    </span>
  );
}

type KnobControlProps = { knob: KnobState; label: string; onSet: (value: unknown) => void };

function KnobControl({ knob, label, onSet }: KnobControlProps): JSX.Element {
  const options = (knob.options ?? []).map(([value, name]) => [value, tw(name)] as [string, string]); // a choice's values are strings
  if (knob.kind === "switch") return <Switch ariaLabel={label} checked={!!knob.value} onChange={(e) => onSet((e.currentTarget as HTMLInputElement).checked)} />; // a switch is a check box
  if (knob.kind === "choice") {
    return options.length <= 4
      ? <Segmented label={label} value={knob.value} options={options} onChange={onSet} />
      : <SelectBox label={label} value={knob.value as string} options={options} onChange={(e) => onSet(e.currentTarget.value)} />; // as its options
  }
  if (knob.kind === "size") {
    const [width, height] = knob.value as [number, number]; // a size is a pair
    return (
      <>
        <KnobNumber knob={knob} label={t("{what}: width", { what: label })} value={width} unit="×" onValue={(typed) => onSet([typed, height])} />
        <KnobNumber knob={knob} label={t("{what}: height", { what: label })} value={height} onValue={(typed) => onSet([width, typed])} />
      </>
    );
  }
  return <KnobNumber knob={knob} label={label} value={knob.value as number} onValue={onSet} />; // a number knob holds a number
}

type KnobRowProps = { scope: KnobScope; id: string; knob: KnobState; crumb?: string | null };

export function KnobRow({ scope, id, knob, crumb = null }: KnobRowProps): JSX.Element {
  const label = tw(knob.label);
  const handleSet = (value: unknown): void => setKnob(scope.id, id, value);
  const back = t("back to {value}", { value: knobText(knob, knob.default) });
  return (
    <SettingRow label={label} hint={knob.hint ? tw(knob.hint) : null} crumb={crumb}>
      <KnobControl knob={knob} label={label} onSet={handleSet} />
      {knob.changed && <button type="button" class="icon-btn" title={back}
        aria-label={back} onClick={() => handleSet(null)}><IconUndo size="sm" /></button>}
    </SettingRow>
  );
}

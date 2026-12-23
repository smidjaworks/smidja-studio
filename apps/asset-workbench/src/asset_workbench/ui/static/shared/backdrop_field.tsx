// The background colour's control (canvas *Background colour control* 2026-12-23): the colour as a
// swatch that opens the colour picker, beside the list of names. The one control wherever a render
// is asked for, and in settings. `BackdropPicker` is the control alone; `BackdropField` adds what
// overrides it: a prompt that names its own background. shared/backdrop.ts holds what it is.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { ColorBox } from "../ui/color_box.js";
import { SelectBox } from "../ui/select.js";
import { t } from "../lib/i18n.js";
import { NAMED_BACKDROPS, NO_BACKDROP, backdropHex, backdropName, namesBackdrop } from "./backdrop.js";
import type { BackdropChoice } from "./backdrop.js";

// The list's last row, which opens the colour picker; never a value.
const ANOTHER = "another";
// Where the picker starts when no colour is asked yet.
const FIRST_OWN = "#ff00ff";

const Swatch = ({ hex }: { hex: string }): JSX.Element => <span class="ctx-swatch small" style={{ background: hex }}></span>;

// The rows: the named colours, the ones in use that have no name, asking nothing, a colour of one's own.
function rowsOf(value: string, setting: string | undefined, none: string): Choice[] {
  const own = [value, setting ?? ""].filter((one, at, all) => one.startsWith("#") && all.indexOf(one) === at);
  const colours = [...NAMED_BACKDROPS, ...own].map((one) => ({
    value: one, label: backdropName(one), icon: <Swatch hex={backdropHex(one) ?? one} />, desc: one === setting ? t("your default") : "" }));
  return [...colours, { value: NO_BACKDROP, label: none, desc: setting === NO_BACKDROP ? t("your default") : "" },
    { value: ANOTHER, label: t("another colour…"), action: true }];
}

// `setting`: the default, marked in the list (left out in settings, which is where it is set).
// `none`: what asking nothing is called here.
type BackdropPickerProps = {
  label: string; value: string; onChange: (value: string) => void; none: string; setting?: string; disabled?: boolean;
};

export function BackdropPicker({ label, value, onChange, none, setting, disabled = false }: BackdropPickerProps): JSX.Element {
  const hex = backdropHex(value);
  const rootRef = useRef<HTMLSpanElement | null>(null);
  const [isOpening, setOpening] = useState(false);
  // "another colour…" opens the swatch's picker, once there is a swatch to open.
  useEffect(() => {
    if (!isOpening) return;
    setOpening(false);
    const swatch = rootRef.current?.querySelector<HTMLButtonElement>(".color-box");
    swatch?.focus();
    swatch?.click();
  }, [isOpening]);
  const pick = (next: string): void => {
    if (next !== ANOTHER) { onChange(next); return; }
    if (hex === null) onChange(FIRST_OWN);
    setOpening(true);
  };
  return (
    <span class="backdrop-picker" ref={rootRef}>
      {hex !== null && <ColorBox label={t("background colour")} value={hex} disabled={disabled}
        onInput={(event) => onChange(event.currentTarget.value)} />}
      <SelectBox label={label} value={value} options={rowsOf(value, setting, none)} disabled={disabled}
        onChange={(event) => pick(event.currentTarget.value)} />
    </span>
  );
}

// `prompts` are the words these renders send. Where every one names a background, the choice adds
// nothing, so the control is off and says so; where some do, it says how many.
type BackdropFieldProps = { backdrop: BackdropChoice; none: string; prompts: ReadonlyArray<string> };

export function BackdropField({ backdrop, none, prompts }: BackdropFieldProps): JSX.Element {
  const naming = prompts.filter(namesBackdrop).length;
  const isOverridden = naming > 0 && naming === prompts.length;
  return (
    <>
      <BackdropPicker label={t("background")} value={backdrop.value} onChange={backdrop.choose} none={none} setting={backdrop.setting}
        disabled={isOverridden} />
      {isOverridden && <span class="hint">{prompts.length > 1 ? t("the prompts name their own background, so this one is not added")
        : t("the prompt names its own background, so this one is not added")}</span>}
      {naming > 0 && !isOverridden && <span class="hint">{t("{n} of {count} prompts name their own background", { n: naming, count: prompts.length })}</span>}
    </>
  );
}

// A clip starts from its picture, so its background is the picture's: said, not chosen.
export function PictureBackdrop({ colour }: { colour: string | null }): JSX.Element {
  const label = t("the picture's own");
  return (
    <span class="backdrop-picker" title={t("a clip keeps the background of the picture it starts from")}>
      {colour && <ColorBox label={t("background colour")} value={colour} disabled onInput={() => {}} />}
      <SelectBox label={t("background")} value={NO_BACKDROP} options={[{ value: NO_BACKDROP, label }]} disabled onChange={() => {}} />
    </span>
  );
}

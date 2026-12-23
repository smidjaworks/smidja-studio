// The picker: a click takes the colour of the pixel as the frame shows it. The options bar
// offers the shades around the pointer, the commonest ten in the bar and every one in a tray.

import type { JSX } from "preact";
import { useRef, useState } from "../../../../vendor/hooks.module.js";
import { useAnchoredList } from "../../../../ui/anchored_list.js";
import type { ListStyle } from "../../../../ui/anchored_list.js";
import { IconChevronDown, IconChevronUp, IconPipette } from "../../../../ui/icons.js";
import { Swatch } from "./options.js";
import { Slider } from "../../../../ui/slider.js";
import { numberOf } from "../inputs.js";
import type { NearbyShades, Shade } from "../pixels.js";
import type { Tool, ToolOptionsProps } from "./types.js";
import { t, tn, w } from "../../../../lib/i18n.js";
import { hasLeft } from "../../../../lib/pointer.js";

const IN_BAR = 10;

type ShadeChipProps = { shade: Shade; under: string; colour: string; onPick: (hex: string) => void };

function ShadeChip({ shade, under, colour, onPick }: ShadeChipProps): JSX.Element {
  return (
    <button type="button" class={"shade-chip" + (shade.hex === under ? " under" : "") + (shade.hex === colour ? " on" : "")}
      style={{ background: shade.hex }} title={`${shade.hex} · ${shade.n} px`} aria-label={shade.hex}
      onClick={() => onPick(shade.hex)}></button>
  );
}

type ShadeTrayProps = {
  trayRef: { current: HTMLDivElement | null };
  style: ListStyle;
  shades: NearbyShades;
  colour: string;
  close: number;
  onPick: (hex: string) => void;
};

function ShadeTray({ trayRef, style, shades, colour, close, onPick }: ShadeTrayProps): JSX.Element {
  return (
    <div class="dd-list shade-tray" ref={trayRef} style={{ ...style, maxWidth: "640px" }} tabindex={-1} role="dialog"
      aria-label={t("nearby shades")}>
      <div class="shade-head">
        <b>{tn(shades.shades.length, "{n} shade within {close}% of {colour}", "{n} shades within {close}% of {colour}", { close, colour: shades.under.slice(1) })}</b>
        <span>{t("lightest first")}</span>
      </div>
      <div class="shade-grid">
        {shades.shades.map((s) => (
          <div class="shade-cell" key={s.hex}>
            <ShadeChip shade={s} under={shades.under} colour={colour} onPick={onPick} />
            <span class="shade-hex">{s.hex.slice(1)}</span>
          </div>
        ))}
      </div>
      <div class="shade-foot">{t("click a shade to take it · esc closes")}</div>
    </div>
  );
}

type ShadeRowProps = { shades: NearbyShades | null; colour: string; close: number; onTake: (hex: string) => void };

// The nearby shades: the commonest in the bar, the rest behind "+n more" in a tray.
function ShadeRow({ shades, colour, close, onTake }: ShadeRowProps): JSX.Element {
  const [isOpen, setOpen] = useState(false);
  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const moreRef = useRef<HTMLButtonElement | null>(null);
  const trayRef = useRef<HTMLDivElement | null>(null);
  const style = useAnchoredList(moreRef, trayRef, isOpen && !!shades);
  const found = shades ? shades.shades : [];
  const common = [...found].sort((a, b) => b.n - a.n).slice(0, IN_BAR);
  const more = found.length - common.length;
  const take = (hex: string) => { onTake(hex); setOpen(false); };
  const handleKeyDown = (e: KeyboardEvent) => { if (e.key === "Escape" && isOpen) { e.preventDefault(); e.stopPropagation(); setOpen(false); } };
  const handleFocusOut = (e: FocusEvent) => {
    if (isOpen && hasLeft(e, wrapRef.current)) setOpen(false); // what took the focus, if any
  };
  return (
    <span class="shade-row" ref={wrapRef} onKeyDown={handleKeyDown} onFocusOut={handleFocusOut}>
      <span class="option-label">{t("nearby")}</span>
      {shades
        ? <>
          {common.map((s) => <ShadeChip key={s.hex} shade={s} under={shades.under} colour={colour} onPick={take} />)}
          {more > 0 && (
            <button type="button" ref={moreRef} class={"shade-more" + (isOpen ? " open" : "")}
              aria-haspopup="dialog" aria-expanded={isOpen} onClick={() => setOpen(!isOpen)}>{t("+{n} more", { n: more })} {isOpen ? <IconChevronUp size="sm" /> : <IconChevronDown size="sm" />}</button>
          )}
        </>
        : <span class="option-hint">{t("point at a pixel to see the shades around it")}</span>}
      {isOpen && shades && <ShadeTray trayRef={trayRef} style={style} shades={shades} colour={colour} close={close} onPick={take} />}
    </span>
  );
}

function PickerOptions({ settings, setSettings, palette, shades, sample }: ToolOptionsProps): JSX.Element {
  return (
    <>
      <Swatch settings={settings} setSettings={setSettings} palette={palette} sample={sample} />
      <ShadeRow shades={shades} colour={settings.colour} close={settings.pickerClose} onTake={(colour) => setSettings({ colour })} />
      <span class="vsep"></span>
      <Slider layout="option" label={t("window")} min="3" max="31" step="2" value={settings.pickerWindow}
        onInput={(e: Event) => setSettings({ pickerWindow: numberOf(e) })} />
      <Slider layout="option" label={t("close")} min="1" max="30" unit="%" value={settings.pickerClose}
        onInput={(e: Event) => setSettings({ pickerClose: numberOf(e) })} />
    </>
  );
}

const picker: Tool = {
  id: "picker", label: w("picker"), Icon: IconPipette,
  hint: w("picker: click a pixel to take its colour"),
  cursor: "pixel",
  cursorSide: () => 1,
  Options: PickerOptions,
  down(ctx, event, p) {
    const at = ctx.view.colourAt(p);
    if (at && at.alpha) ctx.settings.set({ colour: at.hex });
  },
};

export default picker;

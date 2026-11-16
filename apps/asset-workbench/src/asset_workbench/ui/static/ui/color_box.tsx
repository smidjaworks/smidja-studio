// ---- ColorBox ---------------------------------------------------------------
//
// A colour, as a swatch that opens a picker under it: a saturation x value square, a slider
// with a number for each of H, S and V (or R, G and B), the hex, the colours of what is being
// edited, the last ones picked anywhere and the saved palettes kept for every game
// (lib/saved_palettes.ts). `value` is "#rrggbb"; `onInput` hears every move,
// in the event shape the other controls send. `palette` is called as the picker opens and
// returns the "#rrggbb" colours it offers under `paletteLabel` (none: the row is left out).
// `onSample`, from a page with pixels to pick from (edit), puts a pipette beside the hex. Pressed,
// it hands the page `{ preview(hex), take(hex), cancel() }` for the pointer moving over a pixel,
// clicking one or giving up; the picker stays open and shows the colour under the pointer. When
// the picker ends it itself (Esc, a press elsewhere, the pipette again, closing) the page hears
// `onSample(null)`. The colour arithmetic is ui/color_model.ts.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { IconPipette } from "./icons.js";
import { t } from "../lib/i18n.js";
import { changed, nextId, useAnchoredList } from "./anchored_list.js";
import type { ListStyle } from "./anchored_list.js";
import { TextField } from "./fields.js";
import { Segmented } from "./toggles.js";
import {
  hsvHex, hsvToward, keepRecent, loadRecents, parseHex, rgbToHsv, slidersFor, toHex,
} from "./color_model.js";
import type { Hsv, Rgb, SliderMode } from "./color_model.js";
import { ColorChips, ColorPalettes, ColorSliderRow, ColorSquare } from "./color_parts.js";
import { heldPalettes, loadPalettes } from "../lib/saved_palettes.js";
import type { SavedPalette } from "../lib/saved_palettes.js";

export type Sampler = { preview: (colour: string) => void; take: (colour: string) => void; cancel: () => void };
type OnSample = (sampler: Sampler | null) => void;

// The picker's colour as HSV (so a grey keeps its hue), the hex as typed, and the ways to move it.
function useColour(value: string | null | undefined, onInput: InputHandler) {
  const [hsv, setHsv] = useState<Hsv>(() => rgbToHsv(parseHex(value) || { r: 0, g: 0, b: 0 }));
  const [hexText, setHexText] = useState(String(value ?? ""));
  const hex = hsvHex(hsv);
  const current = String(value ?? "").toLowerCase();
  // A colour set from outside (the picker tool, undo) moves the picker.
  useEffect(() => {
    const outside = parseHex(value);
    if (!outside || current === hex) return;
    setHsv((was) => hsvToward(outside, was));
    setHexText(String(value));
  }, [value]);
  // Shown without being sent: the pipette's preview, a colour put back.
  const show = (next: Hsv) => { setHsv(next); setHexText(hsvHex(next)); };
  const showRgb = (rgb: Rgb) => { setHsv((was) => hsvToward(rgb, was)); setHexText(toHex(rgb)); };
  const set = (change: Partial<Hsv>) => {
    const next = { ...hsv, ...change };
    show(next);
    if (hsvHex(next) !== current) onInput(changed(hsvHex(next)));
  };
  const take = (colour: string) => {
    const rgb = parseHex(colour);
    if (rgb) set(hsvToward(rgb, hsv));
  };
  const typeHex = (text: string) => {
    setHexText(text);
    const rgb = parseHex(text);
    if (!rgb) return;
    setHsv(hsvToward(rgb, hsv));
    if (toHex(rgb) !== current) onInput(changed(toHex(rgb)));
  };
  return { hsv, hex, hexText, setHexText, current, show, showRgb, set, take, typeHex };
}

type Colour = ReturnType<typeof useColour>;
// What the sampler's calls read when they come, later, from the page: not a render's values.
type SamplerLatest = { current: string; onInput: InputHandler; onSample: OnSample | null; isSampling: boolean };

// What the pipette hands the page: each call does nothing once the pick is over.
function makeSampler(latest: RefObject<SamplerLatest>, colour: Colour, stop: () => void, giveUp: () => void, popRef: RefObject<HTMLElement | null>): Sampler {
  const pickedRgb = (picked: string) => (latest.current.isSampling ? parseHex(picked) : null);
  return {
    preview: (picked) => {
      const rgb = pickedRgb(picked);
      if (rgb) colour.showRgb(rgb);
    },
    take: (picked) => {
      const rgb = pickedRgb(picked);
      if (!rgb) return;
      stop();
      colour.showRgb(rgb);
      if (toHex(rgb) !== latest.current.current) latest.current.onInput(changed(toHex(rgb)));
      if (popRef.current) popRef.current.focus();
    },
    cancel: () => { if (latest.current.isSampling) giveUp(); },
  };
}

// The pipette: armed, the page's sampler moves the picker; the colour as it was when armed is put
// back if the pick is given up (Esc, a press elsewhere, the pipette again, closing).
function useSampling(colour: Colour, onInput: InputHandler, onSample: OnSample | null, refs: { wrapRef: RefObject<HTMLElement | null>; popRef: RefObject<HTMLElement | null> }) {
  const [isSampling, setSampling] = useState(false);
  const latest = useRef<SamplerLatest>({ current: colour.current, onInput, onSample, isSampling });
  latest.current = { current: colour.current, onInput, onSample, isSampling };
  const before = useRef<Hsv | null>(null);
  const stop = (back: Hsv | null, isTold: boolean) => {
    setSampling(false);
    latest.current.isSampling = false;
    if (back) colour.show(back);
    if (isTold && latest.current.onSample) latest.current.onSample(null);
  };
  const giveUp = () => stop(before.current, true);
  const arm = () => {
    if (isSampling) return giveUp();
    if (!onSample) return;
    const back = colour.hsv;
    before.current = back;
    setSampling(true);
    latest.current.isSampling = true;
    onSample(makeSampler(latest, colour, () => stop(null, false), () => stop(back, false), refs.popRef));
  };
  // A press anywhere the page did not take as the pick gives it up. On the way back up, so the
  // page's own handler (which takes the pixel) has run first.
  useEffect(() => {
    if (!isSampling) return undefined;
    const away = (event: PointerEvent) => {
      if (latest.current.isSampling && !(refs.wrapRef.current && refs.wrapRef.current.contains(event.target as Node | null))) giveUp();
    };
    window.addEventListener("pointerdown", away);
    return () => window.removeEventListener("pointerdown", away);
  }, [isSampling]);
  useEffect(() => () => { if (latest.current.isSampling && latest.current.onSample) latest.current.onSample(null); }, []);
  return { isSampling, arm, giveUp, isLive: () => latest.current.isSampling };
}

type Sampling = ReturnType<typeof useSampling>;

type ColorHexRowProps = { colour: Colour; sampling: Sampling | null; mode: SliderMode; onMode: (mode: SliderMode) => void };

// The hex as typed, the pipette (when the page has pixels to pick from) and HSV or RGB sliders.
function ColorHexRow({ colour, sampling, mode, onMode }: ColorHexRowProps): JSX.Element {
  const isSampling = !!sampling && sampling.isSampling;
  return (
    <div class="color-hex">
      <TextField label={t("hex")} value={colour.hexText} onInput={(event) => colour.typeHex(event.currentTarget.value)} />
      {sampling && (
        <button type="button" class={"icon-btn color-sample" + (isSampling ? " on" : "")} aria-pressed={isSampling}
          title={isSampling ? t("click a pixel to take its colour · esc puts the colour back") : t("pick the colour from the frame")}
          aria-label={t("pick from the frame")} onClick={sampling.arm}><IconPipette size="md" /></button>
      )}
      <Segmented label={t("sliders")} value={mode} options={[["hsv", "HSV"], ["rgb", "RGB"]]} onChange={onMode} />
    </div>
  );
}

type ColorPopProps = {
  id: string;
  popRef: RefObject<HTMLDivElement | null>;
  style: ListStyle;
  label: string;
  colour: Colour;
  sampling: Sampling | null;
  palette: string[];
  paletteLabel: string;
  recents: string[];
  saved: SavedPalette[];
  mode: SliderMode;
  onMode: (mode: SliderMode) => void;
};

// The open picker: the square and the palette beside it, the sliders, the hex row, the recent
// colours, the saved palettes.
function ColorPop({ id, popRef, style, label, colour, sampling, palette, paletteLabel, recents, saved, mode, onMode }: ColorPopProps): JSX.Element {
  return (
    <div class="dd-list color-pop" ref={popRef} id={id} style={style} tabindex={-1} role="dialog" aria-label={label}>
      <div class="color-top">
        <ColorSquare hsv={colour.hsv} onChange={colour.set} />
        {palette.length > 0 && (
          <div class="color-side">
            <span class="color-caption">{paletteLabel}</span>
            <ColorChips colours={palette} onPick={colour.take} />
          </div>
        )}
      </div>
      {slidersFor(mode, colour.hsv, colour.set).map((slider) => <ColorSliderRow key={slider.short} slider={slider} />)}
      <ColorHexRow colour={colour} sampling={sampling} mode={mode} onMode={onMode} />
      {sampling && sampling.isSampling && <span class="color-caption color-sampling">{t("picking: click a pixel · esc puts it back")}</span>}
      {recents.length > 0 && <span class="color-caption">{t("recent")}</span>}
      {recents.length > 0 && <ColorChips colours={recents} onPick={colour.take} />}
      {saved.length > 0 && <ColorPalettes palettes={saved} onPick={colour.take} />}
    </div>
  );
}

// Opening reads the palette, the recent colours and the saved palettes (as held at once, then as
// the server has them); closing gives up a pick, settles the hex as typed, and keeps the colour
// among the recent ones when it changed.
function usePickerOpen(colour: Colour, sampling: Sampling, palette: (() => string[]) | null, boxRef: RefObject<HTMLElement | null>) {
  const [isOpen, setOpen] = useState(false);
  const [recents, setRecents] = useState<string[]>([]);
  const [colours, setColours] = useState<string[]>([]);
  const [saved, setSaved] = useState<SavedPalette[]>([]);
  const opened = useRef(colour.current);
  const show = () => {
    opened.current = colour.current;
    setRecents(loadRecents());
    setColours(palette ? palette() : []);
    setSaved(heldPalettes());
    loadPalettes().then(setSaved);
    setOpen(true);
  };
  const close = (refocus: boolean) => {
    if (sampling.isLive()) sampling.giveUp();
    setOpen(false);
    colour.setHexText(colour.hex);
    if (colour.hex !== opened.current) keepRecent(colour.hex);
    if (refocus && boxRef.current) boxRef.current.focus();
  };
  return { isOpen, recents, colours, saved, show, close };
}

type ColorBoxProps = {
  value: string | null | undefined;
  onInput: InputHandler;
  label?: string;
  palette?: (() => string[]) | null;
  paletteLabel?: string;
  disabled?: boolean;
  onSample?: OnSample | null;
};

export function ColorBox({ value, onInput, label = t("colour"), palette = null, paletteLabel = t("in this frame"), disabled, onSample = null }: ColorBoxProps): JSX.Element {
  const [id] = useState(() => nextId("color-pop"));
  const [mode, setMode] = useState<SliderMode>("hsv");
  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const boxRef = useRef<HTMLButtonElement | null>(null);
  const popRef = useRef<HTMLDivElement | null>(null);
  const colour = useColour(value, onInput);
  const sampling = useSampling(colour, onInput, onSample, { wrapRef, popRef });
  const picker = usePickerOpen(colour, sampling, palette, boxRef);
  const style = useAnchoredList(boxRef, popRef, picker.isOpen);
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !picker.isOpen) return;
    event.preventDefault();
    event.stopPropagation();
    if (sampling.isSampling) sampling.giveUp();
    else picker.close(true);
  };
  const handleFocusOut = (event: FocusEvent) => {
    if (picker.isOpen && !sampling.isSampling && !(wrapRef.current && wrapRef.current.contains(event.relatedTarget as Node | null))) picker.close(false);
  };
  return (
    <span class="color-field" ref={wrapRef} onKeyDown={handleKeyDown} onFocusOut={handleFocusOut}>
      <button type="button" ref={boxRef} class={"color-box" + (picker.isOpen ? " open" : "")} style={{ background: value ?? undefined }}
        disabled={disabled} title={value ?? undefined} aria-label={`${label} ${value}`}
        aria-haspopup="dialog" aria-expanded={picker.isOpen} aria-controls={id}
        onClick={() => (picker.isOpen ? picker.close(false) : picker.show())}></button>
      {picker.isOpen && (
        <ColorPop id={id} popRef={popRef} style={style} label={label} colour={colour} sampling={onSample ? sampling : null}
          palette={picker.colours} paletteLabel={paletteLabel} recents={picker.recents} saved={picker.saved}
          mode={mode} onMode={setMode} />
      )}
    </span>
  );
}

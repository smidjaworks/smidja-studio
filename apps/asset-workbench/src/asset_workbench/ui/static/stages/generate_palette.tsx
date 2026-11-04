// "palette", a fold of the render step (canvas D3 A2). A palette is a list of colours that
// can go three places: in the words of every prompt, as a strip of swatches in the pipeline's own
// "palette" source picture, and as the colours every finished picture is snapped to. It is off until
// switched on, and while off it changes nothing about a render and shows nothing else.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Check, Switch } from "../ui/toggles.js";
import { ColorBox } from "../ui/color_box.js";
import { IconPlus, IconX } from "../ui/icons.js";
import { ImagePicker } from "../shared/imagepicker.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";

// The palette as the step holds it: whether it is on, its colours, and where they go.
export type Palette = { on: boolean; colors: string[]; prompt: boolean; picture: boolean; snap: boolean };

export const MAX_COLOURS = 16;
export const PALETTE_OFF: Palette = { on: false, colors: [], prompt: true, picture: false, snap: false };
const HEX = /^#[0-9a-f]{6}$/i;

export const validPalette = (value: unknown): value is Palette => {
  // narrowed field by field below; a stored palette is whatever a pref held
  const palette = value as Partial<Palette> | null;
  return !!palette && typeof palette === "object" && typeof palette.on === "boolean" && Array.isArray(palette.colors) &&
    palette.colors.length <= MAX_COLOURS && palette.colors.every((colour) => typeof colour === "string" && HEX.test(colour));
};

// A pipeline's source picture titled "palette" is the strip's place, not one to choose a picture for.
export const isPaletteSlot = (source: { label?: string | null }): boolean => /palette/i.test(source.label || "");

// What the render asks of the server: nothing while the palette is off or empty.
export function paletteBody(palette: Palette, hasSlot: boolean): Schema<"PaletteUse"> | null {
  if (!palette.on || palette.colors.length === 0) return null;
  return { colors: palette.colors, prompt: palette.prompt, picture: palette.picture && hasSlot, snap: palette.snap };
}

// Why a render cannot start for the palette, or null: a pipeline with a palette slot needs the strip.
export function paletteBlocker(palette: Palette, hasSlot: boolean): string | null {
  if (!hasSlot) return null;
  if (!palette.on || palette.colors.length === 0) return "this pipeline has a palette picture slot: turn the palette on and add colours";
  if (!palette.picture) return "this pipeline has a palette picture slot: turn on 'send it as a picture'";
  return null;
}

// The palette fold's one line: "off", or how many colours and where they go. `changed` is whether
// a render comes out any different for it.
export function paletteSummary(palette: Palette, hasSlot: boolean): { summary: string; changed: boolean } {
  if (!palette.on) return { summary: "off", changed: false };
  if (palette.colors.length === 0) return { summary: "on · no colours yet", changed: false };
  const where = [palette.prompt && "in the prompt", palette.picture && hasSlot && "as a picture", palette.snap && "snapped"].filter(Boolean);
  return {
    summary: plural(palette.colors.length, "colour") + " · " + (where.length ? where.join(", ") : "going nowhere"),
    changed: where.length > 0,
  };
}

const NEW_COLOUR = "#808080";
const checkedOf = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

type ColoursProps = { value: Palette; hasPictures: boolean; onSet: (change: Partial<Palette>) => void; onChoose: () => void };

// The palette's colours, each with its remove, then add and "from an image".
function Colours({ value, hasPictures, onSet, onChoose }: ColoursProps): JSX.Element {
  const setColour = (at: number, hex: string) => onSet({ colors: value.colors.map((colour, i) => (i === at ? hex : colour)) });
  const addColour = () => onSet({ colors: [...value.colors, NEW_COLOUR].slice(0, MAX_COLOURS) });
  const removeColour = (at: number) => onSet({ colors: value.colors.filter((_, i) => i !== at) });
  return <div class="palette-colours">
    {value.colors.map((colour, i) => <span class="palette-colour" key={i}>
      <ColorBox label={`colour ${i + 1}`} value={colour} onInput={(event) => setColour(i, event.currentTarget.value)}
        palette={() => value.colors} paletteLabel="in this palette" />
      <button type="button" class="palette-x" aria-label={`remove colour ${i + 1}`} onClick={() => removeColour(i)}>
        <IconX size="xs" /></button>
    </span>)}
    <button type="button" class="palette-add" aria-label="add a colour" disabled={value.colors.length >= MAX_COLOURS}
      onClick={addColour}><IconPlus size="md" /></button>
    <span class="palette-tools">
      <button type="button" class="btn tonal small" disabled={!hasPictures}
        title={!hasPictures ? "no pictures in this project yet" : "take the colours from a picture"}
        onClick={onChoose}>from an image</button>
      {value.colors.length > 0 && <span class="hint">{plural(value.colors.length, "colour")}</span>}
    </span>
  </div>;
}

type WhereProps = { value: Palette; hasSlot: boolean; onSet: (change: Partial<Palette>) => void };

// Where the colours go: the prompt, the palette picture, the snap.
function Where({ value, hasSlot, onSet }: WhereProps): JSX.Element {
  return <div class="palette-how">
    <Check label="write it into the prompt" checked={value.prompt}
      onChange={(event) => onSet({ prompt: checkedOf(event) })} />
    <Check label={<>send it as a picture{!hasSlot ? <> <span class="hint">(this pipeline has no picture titled “palette”)</span></> : ""}</>}
      checked={value.picture && hasSlot} disabled={!hasSlot}
      onChange={(event) => onSet({ picture: checkedOf(event) })} />
    <Check label="snap the results to the palette" checked={value.snap}
      title="every pixel moves to its nearest palette colour; the render as it was is kept beside it"
      onChange={(event) => onSet({ snap: checkedOf(event) })} />
  </div>;
}

type PalettePanelProps = {
  value: Palette;
  onChange: (value: Palette) => void;
  hasSlot: boolean;
  pictures: ReadonlyArray<Schema<"Render">>;
};

// The palette fold's body: its switch, and while on its colours and where they go.
export function PalettePanel({ value, onChange, hasSlot, pictures }: PalettePanelProps): JSX.Element {
  const showBanner = useBanner();
  const [isChoosing, setChoosing] = useState(false);
  const set = (change: Partial<Palette>) => onChange({ ...value, ...change });
  const handleFromImage = (id: string) => {
    setChoosing(false);
    api.generate.paletteFrom(id, 5)
      .then((answer) => set({ on: true, colors: answer.colors }))
      .catch((error) => showBanner.error(error));
  };

  return <div class="palette-panel" role="group" aria-label="palette">
    <div class="palette-switch">
      <Switch label="use a palette" checked={value.on} onChange={(event) => set({ on: checkedOf(event) })} />
      <span class="hint">{value.on ? "its colours go where you choose below" : "off: renders ignore it completely"}</span>
    </div>
    {value.on && <>
      <Colours value={value} hasPictures={pictures.length > 0} onSet={set} onChoose={() => setChoosing(true)} />
      <Where value={value} hasSlot={hasSlot} onSet={set} />
    </>}
    {isChoosing && <ImagePicker images={pictures} title="take the colours from" current={null}
      onPick={handleFromImage} onClose={() => setChoosing(false)} />}
  </div>;
}

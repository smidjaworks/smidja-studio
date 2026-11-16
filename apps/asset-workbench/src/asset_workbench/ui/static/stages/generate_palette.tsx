// "palette", a fold of the render step (canvas D3 A2). A palette is a list of colours that
// can go three places: in the words of every prompt, as a strip of swatches in the pipeline's own
// "palette" source picture, and as the colours every finished picture is snapped to. It is off until
// switched on, and while off it changes nothing about a render and shows nothing else. Its
// "saved palettes" menu (canvas 2026-11-16, LA) fills the colours from a palette kept for every
// game, saves the colours shown as one, or imports an extract-palette file.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Check, Segmented, Switch } from "../ui/toggles.js";
import { ColorBox } from "../ui/color_box.js";
import { IconPlus, IconX } from "../ui/icons.js";
import { MenuButton } from "../ui/menus.js";
import { HelpTip } from "../ui/help_tip.js";
import type { GuidePlace } from "../lib/guide_link.js";
import { ImagePicker } from "../shared/imagepicker.js";
import { SavePaletteDialog, usePaletteImport } from "../shared/saved_palettes.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { hexesOf, useSavedPalettes } from "../lib/saved_palettes.js";
import type { SavedPalette } from "../lib/saved_palettes.js";
import { t, tn } from "../lib/i18n.js";

// How "from an image" reads a picture: keep its small bright colours (eyes, a gem) among the
// few, or fold them into their neighbours for the colours that cover it best.
export type Accents = "keep" | "fold";

// The palette as the step holds it: whether it is on, its colours, where they go, and how
// "from an image" reads a picture (absent in a palette kept before it was asked: keep).
export type Palette = { on: boolean; colors: string[]; prompt: boolean; picture: boolean; snap: boolean; accents?: Accents };

export const MAX_COLOURS = 16;
export const PALETTE_OFF: Palette = { on: false, colors: [], prompt: true, picture: false, snap: false, accents: "keep" };
const HEX = /^#[0-9a-f]{6}$/i;

export const validPalette = (value: unknown): value is Palette => {
  // narrowed field by field below; a stored palette is whatever a pref held
  const palette = value as Partial<Palette> | null;
  return !!palette && typeof palette === "object" && typeof palette.on === "boolean" && Array.isArray(palette.colors) &&
    palette.colors.length <= MAX_COLOURS && palette.colors.every((colour) => typeof colour === "string" && HEX.test(colour)) &&
    (palette.accents === undefined || palette.accents === "keep" || palette.accents === "fold");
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
  if (!palette.on || palette.colors.length === 0) return t("this pipeline has a palette picture slot: turn the palette on and add colours");
  if (!palette.picture) return t("this pipeline has a palette picture slot: turn on 'send it as a picture'");
  return null;
}

// The palette fold's one line: "off", or how many colours and where they go. `changed` is whether
// a render comes out any different for it.
export function paletteSummary(palette: Palette, hasSlot: boolean): { summary: string; changed: boolean } {
  if (!palette.on) return { summary: t("off"), changed: false };
  if (palette.colors.length === 0) return { summary: t("on · no colours yet"), changed: false };
  const where = [palette.prompt && t("in the prompt"), palette.picture && hasSlot && t("as a picture"), palette.snap && t("snapped")].filter(Boolean);
  return {
    summary: tn(palette.colors.length, "{n} colour", "{n} colours") + " · " + (where.length ? where.join(", ") : t("going nowhere")),
    changed: where.length > 0,
  };
}

const NEW_COLOUR = "#808080";
const checkedOf = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

type ColoursProps = { value: Palette; hasPictures: boolean; onSet: (change: Partial<Palette>) => void; onChoose: () => void };

// "from an image" and how it reads the picture, beside the colours.
function FromImage({ value, hasPictures, onSet, onChoose }: ColoursProps): JSX.Element {
  return <span class="palette-tools">
    <button type="button" class="btn tonal small" disabled={!hasPictures}
      title={!hasPictures ? t("no pictures in this game yet") : t("take the colours from a picture")}
      onClick={onChoose}>{t("from an image")}</button>
    <Segmented label={t("small bright colours")} value={value.accents ?? "keep"} onChange={(accents: Accents) => onSet({ accents })}
      options={[
        { value: "keep", label: t("keep accents"), title: t("read more colours and keep the most important: eyes or a gem stay a colour of their own") },
        { value: "fold", label: t("fold them"), title: t("the colours that cover the picture best; small bright ones melt into their neighbours") },
      ]} />
    {value.colors.length > 0 && <span class="hint">{tn(value.colors.length, "{n} colour", "{n} colours")}</span>}
  </span>;
}

// The palette's colours, each with its remove, then add and "from an image".
function Colours({ value, hasPictures, onSet, onChoose }: ColoursProps): JSX.Element {
  const setColour = (at: number, hex: string) => onSet({ colors: value.colors.map((colour, i) => (i === at ? hex : colour)) });
  const addColour = () => onSet({ colors: [...value.colors, NEW_COLOUR].slice(0, MAX_COLOURS) });
  const removeColour = (at: number) => onSet({ colors: value.colors.filter((_, i) => i !== at) });
  return <div class="palette-colours">
    {value.colors.map((colour, i) => <span class="palette-colour" key={i}>
      <ColorBox label={t("colour {n}", { n: i + 1 })} value={colour} onInput={(event) => setColour(i, event.currentTarget.value)}
        palette={() => value.colors} paletteLabel={t("in this palette")} />
      <button type="button" class="palette-x" aria-label={t("remove colour {n}", { n: i + 1 })} onClick={() => removeColour(i)}>
        <IconX size="xs" /></button>
    </span>)}
    <button type="button" class="palette-add" aria-label={t("add a colour")} disabled={value.colors.length >= MAX_COLOURS}
      onClick={addColour}><IconPlus size="md" /></button>
    <FromImage value={value} hasPictures={hasPictures} onSet={onSet} onChoose={onChoose} />
    <SavedPalettesMenu value={value} onSet={onSet} />
  </div>;
}

// The menu's rows: each saved palette, then save and import.
function savedRows(palettes: SavedPalette[], hasColours: boolean): MenuItem[] {
  return [
    ...palettes.map((palette) => ({ id: "use:" + palette.id, label: palette.name, desc: tn(palette.colours.length, "{n} colour", "{n} colours") })),
    ...(palettes.length ? ["divider" as const] : []),
    { id: "save", label: t("save these colours…"), disabled: !hasColours },
    { id: "import", label: t("import palette…"), desc: t("a .json extract-palette wrote") },
  ];
}

type SavedMenuProps = { value: Palette; onSet: (change: Partial<Palette>) => void };

// "saved palettes": one picked fills the colours (the first sixteen), the colours shown are saved
// as one, or an extract-palette file is imported and used.
function SavedPalettesMenu({ value, onSet }: SavedMenuProps): JSX.Element {
  const showBanner = useBanner();
  const palettes = useSavedPalettes();
  const [isSaving, setSaving] = useState(false);
  const use = (palette: SavedPalette) => {
    onSet({ on: true, colors: hexesOf(palette).slice(0, MAX_COLOURS) });
    if (palette.colours.length > MAX_COLOURS) showBanner(t("took the first {n} of {name}'s colours; a palette here holds {n}", { n: MAX_COLOURS, name: palette.name }));
  };
  const importing = usePaletteImport(use);
  const pick = (id: string) => {
    const palette = palettes.find((each) => "use:" + each.id === id);
    if (palette) use(palette);
    else if (id === "save") setSaving(true);
    else if (id === "import") importing.choose();
  };
  return <>
    <MenuButton label={t("saved palettes")} caret title={t("palettes kept for every game")}
      items={savedRows(palettes, value.colors.length > 0)} onPick={pick} />
    {importing.input}
    {isSaving && <SavePaletteDialog colours={value.colors.map((hex) => ({ hex }))} madeFrom="generate"
      onClose={() => setSaving(false)} />}
  </>;
}

type WhereProps = { value: Palette; hasSlot: boolean; onSet: (change: Partial<Palette>) => void };

// Each place's help: what it does, and its section of the guide (canvas 2026-11-16, TA).
const guideAt = (anchor: string): GuidePlace => ({ page: "app-generate", anchor });

const PromptHelp = (): JSX.Element => <HelpTip title={t("write it into the prompt")} guide={guideAt("write-it-into-the-prompt")}>
  {t("Adds the colours to the end of every prompt as words. It works with every pipeline; a model may follow it loosely.")}
</HelpTip>;

const PictureHelp = ({ hasSlot }: { hasSlot: boolean }): JSX.Element => <HelpTip title={t("send it as a picture")} guide={guideAt("send-it-as-a-picture")}
  note={hasSlot ? null : t("This pipeline has none: choose another, or write it into the prompt.")}>
  {t("Sends a strip of the colours as the picture the pipeline reads. Only a pipeline with a source picture titled “palette” takes it.")}
</HelpTip>;

const SnapHelp = (): JSX.Element => <HelpTip title={t("snap the results to the palette")} guide={guideAt("snap-the-results-to-the-palette")}>
  {t("After the render, every pixel moves to its nearest palette colour: exact colours, at the cost of smooth shading. The render as it was is kept beside it.")}
</HelpTip>;

// Where the colours go: the prompt, the palette picture, the snap, each with its "?".
function Where({ value, hasSlot, onSet }: WhereProps): JSX.Element {
  return <div class="palette-how">
    <Check label={t("write it into the prompt")} checked={value.prompt} help={<PromptHelp />}
      onChange={(event) => onSet({ prompt: checkedOf(event) })} />
    <Check label={<>{t("send it as a picture")}{!hasSlot ? <> <span class="hint">{t("(this pipeline has no picture titled “palette”)")}</span></> : ""}</>}
      checked={value.picture && hasSlot} disabled={!hasSlot} help={<PictureHelp hasSlot={hasSlot} />}
      onChange={(event) => onSet({ picture: checkedOf(event) })} />
    <Check label={t("snap the results to the palette")} checked={value.snap} help={<SnapHelp />}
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
    api.generate.paletteFrom(id, 5, value.accents ?? "keep")
      .then((answer) => set({ on: true, colors: answer.colors }))
      .catch((error) => showBanner.error(error));
  };

  return <div class="palette-panel" role="group" aria-label={t("palette")}>
    <div class="palette-switch">
      <Switch label={t("use a palette")} checked={value.on} onChange={(event) => set({ on: checkedOf(event) })} />
      <span class="hint">{value.on ? t("its colours go where you choose below") : t("off: renders ignore it completely")}</span>
    </div>
    {value.on && <>
      <Colours value={value} hasPictures={pictures.length > 0} onSet={set} onChoose={() => setChoosing(true)} />
      <Where value={value} hasSlot={hasSlot} onSet={set} />
    </>}
    {isChoosing && <ImagePicker images={pictures} title={t("take the colours from")} current={null}
      onPick={handleFromImage} onClose={() => setChoosing(false)} />}
  </div>;
}

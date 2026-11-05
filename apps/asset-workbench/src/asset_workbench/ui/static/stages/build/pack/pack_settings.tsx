// The sheet page's settings, under its sets: pack-sprites' atlas knobs (layout, grid or packed,
// the cell sizes the frames suggest, spacing, background), pixel snap with what it found, the
// engines an export is written for, the frame data switch, and the line that says which
// animations the saved sheet carries and what a save adds.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { NumberField, TextField } from "../../../ui/fields.js";
import { Switch } from "../../../ui/toggles.js";
import { Select } from "../../../ui/select.js";
import { ENGINES, MINE } from "./pack_model.js";
import type { CellSize, PackKnobs, PixelSnap, SetKnob } from "./pack_model.js";
import { t, tn, tw } from "../../../lib/i18n.js";

type Value = { currentTarget: { value: string } };
type KnobsProps = { knobs: PackKnobs; set: SetKnob };

export function AtlasSettings({ knobs, set, sizes }: KnobsProps & { sizes: CellSize[] }): JSX.Element {
  const [typing, setTyping] = useState(false); // "a size of mine…" chosen, typed in its own field
  return (
    <>
      <div class="card-label">{t("atlas settings")}</div>
      <div class="fields">
        <Select label={t("layout")} title={t("uniform grid, or shelf-packed by size")}
          value={knobs.mode} options={[{ value: "grid", label: t("grid") }, { value: "packed", label: t("packed") }]}
          onChange={(e: Value) => set("mode", e.currentTarget.value)} />
        {knobs.mode === "grid"
          ? <GridFields knobs={knobs} set={set} sizes={sizes} typing={typing} onTyping={setTyping} />
          : <NumberField label={t("max width")}
              title={t("packed layout wraps at this width")} min="1"
              value={knobs.max_width}
              onInput={(e) => set("max_width", e.currentTarget.value)} />}
        <NumberField label={t("padding")} title={t("pixels of gap between sprites")}
          min="0" value={knobs.padding}
          onInput={(e) => set("padding", e.currentTarget.value)} />
        <NumberField label={t("margin")} title={t("pixels of border around the sheet")}
          min="0" value={knobs.margin}
          onInput={(e) => set("margin", e.currentTarget.value)} />
        <TextField label={t("background")}
          title={t("fill colour: none, #rrggbb[aa], a colour name, or r,g,b[,a]")}
          value={knobs.background}
          onInput={(e: Value) => set("background", e.currentTarget.value)} />
      </div>
      <div class="fields">
        {knobs.mode === "grid"
          ? <>
              <Switch label={t("power-of-two")} title={t("round the sheet up to a power of two")}
                checked={knobs.pot}
                onChange={(e) => set("pot", (e.currentTarget as HTMLInputElement).checked)} />
              <Switch label={t("square")} title={t("make the sheet square")}
                checked={knobs.square}
                onChange={(e) => set("square", (e.currentTarget as HTMLInputElement).checked)} />
            </>
          : null}
        <Switch label={t("trim")} title={t("crop transparent borders before packing")}
          checked={knobs.trim}
          onChange={(e) => set("trim", (e.currentTarget as HTMLInputElement).checked)} />
      </div>
    </>
  );
}

// A grid's columns, rows and cell: one of the sizes the frames suggest, or "a size of mine…",
// typed in its own field (`typing`).
type GridFieldsProps = KnobsProps & { sizes: CellSize[]; typing: boolean; onTyping: (typing: boolean) => void };

function GridFields({ knobs, set, sizes, typing, onTyping }: GridFieldsProps): JSX.Element {
  const choice = typing || (knobs.cell && !sizes.some((o) => o.value === knobs.cell)) ? MINE : knobs.cell;
  return (
    <>
      <NumberField label={t("columns")}
        title={t("grid columns; empty aims for a near-square sheet")}
        min="1" value={knobs.columns} placeholder={t("auto")}
        onInput={(e) => set("columns", e.currentTarget.value)} />
      <NumberField label={t("rows")} title={t("grid rows; empty derives it")}
        min="1" value={knobs.rows} placeholder={t("auto")}
        onInput={(e) => set("rows", e.currentTarget.value)} />
      <Select label={t("cell")} title={t("each cell's size; a frame sits in the middle of its cell")}
        value={choice}
        options={[...sizes, { value: MINE, label: t("a size of mine…"), detail: t("width × height, at least the frames' size") }]}
        onChange={(e: Value) => {
          const value = e.currentTarget.value;
          onTyping(value === MINE);
          if (value !== MINE) set("cell", value);
        }} />
      {choice === MINE && <TextField label={t("size")} title={t("the cell as WxH, at least the frames' size")}
        value={knobs.cell} placeholder="WxH"
        onInput={(e: Value) => set("cell", e.currentTarget.value)} />}
    </>
  );
}

// The numbers of a pixel snap's line.
const snapWords = (snapped: PixelSnap) => ({ size: snapped.size, from: snapped.from.join("×"), to: snapped.to.join("×") });

export function SnapSettings({ knobs, set, snapped }: KnobsProps & { snapped: PixelSnap | null | undefined }): JSX.Element {
  return (
    <>
      <div class="card-label sub">{t("pixel snap")}</div>
      <div class="fields">
        <Switch label={t("snap to the art's grid")}
          title={t("put pixel art back on its own pixels: one colour per block, at its true size")}
          checked={knobs.pixel_snap}
          onChange={(e) => set("pixel_snap", (e.currentTarget as HTMLInputElement).checked)} />
        {knobs.pixel_snap && <>
          <TextField label={t("pixel size")}
            title={t("the block size the art was painted at; empty finds it")}
            value={knobs.pixel_size} placeholder={t("auto")}
            onInput={(e: Value) => set("pixel_size", e.currentTarget.value)} />
          <NumberField label={t("colours")} title={t("share one palette of at most this many colours; empty keeps them all")}
            min="1" max="256" value={knobs.colors} placeholder={t("all")}
            onInput={(e) => set("colors", e.currentTarget.value)} />
          <Switch label={t("keep size")} title={t("scale the clean pixels back up to about the old size")}
            checked={knobs.keep_size}
            onChange={(e) => set("keep_size", (e.currentTarget as HTMLInputElement).checked)} />
        </>}
      </div>
      {snapped && <div class="snap-info">
        {snapped.size > 1
          ? (snapped.detected ? t("found {size} px blocks · {from} → {to}", snapWords(snapped))
            : t("given {size} px blocks · {from} → {to}", snapWords(snapped)))
          : t("no pixel grid found; frames left as they are (give a pixel size if they have one)")}
        {snapped.palette.length > 0 && <span class="swatches" aria-label={tn(snapped.palette.length, "{n} colour", "{n} colours")}>
          {snapped.palette.map((c) => <span key={c} class="swatch" title={c} style={`background: ${c}`}></span>)}</span>}
      </div>}
    </>
  );
}

export function ExportSettings({ knobs, set }: KnobsProps): JSX.Element {
  const toggle = (engine: string, on: boolean) =>
    set("exports", on ? [...knobs.exports.filter((e) => e !== engine), engine]
      : knobs.exports.filter((e) => e !== engine));
  return (
    <>
      <div class="card-label sub" id="pack-exports">{t("also write, for")}</div>
      <div class="fields exports" role="group" aria-labelledby="pack-exports">
        {ENGINES.map(([engine, label, suffix, title]) => <Switch key={engine}
          label={`${label} ${suffix}`} title={tw(title)}
          checked={knobs.exports.includes(engine)}
          onChange={(e) => toggle(engine, (e.currentTarget as HTMLInputElement).checked)} />)}
      </div>
      <div class="fields">
        <Switch label={t("frame data")} title={t("write each frame's pivot, boxes and points (from the anchors saved in edit) into the atlas")}
          checked={knobs.frame_data}
          onChange={(e) => set("frame_data", (e.currentTarget as HTMLInputElement).checked)} />
      </div>
    </>
  );
}

type AnimationsLineProps = {
  animations: string[] | null;
  // What a save adds: the animation of every set the sheet has none for.
  toMake: string[];
  name: string;
  onEdit: (() => void) | null;
};

// The engine files carry every animation the saved sheet has.
export function AnimationsLine({ animations, toMake, name, onEdit }: AnimationsLineProps): JSX.Element {
  return (
    <div class="anim-line" title={t("the engine files carry every animation the saved sheet has")}>
      <span>{animations === null
        ? t("animations: save the sheet, then make them on it")
        : animations.length
        ? t("animations: {names}", { names: animations })
        : t("animations: none yet; the engine files play the whole sheet as \"{name}\"", { name })}{toMake.length
        ? t(" · saving adds {names}", { names: toMake }) : ""}</span>
      {animations !== null && onEdit && <button type="button" class="btn text"
        onClick={onEdit}>{animations.length ? t("edit") : t("make one")} →</button>}
    </div>
  );
}

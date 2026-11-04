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

type Value = { currentTarget: { value: string } };
type KnobsProps = { knobs: PackKnobs; set: SetKnob };

export function AtlasSettings({ knobs, set, sizes }: KnobsProps & { sizes: CellSize[] }): JSX.Element {
  const [typing, setTyping] = useState(false); // "a size of mine…" chosen, typed in its own field
  return (
    <>
      <div class="card-label">atlas settings</div>
      <div class="fields">
        <Select label="layout" title="uniform grid, or shelf-packed by size"
          value={knobs.mode} options={["grid", "packed"]}
          onChange={(e: Value) => set("mode", e.currentTarget.value)} />
        {knobs.mode === "grid"
          ? <GridFields knobs={knobs} set={set} sizes={sizes} typing={typing} onTyping={setTyping} />
          : <NumberField label="max width"
              title="packed layout wraps at this width" min="1"
              value={knobs.max_width}
              onInput={(e) => set("max_width", e.currentTarget.value)} />}
        <NumberField label="padding" title="pixels of gap between sprites"
          min="0" value={knobs.padding}
          onInput={(e) => set("padding", e.currentTarget.value)} />
        <NumberField label="margin" title="pixels of border around the sheet"
          min="0" value={knobs.margin}
          onInput={(e) => set("margin", e.currentTarget.value)} />
        <TextField label="background"
          title="fill colour: none, #rrggbb[aa], a colour name, or r,g,b[,a]"
          value={knobs.background}
          onInput={(e: Value) => set("background", e.currentTarget.value)} />
      </div>
      <div class="fields">
        {knobs.mode === "grid"
          ? <>
              <Switch label="power-of-two" title="round the sheet up to a power of two"
                checked={knobs.pot}
                onChange={(e) => set("pot", (e.currentTarget as HTMLInputElement).checked)} />
              <Switch label="square" title="make the sheet square"
                checked={knobs.square}
                onChange={(e) => set("square", (e.currentTarget as HTMLInputElement).checked)} />
            </>
          : null}
        <Switch label="trim" title="crop transparent borders before packing"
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
      <NumberField label="columns"
        title="grid columns; empty aims for a near-square sheet"
        min="1" value={knobs.columns} placeholder="auto"
        onInput={(e) => set("columns", e.currentTarget.value)} />
      <NumberField label="rows" title="grid rows; empty derives it"
        min="1" value={knobs.rows} placeholder="auto"
        onInput={(e) => set("rows", e.currentTarget.value)} />
      <Select label="cell" title="each cell's size; a frame sits in the middle of its cell"
        value={choice}
        options={[...sizes, { value: MINE, label: "a size of mine…", detail: "width × height, at least the frames' size" }]}
        onChange={(e: Value) => {
          const value = e.currentTarget.value;
          onTyping(value === MINE);
          if (value !== MINE) set("cell", value);
        }} />
      {choice === MINE && <TextField label="size" title="the cell as WxH, at least the frames' size"
        value={knobs.cell} placeholder="WxH"
        onInput={(e: Value) => set("cell", e.currentTarget.value)} />}
    </>
  );
}

export function SnapSettings({ knobs, set, snapped }: KnobsProps & { snapped: PixelSnap | null | undefined }): JSX.Element {
  return (
    <>
      <div class="card-label sub">pixel snap</div>
      <div class="fields">
        <Switch label="snap to the art's grid"
          title="put pixel art back on its own pixels: one colour per block, at its true size"
          checked={knobs.pixel_snap}
          onChange={(e) => set("pixel_snap", (e.currentTarget as HTMLInputElement).checked)} />
        {knobs.pixel_snap && <>
          <TextField label="pixel size"
            title="the block size the art was painted at; empty finds it"
            value={knobs.pixel_size} placeholder="auto"
            onInput={(e: Value) => set("pixel_size", e.currentTarget.value)} />
          <NumberField label="colours" title="share one palette of at most this many colours; empty keeps them all"
            min="1" max="256" value={knobs.colors} placeholder="all"
            onInput={(e) => set("colors", e.currentTarget.value)} />
          <Switch label="keep size" title="scale the clean pixels back up to about the old size"
            checked={knobs.keep_size}
            onChange={(e) => set("keep_size", (e.currentTarget as HTMLInputElement).checked)} />
        </>}
      </div>
      {snapped && <div class="snap-info">
        {snapped.size > 1
          ? `${snapped.detected ? "found" : "given"} ${snapped.size} px blocks · ${snapped.from.join("×")} → ${snapped.to.join("×")}`
          : "no pixel grid found; frames left as they are (give a pixel size if they have one)"}
        {snapped.palette.length > 0 && <span class="swatches" aria-label={`${snapped.palette.length} colours`}>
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
      <div class="card-label sub" id="pack-exports">also write, for</div>
      <div class="fields exports" role="group" aria-labelledby="pack-exports">
        {ENGINES.map(([engine, label, suffix, title]) => <Switch key={engine}
          label={`${label} ${suffix}`} title={title}
          checked={knobs.exports.includes(engine)}
          onChange={(e) => toggle(engine, (e.currentTarget as HTMLInputElement).checked)} />)}
      </div>
      <div class="fields">
        <Switch label="frame data" title="write each frame's pivot, boxes and points (from the anchors saved in edit) into the atlas"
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
    <div class="anim-line" title="the engine files carry every animation the saved sheet has">
      <span>{animations === null
        ? "animations: save the sheet, then make them on it"
        : animations.length
        ? `animations: ${animations.join(", ")}`
        : `animations: none yet; the engine files play the whole sheet as "${name}"`}{toMake.length
        ? ` · saving adds ${toMake.join(", ")}` : ""}</span>
      {animations !== null && onEdit && <button type="button" class="btn text"
        onClick={onEdit}>{animations.length ? "edit" : "make one"} →</button>}
    </div>
  );
}

// A tile layer, inspected (the editor's right-hand side, inspectors.tsx): its name, its tileset and
// the palette to paint from, which tiles are solid, how they collide, and its edge check.

import type { JSX } from "preact";
import { plural } from "../../lib/format.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { TilePalette, useTileset } from "./tiles.js";
import { COLLISIONS, seams } from "./tiles_paint.js";
import type { Tileset } from "./tiles_paint.js";
import { typed } from "./inspectors.js";
import { checkedOf } from "./model.js";
import type { Layer, Stamp, TileLayer } from "./model.js";

type TileInspectorProps = {
  layer: TileLayer; tilesets: Layer[]; stamp: Stamp | null; isMarking: boolean;
  onStamp: (stamp: Stamp) => void; onMarking: (isMarking: boolean) => void; onChange: (patch: Partial<TileLayer>) => void; onRemove: () => void;
};

// What the layer's collision means in the game.
function collisionText(layer: TileLayer): string {
  if (layer.collision === "one_way") return "Solid tiles are stood on from above and jumped through from below.";
  if (layer.collision === "solid") return `${plural(layer.solid.length, "solid tile")}: walls and floors in the game.`;
  return "Nothing in this layer stops a character.";
}

// The tileset to paint from, and why it cannot be yet.
function TilesetChoice({ layer, tilesets, onChange }: Pick<TileInspectorProps, "layer" | "tilesets" | "onChange">): JSX.Element {
  const tileset = tilesets.find((each) => each.id === layer.tileset_id) || null;
  return (
    <>
      <div class="knob"><span class="knob-label">tileset</span>
        <SelectBox label="tileset" value={layer.tileset_id || ""} placeholder="choose a tileset…"
          options={tilesets.map((each) => ({ value: each.id, label: each.name, detail: each.image ? "" : "no picture" }))}
          onChange={(e) => onChange({ tileset_id: e.currentTarget.value || null })} /></div>
      {tilesets.length === 0 && <p class="hint warn">This area has no tileset yet: add a background of type tileset to it in catalog ›
        Backgrounds, and link its picture.</p>}
      {tileset && !tileset.image && <p class="hint warn">{tileset.name} has no picture yet: link one in catalog › Backgrounds.</p>}
    </>
  );
}

type PaletteProps = Pick<TileInspectorProps, "layer" | "stamp" | "isMarking" | "onStamp" | "onChange"> & { set: Tileset };

function PalettePart({ layer, set, stamp, isMarking, onStamp, onChange }: PaletteProps): JSX.Element {
  const toggleSolid = ([tx, ty]: [number, number]): void => {
    const isSolid = layer.solid.some((tile) => tile[0] === tx && tile[1] === ty);
    onChange({ solid: isSolid ? layer.solid.filter((tile) => tile[0] !== tx || tile[1] !== ty) : [...layer.solid, [tx, ty]] });
  };
  return (
    <>
      <TilePalette set={set} stamp={stamp} solid={layer.solid} isMarking={isMarking} onStamp={onStamp} onSolid={toggleSolid} />
      <p class="hint">{isMarking ? "Click a tile to make it solid or not." : "Click a tile to paint with it; drag for a block. Alt-click the level picks one up."}</p>
    </>
  );
}

export function TileInspector(props: TileInspectorProps): JSX.Element {
  const { layer, tilesets, isMarking, onChange } = props;
  const set = useTileset(tilesets.find((each) => each.id === layer.tileset_id)?.image, layer.src);
  const found = seams(layer.cells, set).length;
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head"><b>{layer.name}</b>
        <span class="hint">a tile layer · {plural(layer.cells.length, "cell")}{set ? ` · ${set.columns * set.rows} tiles` : ""}</span></div>
      <TextField label="name" value={layer.name} onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <TilesetChoice layer={layer} tilesets={tilesets} onChange={onChange} />
      <NumberField label="a tile in the tileset" unit="px" min={1} max={1024} value={String(layer.src)}
        onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null && value >= 1 && value <= 1024) onChange({ src: Math.round(value) }); }} />
      {set && <PalettePart {...props} set={set} />}
      <Switch label="mark solid tiles" checked={isMarking} onChange={(e) => props.onMarking(checkedOf(e))} />
      <div class="knob"><span class="knob-label">collision</span>
        <Segmented label="collision" value={layer.collision} options={COLLISIONS} onChange={(collision) => onChange({ collision })} /></div>
      <p class="hint">{collisionText(layer)}</p>
      {set?.pixels && <p class={"hint" + (found ? " warn" : "")}>{found
        ? `${plural(found, "edge")} where two tiles don't meet, outlined amber.`
        : "Every painted edge meets its neighbour."}</p>}
      <button type="button" class="btn text danger" onClick={props.onRemove}>remove the tile layer</button>
    </div>
  );
}

// The level editor's parts (editor.tsx): its head, the tool row over the level (edit or play), the
// camera strip and the key hints under it, and the inspector on the right.

import type { JSX } from "preact";
import { keyOf } from "../../lib/keymap.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { KeyHints } from "../../ui/key_hints.js";
import { IconChevronLeft, IconPlay, IconRedo, IconUndo } from "../../ui/icons.js";
import * as api from "../../lib/api.js";
import { sizeText } from "../../lib/format.js";
import { errorText, t, tn, tw, w, tc } from "../../lib/i18n.js";
import { TILE_TOOLS } from "./tiles_paint.js";
import type { TileTool } from "./tiles_paint.js";
import type { Paint } from "./canvas.js";
import { BudgetPanel } from "./budget.js";
import { PlayPanel, findings } from "./play.js";
import { LayerInspector, LevelInspector, MarkerInspector, PropInspector, SpriteInspector } from "./inspectors.js";
import { TileInspector } from "./tile_inspector.js";
import { checkedOf } from "./model.js";
import { engineLabel } from "./export.js";
import type { Layer, Level, Marker, Prop, Sprite } from "./model.js";
import type { EditorMode } from "./editor_keys.js";
import type { EditorState } from "./editor_state.js";
import type { SaveState } from "./editor_doc.js";

const ZOOMS: Segment[] = [["fit", t("fit")], ["1", "1×"], ["2", "2×"], ["4", "4×"]];
const MODES: Segment[] = [["edit", t("edit")], ["play", <><IconPlay size="sm" /> {tc("level", "play")}</>], ["budget", t("budget")]];
// The save's state, as the head says it.
const SAVED_WORDS: Record<SaveState, string> = { saved: w("saved"), "saving…": w("saving…"), "not saved": w("not saved") };

type HeadProps = { editor: EditorState; level: Level; onBack: () => void };

// "export…" until the level has a game, then its engine: "export to Tiled…", or "live · Tiled".
function exportButton(level: Level): string {
  const label = engineLabel(level.export.engine);
  if (level.export.live) return t("live · {engine}", { engine: label });
  return level.export.folder ? t("export to {engine}…", { engine: label }) : t("export…");
}

// The live link's button: off, on, or on with the last write refused.
function LiveButton({ editor, level }: Omit<HeadProps, "onBack">): JSX.Element {
  const { written } = editor.doc;
  const failed = written && "error" in written ? written.error : null;
  const isLive = level.export.live;
  return (
    <button type="button" class={"btn tonal small" + (isLive ? " lv-live" + (failed ? " warn" : "") : "")}
      title={isLive ? (failed ? t("not written: {why}", { why: errorText(failed) }) : t("every save is written into {folder}", { folder: level.export.folder })) : ""}
      onClick={() => editor.ui.setExporting(true)}>{exportButton(level)}</button>
  );
}

export function EditorHead({ editor, level, onBack }: HeadProps): JSX.Element {
  const { doc, ui } = editor;
  const area = (doc.data as Schema<"LevelView">).area; // drawn once the level is read
  const handleMode = (next: EditorMode): void => {
    ui.setMode(next);
    if (next === "play") { ui.setSelection(null); (document.activeElement as HTMLElement | null)?.blur?.(); } // what had the focus lets go of it
  };
  return (
    <div class="lv-head">
      <button type="button" class="btn text small" onClick={onBack}><IconChevronLeft size="md" /> {t("levels")}</button>
      <h1 class="lv-title">{area.name}</h1>
      <span class="hint">{tw(area.kind)} · {sizeText(level.w, level.h)} · {tn(Math.ceil(level.w / level.view_w), "{n} screen", "{n} screens")} · {t("{n} px tiles", { n: level.tile })}</span>
      <span class={"hint lv-saved" + (doc.saved === "not saved" ? " warn" : "")} role="status">{tw(SAVED_WORDS[doc.saved])}</span>
      <Segmented label={t("mode")} value={ui.mode} options={MODES} onChange={handleMode} />
      <LiveButton editor={editor} level={level} />
    </div>
  );
}

// Over the level in play mode: who plays, from where, and the zoom.
export function PlayTools({ editor, level, owner }: { editor: EditorState; level: Level; owner: string }): JSX.Element {
  const from = level.markers.find((marker: Marker) => marker.name.toLowerCase() === "spawn") ? "spawn" : level.markers[0]?.name || t("the left");
  return (
    <div class="lv-tools"><span class="hint">{owner ? t("playing as {name} from {from}", { name: owner, from }) : t("nobody to play from {from}", { from })}</span>
      <span class="grow"></span>
      <Segmented label={t("zoom")} value={editor.ui.zoomMode} options={ZOOMS} onChange={editor.ui.setZoomMode} />
    </div>
  );
}

// The paint tools, and which layer is painted.
function PaintTools({ editor, paint, name }: { editor: EditorState; paint: Paint; name: string }): JSX.Element {
  return (
    <>
      <Segmented label={t("paint tool")} value={editor.ui.tool} onChange={(tool: TileTool) => editor.ui.setTool(tool)}
        options={TILE_TOOLS.map(([value, label]) => ({ value, label: tw(label), title: `${tw(label)} (${keyOf("level", value)})` }))} />
      <span class="hint">{!paint.stamp && paint.tool !== "erase" ? t("painting {name}: pick a tile in the inspector", { name }) : t("painting {name}", { name })}</span>
    </>
  );
}

// Over the level in edit mode: undo and redo, the paint tools, the switches and the zoom.
export function EditTools({ editor, level, paint }: { editor: EditorState; level: Level; paint: Paint | null }): JSX.Element {
  const { doc, ui } = editor;
  const steps = doc.history.current;
  return (
    <div class="lv-tools">
      <button type="button" class="icon-btn" aria-label={t("undo")} title={t("undo (ctrl+z)")} disabled={!steps.past.length} onClick={doc.undo}><IconUndo size="md" /></button>
      <button type="button" class="icon-btn" aria-label={t("redo")} title={t("redo (ctrl+shift+z)")} disabled={!steps.future.length} onClick={doc.redo}><IconRedo size="md" /></button>
      {paint && <PaintTools editor={editor} paint={paint} name={level.tiles[paint.index]?.name ?? ""} />}
      <Switch label={t("grid")} checked={ui.hasGrid} onChange={(e) => ui.setGrid(checkedOf(e))} />
      {!paint && <><Switch label={t("snap to tiles")} checked={ui.isSnapped} onChange={(e) => ui.setSnap(checkedOf(e))} /><Switch label={t("animate")} checked={ui.isAnimated} onChange={(e) => ui.setAnimate(checkedOf(e))} /></>}
      {level.tiles.length > 0 && <Switch label={t("edge check")} checked={ui.showSeams} onChange={(e) => ui.setShowSeams(checkedOf(e))} />}
      <span class="grow"></span>
      <Segmented label={t("zoom")} value={ui.zoomMode} options={ZOOMS} onChange={ui.setZoomMode} />
    </div>
  );
}

// Under the level: the keys that work now.
export function LevelHints({ isPlaying, isPainting }: { isPlaying: boolean; isPainting: boolean }): JSX.Element {
  if (isPlaying) return <KeyHints scope="level.play" />;
  if (isPainting) return <KeyHints scope="level" lead={[["drag", t("paint")], ["alt-click", t("pick a tile")]]} only={["brush", "box", "fill", "erase", "undo", "deselect"]} />;
  return <KeyHints scope="level" lead={[["right-click", t("add here")], ["drag", t("move")]]} only={["nudge", "back", "forward", "duplicate", "remove", "undo", "deselect"]} />;
}

// What is selected, inspected (null when nothing is): a sprite, a prop, a marker, a tile layer or a background layer.
function selectedInspector({ editor, level, tilesets }: { editor: EditorState; level: Level; tilesets: Layer[] }): JSX.Element | null {
  const { ui, edits, doc } = editor;
  const selection = ui.selection;
  const index = selection && "index" in selection ? selection.index : -1;
  const item = selection && selection.kind !== "layer" && selection.kind !== "tiles" ? level[selection.kind === "sprite" ? "sprites" : selection.kind === "prop" ? "props" : "markers"][index] : null;
  const patch = (kind: "sprite" | "prop" | "marker" | "tiles") => (change: object): void => edits.patchItem(kind, index, change);
  if (selection?.kind === "sprite" && item) {
    const sprite = item as Sprite; // a sprite's item
    return <SpriteInspector sprite={sprite} slot={doc.slotOf(sprite.animation_id)} slots={doc.slots} onChange={patch("sprite")} onRemove={() => edits.removeItem("sprite", index)} />;
  }
  if (selection?.kind === "prop" && item) {
    return <PropInspector prop={item as Prop} onChange={patch("prop")} // a prop's item
      onReplace={() => edits.acts.pickPicture("replace", { index })} onRemove={() => edits.removeItem("prop", index)} />;
  }
  if (selection?.kind === "marker" && item) return <MarkerInspector marker={item as Marker} onChange={patch("marker")} onRemove={() => edits.removeItem("marker", index)} />; // a marker's item
  const tiles = ui.paintIndex >= 0 ? level.tiles[ui.paintIndex] || null : null;
  if (tiles) {
    return <TileInspector key={ui.paintIndex} layer={tiles} tilesets={tilesets} stamp={ui.stamp} isMarking={ui.isMarking} onStamp={ui.setStamp}
      onMarking={ui.setMarking} onChange={patch("tiles")} onRemove={() => edits.removeItem("tiles", ui.paintIndex)} />;
  }
  return null;
}

// A background layer, inspected.
function LayerSide({ editor, layer }: { editor: EditorState; layer: Layer }): JSX.Element {
  const { edits, layerChanges, doc } = editor;
  return <LayerInspector layer={layer} onChange={(change) => layerChanges.changeLayer(layer.id, change)}
    onFront={(isFront) => edits.acts.layerFront(layer.id, isFront)}
    onPicture={() => edits.acts.pickPicture("layer-picture", { id: layer.id })}
    onMended={(entryId) => doc.setLayers((now) => now.map((each) => (each.id === layer.id ? { ...each, image: api.library.imageUrl(entryId) } : each)))} />;
}

type InspectorProps = { editor: EditorState; level: Level; tilesets: Layer[] };

// The right column: the budget, the play panel, what is selected, or the level's own numbers.
export function Inspector({ editor, level, tilesets }: InspectorProps): JSX.Element {
  const { ui, doc, play } = editor;
  const selection = ui.selection;
  const layer = selection?.kind === "layer" ? doc.layers.find((each) => each.id === selection.id) : null;
  const selected = selectedInspector({ editor, level, tilesets });
  return (
    <div class="lv-side right" aria-label={t("inspector")}>
      {ui.mode === "budget"
        ? <BudgetPanel budget={play.budget} level={level} onChange={doc.change} />
        : ui.mode === "play"
        ? <PlayPanel owners={play.owners} owner={play.owner} onOwner={ui.setPlayAs} settings={ui.playing}
            onSettings={(change) => ui.setPlaying({ ...ui.playing, ...change })} found={findings(level, play.ownSlots, play.owner, ui.playing.jump)} frame={play.frame} />
        : selected ?? (layer ? <LayerSide editor={editor} layer={layer} /> : <LevelInspector level={level} onChange={doc.change} />)}
    </div>
  );
}

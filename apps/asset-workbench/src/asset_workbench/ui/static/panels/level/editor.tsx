// One level, edited: what is in it down the left (list.tsx: its layers, the things placed in it, its
// markers); the level in the middle (canvas.tsx), with the camera's strip under it; what is selected
// on the right (inspectors.tsx), or the level's own numbers when nothing is. Every change is saved a
// moment after it is made: the level through /levels/save, a layer's scroll, repeat, depth and
// picture as that background (editor_doc.ts). A right click on the level adds a prop, a character, a
// background layer, a marker or a tile layer where it was pressed; on a thing or a row it acts on
// that (menus.tsx, canvas 2026-10-25; the acts are editor_acts.ts). A prop or a layer's picture is
// chosen with the shared PicturePicker (picture.tsx); a character is a slot of the catalog, listed
// when it has a sheet. Selecting a tile layer turns the pointer into its paint tool (tiles.tsx).
// Ctrl+Z steps back through the level's changes (editor_keys.ts). *Play* runs a character through
// the level instead (play.tsx); nothing is changed while playing. *Budget* weighs what it loads in
// memory (budget.tsx). A layer that repeats is checked for a seam and can be mended; a picture can be
// split into layers through ComfyUI (split.tsx), from the list's ⋯.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { ContextMenu } from "../../ui/menus.js";
import { IconLevel } from "../../ui/icons.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { LevelCanvas, ScreenStrip } from "./canvas.js";
import type { Paint, Player } from "./canvas.js";
import { LevelList } from "./list.js";
import { addItems, runItem } from "./menus.js";
import { LevelPictureDialog } from "./picture.js";
import { LevelExportDialog } from "./export.js";
import { slotFor } from "./play.js";
import { BudgetMain } from "./budget.js";
import { LevelSplitDialog } from "./split.js";
import { SlotDrawer } from "./inspectors.js";
import { middleOf } from "./editor_acts.js";
import { useEditor } from "./editor_state.js";
import type { EditorState } from "./editor_state.js";
import { EditTools, EditorHead, Inspector, LevelHints, PlayTools } from "./editor_parts.js";
import type { Layer, Level, TileLayer } from "./model.js";
import { t, tw, w } from "../../lib/i18n.js";

const PICTURE_TITLES = {
  prop: [w("a picture for a prop"), w("add a prop")],
  layer: [w("a picture for a background layer"), w("add a layer")],
  replace: [w("another picture for the prop"), w("replace")],
  "layer-picture": [w("a picture for the layer"), w("replace")],
} as const;

// The zoom that fits `width` game pixels into the view.
function useFitZoom(ref: { current: HTMLElement | null }, width: number): number {
  const [fit, setFit] = useState(1);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const watch = new ResizeObserver(() => setFit(Math.max(0.05, (el.clientWidth - 24) / width)));
    watch.observe(el);
    return () => watch.disconnect();
  }, [width]);
  return fit;
}

// The paint tool, while a tile layer is selected.
function paintOf(editor: EditorState, level: Level): Paint | null {
  const { ui, edits } = editor;
  if (ui.paintIndex < 0 || !level.tiles[ui.paintIndex]) return null;
  return {
    index: ui.paintIndex, tool: ui.tool, stamp: ui.stamp, onEdit: edits.editCells,
    onPick: (picked) => { ui.setStamp(picked); if (ui.tool === "erase") ui.setTool("brush"); },
  };
}

// The body being played, with the slot that plays its state.
function playerOf(editor: EditorState): Player | null {
  const { frame, ownSlots } = editor.play;
  if (editor.ui.mode !== "play" || !frame) return null;
  return { ...frame, ...slotFor(ownSlots, frame.state, frame.facing), boxes: editor.ui.playing.boxes };
}

type StageProps = { editor: EditorState; level: Level; paint: Paint | null; zoom: number; tileImage: (layer: TileLayer) => string | null };

// The level itself, with the empty state over it when there is nothing to see.
function LevelStage({ editor, level, paint, zoom, tileImage }: StageProps): JSX.Element {
  const { doc, ui, menus } = editor;
  const player = playerOf(editor);
  const isPlaying = ui.mode === "play";
  const isEmpty = !doc.layers.some((layer) => layer.drawn && layer.image) && level.tiles.length + level.sprites.length + level.props.length === 0;
  return (
    <div class="lv-view" ref={editor.viewRef}>
      <LevelCanvas level={level} layers={doc.layers} hidden={ui.hidden} slotOf={doc.slotOf} selection={ui.selection}
        onSelect={ui.setSelection} zoom={zoom} cameraX={player ? player.cameraX : ui.cameraX} hasGrid={ui.hasGrid && !isPlaying} isSnapped={ui.isSnapped}
        isAnimated={ui.isAnimated || isPlaying} tileImage={tileImage} paint={isPlaying ? null : paint} showSeams={ui.showSeams && !isPlaying}
        player={player} onBegin={() => doc.remember(doc.latest.current as Level)} onMenu={isPlaying ? null : menus.canvasMenu} // a drag needs a level
        onMove={(kind, index, x, y) => doc.setLevel((now) => {
          const current = now as Level; // a drag needs a level
          const key = kind === "sprite" ? "sprites" : kind === "prop" ? "props" : "markers";
          return { ...current, [key]: (current[key] as { x: number; y: number }[]).map((item, at) => (at === index ? { ...item, x, y } : item)) };
        })}
        onDone={() => { doc.setSaved("saving…"); doc.store(doc.latest.current as Level); }} />
      {isEmpty && !isPlaying && <EmptyState className="lv-empty" icon={IconLevel} title={t("an empty level")}>{t("Right-click it to add a background layer, a character or a prop where you pressed, or use + add at the foot of the list.")}</EmptyState>}
    </div>
  );
}

type MainProps = StageProps;

// The middle: the tools, the level, the camera strip and the key hints.
function LevelMain({ editor, level, paint, zoom, tileImage }: MainProps): JSX.Element {
  const { ui } = editor;
  const isPlaying = ui.mode === "play";
  return (
    <div class="lv-main">
      {isPlaying ? <PlayTools editor={editor} level={level} owner={editor.play.owner} /> : <EditTools editor={editor} level={level} paint={paint} />}
      <LevelStage editor={editor} level={level} paint={paint} zoom={zoom} tileImage={tileImage} />
      {!isPlaying && <div class="lv-strip-row">
        <span class="cap">{t("camera")}</span>
        <ScreenStrip level={level} layers={editor.doc.layers} cameraX={ui.cameraX} onCamera={ui.setCameraX} />
        <span class="hint mono">{ui.cameraX} px</span>
      </div>}
      <LevelHints isPlaying={isPlaying} isPainting={!!paint} />
    </div>
  );
}

// What opens over the editor: the character drawer, the picture dialog, a menu, split and export.
function EditorDialogs({ editor, areaId, level }: { editor: EditorState; areaId: string; level: Level }): JSX.Element {
  const { ui, doc, edits } = editor;
  const { menu, picking } = ui;
  return (
    <>
      {ui.adding && <SlotDrawer slots={doc.slots} onPick={edits.addSprite} onClose={() => ui.setAdding(null)} />}
      {picking && <LevelPictureDialog areaId={areaId} title={tw(PICTURE_TITLES[picking.mode][0])} step={tw(PICTURE_TITLES[picking.mode][1])}
        onPlaced={edits.placed} onClose={() => ui.setPicking(null)} />}
      {menu && <ContextMenu at={menu.at} label={menu.label} head={menu.head} items={menu.items}
        onPick={(id) => runItem(menu.items, id)} onClose={() => ui.setMenu(null)} />}
      {ui.isSplitting && <LevelSplitDialog areaId={areaId} layers={doc.layers} onClose={() => ui.setSplitting(false)}
        onPlaced={() => { ui.setSplitting(false); doc.reread(); }} />}
      {ui.isExporting && <LevelExportDialog areaId={areaId} level={level} onClose={() => ui.setExporting(false)}
        onExport={(state) => { doc.setWritten(null); doc.setLevel((now) => ({ ...(now as Level), export: state })); }} />}
    </>
  );
}

type LevelEditorProps = { areaId: string; version: number; onBack: () => void };

export function LevelEditor({ areaId, version, onBack }: LevelEditorProps): JSX.Element {
  const editor = useEditor(areaId, version);
  const { doc, ui, edits } = editor;
  const { level } = doc;
  const fit = useFitZoom(editor.viewRef, level ? (ui.mode === "play" ? level.view_w : level.w) : 1);
  if (!doc.data || !level) return <div class="stage"><Loading>{t("reading the level…")}</Loading></div>;
  const zoom = ui.zoomMode === "fit" ? fit : Number(ui.zoomMode);
  const tilesets: Layer[] = doc.layers.filter((layer) => layer.type === "tileset");
  const tileImage = (layer: TileLayer): string | null => tilesets.find((each) => each.id === layer.tileset_id)?.image || null;
  const paint = editor.ui.paintIndex >= 0 ? paintOf(editor, level) : null;
  const adds = addItems(edits.acts, middleOf(level, ui.cameraX));
  return (
    <div class="stage lv-editor">
      <EditorHead editor={editor} level={level} onBack={onBack} />
      <div class="lv-body">
        <LevelList view={ui.view} onView={ui.setView} layers={doc.layers} level={level} slotOf={doc.slotOf} selection={ui.selection}
          hidden={ui.hidden} onToggle={edits.toggle} onSelect={ui.setSelection} onMenu={editor.menus.listMenu} onReorder={edits.reorder}
          addItems={adds} onAdd={(id) => adds.find((item) => item.id === id)?.run()} onSplit={() => ui.setSplitting(true)} />
        {ui.mode === "budget"
          ? <div class="lv-main"><BudgetMain budget={editor.play.budget} budgetMb={level.budget_mb} /></div>
          : <LevelMain editor={editor} level={level} paint={paint} zoom={zoom} tileImage={tileImage} />}
        <Inspector editor={editor} level={level} tilesets={tilesets} />
      </div>
      <EditorDialogs editor={editor} areaId={areaId} level={level} />
    </div>
  );
}

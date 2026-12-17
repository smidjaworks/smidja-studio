// The edit stage: a workspace from docs/spec/new_partial_design.html. A tool rail
// (hand, restore brush, eraser, colour brush, magic eraser), an options bar
// that follows the tool, the frame on a checkerboard at its own pixels,
// a properties panel where background removal is an explicit action -- on
// this frame or on a checked batch -- with the frame's history beside it,
// and a filmstrip of every frame underneath.
//
// This module lays the workspace out; editor.ts is its state and its pointer and keyboard work:
// zoom and pan, the batch, and handing the pointer to the tool in hand. Each
// tool is a record in tools/ (what it does on a press, a drag, a key; its
// options); the editor reaches tools only through those records and gives
// them a `ctx` (editor_ctx.ts). The frames themselves and their history live in store.ts,
// the arithmetic in pixels.ts and tools/paint.ts, and the bars, panel and
// filmstrip are props-only components beside this file. Save sends, per touched frame, the key's knobs and the
// two layers as PNGs; the server keys the frame again with the same
// library call and bakes the layers in.
//
// A host that keeps frame sets passes `onDerive(body)`: "remove background"
// and "resize" then leave these frames alone and hand it the hand work with
// the key or the size, for a new set made from this one. Without it the key
// lands here, undoably, and the size is applied when the frames are saved.

import type { JSX } from "preact";
import { nearbyShades } from "./pixels.js";
import { slotOf } from "./model/layout.js";
import * as marks from "./anchors.js";
import { useEditor } from "./editor.js";
import type { Editor } from "./editor.js";
import type { EditStageProps } from "./editor_state.js";
import { batchOf, canStep } from "./editor_derived.js";
import { panelDots, panelFoot, panelParts } from "./editor_panel.js";
import { transformBarOf, useTurnPreview } from "./turn_preview.js";
import type { Turn } from "./turn_preview.js";
import { toolById } from "./tools/index.js";
import type { Tool } from "./tools/index.js";
import { effectiveTool } from "./editor_ctx.js";
import { OptionsBar, ToolRail } from "./toolbars.js";
import { LayersStrip } from "./layers_strip.js";
import type { LayerActs } from "./layers_strip.js";
import { EditPanel } from "./panel.js";
import { EditCentre } from "./viewport.js";
import { EditDialogs } from "./dialogs.js";
import { SizeStrip } from "./sizestrip.js";
import { Filmstrip } from "./filmstrip.js";
import { SingleBar, SingleFoot, useSingleSteps } from "./single.js";
import type { SinglePicture } from "./single.js";
import { SaveChoiceProvider } from "./save_choice.js";
import { canRedraw } from "./editor_state.js";
import { useRedraw } from "./redraw/redraw.js";
import type { Redraw } from "./redraw/redraw.js";
import { RedrawCentre } from "./redraw/centre.js";
import { WaySwitch } from "./redraw/way_switch.js";
import { t } from "../../../lib/i18n.js";

export type { EditStageProps };

type BarProps = { editor: Editor; tool: Tool; turn: Turn; redraw: Redraw };

// The switch between the two ways, on a set kept in versions; none on one picture's page.
function WayOf({ editor: e, redraw }: Pick<BarProps, "editor" | "redraw">): JSX.Element | null {
  if (!canRedraw(e)) return null;
  return <WaySwitch way={e.redraw.state.way} waiting={redraw.phase === "choose" ? redraw.results.size : 0} onWay={(way) => { e.film.stop(); e.redraw.change({ way }); }} />;
}

// The options bar of the tool in effect, with undo and redo.
function EditOptions({ editor: e, tool, turn, redraw }: BarProps): JSX.Element {
  const { settings, display, hover } = e;
  const shades = tool.id === "picker" && hover && display.current
    ? nearbyShades(display.current, hover.x, hover.y, settings.pickerWindow, settings.pickerClose)
    : null;
  return <OptionsBar tool={tool} settings={settings} setSettings={e.setSettings} canUndo={canStep(e, -1)} canRedo={canStep(e, 1)}
    onUndo={e.work.selecting.undo} onRedo={e.work.selecting.redo} checkedCount={e.checked.size} palette={e.work.pointer.framePalette}
    sample={e.sample} shades={shades} transform={transformBarOf(e, turn, batchOf(e).batchCount)} way={<WayOf editor={e} redraw={redraw} />} />;
}

type EditorProps = { editor: Editor };

// The layers strip, its rows' actions the layering's with the eye's alt+click and a row's menu.
function EditLayers({ editor: e }: EditorProps): JSX.Element {
  const { store, frame } = e;
  const acts: LayerActs = {
    ...e.work.layering,
    onSolo: (id) => e.setSolo((was) => (was === id ? null : id)),
    onMenu: (id, at) => e.setMenu({ on: "layer", id, at }),
  };
  return <LayersStrip layout={store.layout} frame={frame} solo={e.solo} acts={acts} open={e.stripOpen} onOpen={e.setStripOpen}
    stamp={`${e.tick}:${frame ? frame.version : 0}:${store.layout.version}`} nameAsk={e.nameAsk} />;
}

// The size strip and the filmstrip under the workspace.
function EditStrips({ editor: e }: EditorProps): JSX.Element {
  const { store, survey, held, checked, work } = e;
  const activeSlot = slotOf(store.layout, store.layout.active);
  return (
    <>
      <SizeStrip measure={e.measure} onMeasure={e.setMeasure} survey={survey} active={e.active} onPick={e.setActive}
        guides={e.settings.guides} onGuides={(guides) => e.setSettings({ guides })}
        canNormalise={!!(e.onDerive && e.Normalise)} busy={e.busy} onNormalise={() => e.setNormalising(true)} onReport={work.actions.report} />
      <Filmstrip frames={e.frames} held={store.frames} revision={store.revision} active={e.active} checked={checked}
        sizes={survey ? survey.frames : null}
        marks={marks.isEmpty(held) ? null : new Set(Object.keys(held.frames).map(Number))}
        painted={activeSlot ? { name: activeSlot.name, frames: work.layering.paintedFrames(activeSlot.id) } : null}
        onSelect={e.setActive} onToggleChecked={work.toggleChecked} onCheckAll={work.pointer.checkAll}
        onClearChecked={() => e.setChecked(new Set())} onMenu={(index, at) => e.setMenu({ on: "tile", at, index })} film={e.film} />
    </>
  );
}

type HandPageProps = BarProps & { single: SinglePicture | null; steps: ReturnType<typeof useSingleSteps> };

// *By hand*: the tools, the layers, the frame and the panels, with the strips under them.
function HandPage({ editor: e, tool, turn, redraw, single, steps }: HandPageProps): JSX.Element {
  return (
    <>
      <EditOptions editor={e} tool={tool} turn={turn} redraw={redraw} />
      {single && <SingleBar editor={e} single={single} steps={steps} />}
      <div class="edit-body">
        <ToolRail current={tool.id} onPick={(id) => e.setSettings({ tool: id })} />
        <EditLayers editor={e} />
        <EditCentre editor={e} tool={tool} turn={turn} />
        <EditPanel layout={e.docks} onLayout={e.setDocks} dots={panelDots(e)} parts={panelParts(e)} foot={panelFoot(e)}
          own={single && <SingleFoot editor={e} single={single} steps={steps} />} />
      </div>
      {!single && <EditStrips editor={e} />}
    </>
  );
}

// *With AI*: the tools, the layers, the panels and the size strip are gone; the frame, the bar
// under it and the filmstrip are left, the new frames in their places on it.
function RedrawPage({ editor: e, redraw }: Pick<BarProps, "editor" | "redraw">): JSX.Element {
  return (
    <>
      <div class="edit-options">
        <WayOf editor={e} redraw={redraw} />
        <span>{redraw.phase === "choose" ? t("nothing is saved yet. flip before and after, then use them or drop them.")
          : t("say what should change. your frames stay as they are until you use the result.")}</span>
      </div>
      <div class="edit-body"><RedrawCentre editor={e} redraw={redraw} /></div>
      <Filmstrip frames={e.frames} held={e.store.frames} revision={e.store.revision} active={e.active} checked={e.checked}
        redrawn={redraw.isBefore ? null : redraw.used} onSelect={e.setActive} onToggleChecked={e.work.toggleChecked}
        onCheckAll={e.work.pointer.checkAll} onClearChecked={() => e.setChecked(new Set())} film={e.film} />
    </>
  );
}

// `single` (the edit page of one picture, single.tsx): the turn row over the frame, the panel's
// foot keeping the picture, and no strips under it.
export function EditStage(props: EditStageProps): JSX.Element {
  const e = useEditor(props);
  const tool = toolById(effectiveTool(e));
  const turn = useTurnPreview(e, tool.id);
  const { single = null } = props;
  const steps = useSingleSteps(e);
  const redraw = useRedraw(e);
  // Every "…" beside a save reads what the save makes of the current version (save_choice.ts).
  return (
    <SaveChoiceProvider value={e.saveChoice}>
      <div class={"edit-page" + (single ? " single" : "")}>
        {e.isAi ? <RedrawPage editor={e} redraw={redraw} /> : <HandPage editor={e} tool={tool} turn={turn} redraw={redraw} single={single} steps={steps} />}
        <EditDialogs editor={e} />
      </div>
    </SaveChoiceProvider>
  );
}

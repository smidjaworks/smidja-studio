// The compose stage: sprites attached to one animation of the open set's saved sheet -- a weapon
// on a hand -- each moving on its own frames, and the animation they make together. The base
// plays the sheet animation's own order and timing; a layer may be another sheet's animation,
// at its own timing too. The points a layer rides are the ones edit's anchors tool placed. The
// server works out where every layer stands on every position (compose.py) and the page only
// draws it, so nothing is encoded until Save; Save writes the composed animation and a layers
// file, beside the sheet animation's own preview.
//
// This module draws the page; its state (the document, the plan, the position played, the edits a
// layer takes, the keys) is compose_state.ts's, the strip's rows and menu compose_rows.tsx's. The
// player's view row, what plays, the hold of the position in view, the loop seam and the preview
// file are the sheet animations' own (canvas MLVWGWDS26dGAm4NevsYAT, U: one animate block on both).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { dragsFiles } from "../../lib/hooks.js";
import { useViewChoices, ViewBar } from "../../shared/anim_play.js";
import { StageHead } from "./chrome.js";
import { ContextMenu } from "../../ui/menus.js";
import { LayersStrip } from "./layers_strip.js";
import { PlayedSequence } from "./animate/animate_seq.js";
import { SeamCard } from "./animate/animate_seam.js";
import { HoldRow } from "./holds.js";
import type { Seam } from "./animate/animate_model.js";
import { ComposePlayer } from "./compose_player.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { Timeline } from "./compose_timeline.js";
import { Inspector } from "./compose_inspector.js";
import { SourceDrawer, filesOf, pace } from "./compose_sources.js";
import type { GalleryTab } from "./compose_sources.js";
import { BASE, behindBase, framesOf, isShadow, moved, nameOf, toFront } from "./compose_model.js";
import type { ComposeData, ComposeLayout, Layer } from "./compose_model.js";
import {
  MAX_LAYERS, useComposeDoc, useComposeKeys, useHolds, useLayerPlacing, useLayerRows, useLayerSources, usePlayback,
} from "./compose_state.js";
import type { ComposeKnobs, ComposeStageInfo } from "./compose_state.js";
import { layerMenu, menuRun, stripRows } from "./compose_rows.js";
import type { LayerRowData } from "../../shared/layers_strip.js";
import { SET_NAME_MAX } from "../../shared/replace_set.js";
import "./stage_keys.js";
import { t, tn } from "../../lib/i18n.js";
import { folderName } from "../../lib/format.js";
import { NumberField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Segmented, Switch } from "../../ui/toggles.js";

type ComposeStageProps = {
  stage: ComposeStageInfo; onSaved?: (() => void) | null; Gallery?: GalleryTab | null; onStep?: ((step: string) => void) | null;
};

// `Gallery` is the host's tab of pictures for the source drawer: ({picked, onToggle}) with each
// picture as {key, label, src}, src a URL or a File. Without it the drawer has no gallery tab.
// `onStep(name)` takes the person to another step ("pack" for the sheet, "animate" for its
// animations); without it the page only says where to go.
export function ComposeStage({ stage, onSaved, Gallery, onStep = null }: ComposeStageProps): JSX.Element {
  const composed = useComposeDoc(stage);
  const { data } = composed;
  if (!data) return <div class="stage"><Loading>{t("reading the set…")}</Loading></div>;
  if (!data.sheet) {
    return <div class="stage compose"><EmptyState needs title={t("a scene is made on a sheet")}
      action={onStep && <button type="button" class="btn filled" onClick={() => onStep("pack")}>{t("back to the sheet")}</button>}>{t("This set has no saved sheet yet. Save the sheet first; the layers then ride one of its animations, with its frames and timing as the game gets them.")}</EmptyState></div>;
  }
  return <ComposeEditor stage={stage} composed={composed} data={data} onSaved={onSaved} Gallery={Gallery} onStep={onStep} />;
}

type Composed = ReturnType<typeof useComposeDoc>;

// What the strip and the player show and hide, apart from the document: none of it is saved.
function useComposeView() {
  const [tool, setTool] = useState("move");
  const [scope, setScope] = useState("this");
  const [showPoints, setShowPoints] = useState(true);
  const [drawer, setDrawer] = useState<string | null>(null);
  // The strip's view: the row shown alone (alt+click an eye), the base hidden in the preview, the
  // strip folded, a row's menu and a name asked for.
  const [solo, setSolo] = useState<string | null>(null);
  const [isBaseHidden, setBaseHidden] = useState(false);
  const [isStripOpen, setStripOpen] = useState(true);
  const [menu, setMenu] = useState<{ id: string; at: { x: number; y: number } } | null>(null);
  const [nameAsk, setNameAsk] = useState<{ id: string; n: number } | null>(null);
  // The loop seams waved through ("it is fine"), by their from, to and difference.
  const [fine, setFine] = useState<Set<string>>(() => new Set());
  return {
    tool, setTool, scope, setScope, showPoints, setShowPoints, drawer, setDrawer, solo, setSolo,
    isBaseHidden, setBaseHidden, isStripOpen, setStripOpen, menu, setMenu, nameAsk, setNameAsk, fine, setFine,
  };
}

type View = ReturnType<typeof useComposeView>;

// The page's view, the playback, and the edits a layer takes, over a document that has a sheet.
function useComposeEditor(stage: ComposeStageInfo, composed: Composed, data: ComposeData) {
  const { doc, plan, knobs, commit, selected, setSelected } = composed;
  const view = useComposeView();
  // How the player is looked at: its view row (speed, zoom, onion skin, grid, behind), remembered.
  const viewing = useViewChoices("compose.view");
  const layout = data.plan;
  const playback = usePlayback(plan, layout, viewing.speed);
  const { position } = playback;
  const holds = useHolds(doc, data, knobs, commit);
  const layer = doc.layers.find((l) => l.id === selected) || null;
  const row = layer && layout ? (layout.layers[layer.id] || [])[position] || null : null;
  const placing = useLayerPlacing({ doc, data, layer, position, scope: view.scope, commit });
  const stackOptions = { doc, data, layer, commit, selected, setSelected, ...view };
  const sources = useLayerSources(stackOptions);
  const rowEdits = useLayerRows(stackOptions);
  const askName = (id: string) => view.setNameAsk({ id, n: Date.now() });
  useComposeKeys({
    layer, row, layout, position, canPlay: playback.order.length > 1, holds, placing,
    onRename: askName, onDuplicate: sources.duplicateOf, onFront: (id) => rowEdits.restack(toFront(doc.layers, id)),
    onPlay: () => playback.setPlaying((isPlaying) => !isPlaying),
  });
  return { view, viewing, layout, playback, holds, layer, row, placing, sources, rowEdits, askName };
}

type Editor = ReturnType<typeof useComposeEditor>;

type ComposeEditorProps = Omit<ComposeStageProps, "stage"> & { stage: ComposeStageInfo; composed: Composed; data: ComposeData };

function ComposeEditor({ stage, composed, data, onSaved, Gallery, onStep }: ComposeEditorProps): JSX.Element {
  const showBanner = useBanner();
  const editor = useComposeEditor(stage, composed, data);
  const { doc } = composed;
  const [isNaming, setNaming] = useState(false);
  const sheet = folderName(data.sheet).replace(/\.png$/i, "");
  // The new set opens, and edit is where it goes on.
  const makeSet = (name: string) => api.compose.makeSet(name).then((made) => {
    showBanner.done(t("{name} made, with its layers drawn on", { name: made.name }));
    if (onSaved) onSaved();
    if (onStep) onStep("edit");
    return made;
  });
  const { layout, view } = editor;
  const rows = stripRows({ layers: doc.layers, data, sheet, selected: composed.selected, isBaseHidden: view.isBaseHidden, v: stage.revision });
  return (
    <div class="stage compose">
      <ComposeHead stage={stage} composed={composed} data={data} sheet={sheet} onSave={() => setNaming(true)} />
      <ComposeKnobs composed={composed} data={data} sheet={sheet} layout={layout} onStep={onStep} />
      <div class="compose-body">
        <StripSide editor={editor} composed={composed} data={data} sheet={sheet} rows={rows} Gallery={Gallery} />
        <PreviewCard editor={editor} composed={composed} data={data} stage={stage} />
        <div class="card compose-inspector">
          <InspectorCard editor={editor} data={data} sheet={sheet} />
        </div>
      </div>
      {layout && <TimelineCard editor={editor} composed={composed} data={data} layout={layout} v={stage.revision} />}
      {view.menu && <LayerMenuAt editor={editor} doc={doc.layers} rows={rows} menu={view.menu} onSelect={composed.setSelected} />}
      {isNaming && <NameDialog title={t("a set of {sheet} with its layers", { sheet })} suggested label={t("set name")} max={SET_NAME_MAX}
        value={`${sheet}-layered`} yes={t("make the set")} onYes={makeSet} onClose={() => setNaming(false)} />}
    </div>
  );
}

type ComposeHeadProps = { stage: ComposeStageInfo; composed: Composed; data: ComposeData; sheet: string; onSave: () => void };

// The stage's heading: what the composed animation is, the save, and the sheet animation ridden.
function ComposeHead({ stage, composed, data, sheet, onSave }: ComposeHeadProps): JSX.Element {
  const { doc, plan, commit } = composed;
  const animations = data.base.animations;
  const count = plan
    ? [tn(plan.animate.played, "{n} position", "{n} positions"), `${plan.animate.total_ms} ms`,
      `${plan.animate.size[0]}×${plan.animate.size[1]}`, tn(doc.layers.length, "{n} layer", "{n} layers")].join(" · ")
    : tn(stage.count, "{n} frame", "{n} frames");
  return (
    <StageHead title={t("layers")} count={count} folder={stage.input}
      actions={<button type="button" class="btn filled" disabled={!plan} onClick={onSave}>{t("make a set of it…")}</button>}>
      {animations.length > 0 && <Select label={t("on {sheet} ›", { sheet })} title={t("the sheet animation the layers ride")}
        value={data.base.animation} options={animations.map((a) => [a.name, a.name, pace(a)])}
        onChange={(e) => commit({ ...doc, base: e.currentTarget.value })} />}
    </StageHead>
  );
}

type ComposeKnobsProps = {
  composed: Composed; data: ComposeData; sheet: string; layout: ComposeData["plan"]; onStep?: ((step: string) => void) | null;
};

// The timing: the sheet animation's own, or every frame timed here. The file's knobs are the
// preview file's, under the timeline.
function ComposeKnobs({ composed, data, sheet, layout, onStep }: ComposeKnobsProps): JSX.Element {
  const { knobs, setKnob } = composed;
  const holds = composed.doc.holds || {};
  const on = data.base.animation;
  const chosen = data.base.animations.find((a) => a.name === on) || null;
  const heldCount = Object.keys(holds).filter((p) => Number(p) < (layout ? layout.length : 0)).length;
  const heldNote = heldCount ? <> · <span class="compose-held">{tn(heldCount, "{n} position held here", "{n} positions held here")}</span></> : null;
  const set = <N extends keyof ComposeKnobs>(name: N, value: ComposeKnobs[N]) => setKnob(name, value);
  return (
    <div class="knobs">
      {chosen
        ? <div class="compose-timing">{t("timing")} <b>{t("{name}'s own", { name: on })} · {pace(chosen)} · {chosen.loop ? t("plays {n}×", { n: chosen.loop + 1 }) : t("loops")}</b>{heldNote}
            {onStep && <button type="button" class="btn text small" onClick={() => onStep("animate")}>{t("change it on the sheet →")}</button>}</div>
        : <OwnTiming knobs={knobs} set={set} sheet={sheet} heldNote={heldNote} onStep={onStep} />}
    </div>
  );
}

type OwnTimingProps = {
  knobs: ComposeKnobs; set: <N extends keyof ComposeKnobs>(name: N, value: ComposeKnobs[N]) => void; sheet: string;
  heldNote: JSX.Element | null; onStep?: ((step: string) => void) | null;
};

// On a base that is every frame of the sheet, the timing is this page's knobs.
function OwnTiming({ knobs, set, sheet, heldNote, onStep }: OwnTimingProps): JSX.Element {
  const isChecked = (event: Event) => (event.currentTarget as HTMLInputElement).checked;
  return (
    <>
      <NumberField label={t("fps")} min="0.1" step="0.5" value={knobs.fps}
        onInput={(e) => set("fps", e.currentTarget.value)} />
      <NumberField label={t("loop")} title={t("times to repeat, 0 for forever")} min="0" value={knobs.loop}
        onInput={(e) => set("loop", e.currentTarget.value)} />
      <Switch label={t("reverse")} checked={knobs.reverse} onChange={(e) => set("reverse", isChecked(e))} />
      <Switch label={t("boomerang")} checked={knobs.boomerang} onChange={(e) => set("boomerang", isChecked(e))} />
      <span class="compose-timing">{t("every frame of {sheet}, timed here", { sheet })}{heldNote}
        {onStep && <button type="button" class="btn text small" onClick={() => onStep("animate")}>{t("make an animation on the sheet →")}</button>}</span>
    </>
  );
}

type SideProps = {
  editor: Editor; composed: Composed; data: ComposeData; sheet: string; rows: LayerRowData[]; Gallery?: GalleryTab | null;
};

// The layers strip, its hint, and the source drawer under it.
function StripSide({ editor, composed, data, sheet, rows, Gallery }: SideProps): JSX.Element {
  const { view, layer, rowEdits, sources, placing } = editor;
  const { doc, setSelected } = composed;
  const isFull = doc.layers.length >= MAX_LAYERS;
  const hasShadow = doc.layers.some(isShadow);
  return (
    <div class="compose-side">
      <LayersStrip className="compose-layers" rows={rows} solo={view.solo} open={view.isStripOpen} onOpen={view.setStripOpen} nameAsk={view.nameAsk}
        addLabel={t("add a layer")} addTitle={t("add a layer…")} onAdd={() => { if (!isFull) view.setDrawer("add"); }}
        onPick={(id) => setSelected(id === BASE ? null : id)} onRename={rowEdits.rename} onToggle={rowEdits.toggle} onLock={rowEdits.lock}
        onSolo={(id) => view.setSolo((was) => (was === id ? null : id))}
        onMove={(from, to) => rowEdits.restack(moved(doc.layers, from, to))}
        onMenu={(id, at) => { if (id !== BASE) view.setMenu({ id, at }); }} onMore={(id, at) => view.setMenu({ id, at })}
        lockHint={t("not moved on the preview")}
        opacity={layer && {
          value: Math.round(layer.opacity ?? 100),
          title: t("how much of {name} shows, on every frame without a key of its own", { name: nameOf(layer) }),
          onInput: (e) => placing.patch({ opacity: Number(e.currentTarget.value) }),
        }}
        buttons={<><button type="button" class="btn tonal small" disabled={isFull} onClick={() => view.setDrawer("add")}>{t("+ layer")}</button>
          <button type="button" class="btn tonal small" disabled={isFull || hasShadow}
            title={hasShadow ? t("the base has its shadow") : t("a soft shadow drawn under the base's feet, no picture needed")}
            onClick={sources.addShadow}>{t("+ shadow")}</button></>} />
      {view.isStripOpen && <p class="note compose-strip-hint">{t("drag a row above or below the base · right-click for more")}</p>}
      {view.drawer && <SourceDrawer data={data} sheet={sheet} Gallery={Gallery} replacing={view.drawer === "replace"}
        onAdd={sources.attach} onClose={() => view.setDrawer(null)} />}
    </div>
  );
}

type PreviewProps = { editor: Editor; composed: Composed; data: ComposeData; stage: ComposeStageInfo };

// The preview: the player (a drop of pictures adds a layer), its view row and the tool.
function PreviewCard({ editor, composed, data, stage }: PreviewProps): JSX.Element {
  const { view, viewing, layout, playback, layer, placing, sources } = editor;
  const { doc, plan, knobs, selected } = composed;
  const [isDropping, setDropping] = useState(false);
  const { position } = playback;
  const notes = [...(layout ? layout.notes : []), ...(plan ? plan.animate.notes : [])];
  const dropped = (event: DragEvent) => {
    event.preventDefault();
    setDropping(false);
    const pictures = filesOf(event.dataTransfer!.files); // a drop always carries its transfer
    if (pictures.length) sources.attach({ kind: "images", pictures, point: "" });
  };
  return (
    <div class="card compose-main">
      <PreviewLabel view={view} layer={layer} doc={doc.layers} format={knobs.format} />
      <div class={"cp-drop" + (isDropping ? " over" : "")}
        onDragOver={(e) => { if (dragsFiles(e)) { e.preventDefault(); setDropping(true); } }}
        onDragLeave={() => setDropping(false)} onDrop={dropped}>
        <ComposePlayer layout={layout} base={data.base} layers={doc.layers} selected={selected}
          solo={view.solo} baseHidden={view.isBaseHidden}
          position={position} tool={view.tool} onPlace={placing.place} onTurn={(id, rot) => placing.place(id, { rot })}
          showPoints={view.showPoints} resample={knobs.resample} v={stage.revision}
          view={viewing} before={playback.before} />
      </div>
      <PreviewBar editor={editor} canPlay={!!plan && playback.order.length > 1} />
      <p class="note compose-hint">{layer
        ? layer.lock
          ? t("{name} is locked: unlock it in the layers to move it here", { name: nameOf(layer) })
          : t("drag to move it on this frame (or turn it, with the turn tool) · arrows nudge, shift 5 px · Del follows the hand again · ctrl+d copies the previous frame")
        : t("add a layer, or drop a picture here, to begin")}</p>
      {notes.length ? <div class="notes">{notes.map((note) => <p class="note">{note}</p>)}</div> : null}
    </div>
  );
}

// The player's view row (the sheet's, V1), with showing the point and what a drag does at its end.
function PreviewBar({ editor, canPlay }: { editor: Editor; canPlay: boolean }): JSX.Element {
  const { view, viewing, playback } = editor;
  const { order, at, isPlaying, setPlaying } = playback;
  const extra = (
    <>
      <Switch label={t("show the point")} checked={view.showPoints} onChange={(e) => view.setShowPoints((e.currentTarget as HTMLInputElement).checked)} />
      <span class="grow"></span>
      <Segmented label={t("what dragging on the preview does")} value={view.tool} onChange={view.setTool}
        options={[["move", t("move")], ["turn", t("turn")]]} />
    </>
  );
  return <ViewBar className="compose-controls" view={viewing} playing={isPlaying} onToggle={() => setPlaying((p) => !p)} onStep={playback.step}
    disabled={!canPlay} counter={<>{order.length ? at + 1 : 0} / {order.length}</>} extra={extra} />;
}

type TimelineCardProps = { editor: Editor; composed: Composed; data: ComposeData; layout: ComposeLayout; v?: string | null };

// What plays (the sheet's timeline, from the plan's `animate`), the per-layer timeline under it, the
// hold of the position in view, and the loop seam. The pictures are the base's frames: the server
// keeps no small picture of a composed one.
function TimelineCard({ editor, composed, data, layout, v }: TimelineCardProps): JSX.Element {
  const { playback, holds, placing } = editor;
  const animate = composed.plan && composed.plan.animate;
  const thumbOf = (p: number) => api.compose.baseThumbUrl(layout.base[p] ?? 0, 96, v);
  return (
    <div class="card compose-timeline">
      <div class="card-label">{tn(layout.length, "timeline · {n} position", "timeline · {n} positions")}</div>
      {animate && animate.order.length > 0 && <PlayedSequence plan={animate} position={playback.at} thumbOf={thumbOf}
        onSeek={playback.seekPlayed} held={(i) => String(animate.order[i]) in holds.holds} />}
      <Timeline layout={layout} layer={editor.layer} position={playback.position}
        ms={holds.msAt} held={(p) => String(p) in holds.holds} onSeek={playback.seek}
        onOrder={placing.orderAt} v={v} />
      <HoldRow holding={holds.holdingAt(playback.position)}
        title={t("hold this position longer in the composed animation only; empty plays it as the base does")} />
      <ComposeSeam editor={editor} composed={composed} data={data} thumbOf={thumbOf} />
    </div>
  );
}

// The plan's seam when the loop jumps, whole.
function seamOf(plan: Composed["plan"]): Seam | null {
  const raw = plan && plan.animate.seam;
  if (!raw || !raw.jumps || raw.from == null || raw.to == null) return null;
  return { from: raw.from, to: raw.to, difference: raw.difference ?? 0, typical: raw.typical ?? 0, jumps: true };
}

type ComposeSeamProps = { editor: Editor; composed: Composed; data: ComposeData; thumbOf: (p: number) => string };

// The loop's seam between composed positions, unless it was waved through; there and back only
// where the scene times its frames itself (a base that is every frame of the sheet).
function ComposeSeam({ editor, composed, data, thumbOf }: ComposeSeamProps): JSX.Element | null {
  const { view, playback } = editor;
  const seam = seamOf(composed.plan);
  if (!seam) return null;
  const key = `${seam.from}-${seam.to}-${seam.difference}`;
  if (view.fine.has(key)) return null;
  const isTimedHere = !data.base.animations.some((a) => a.name === data.base.animation);
  return <SeamCard seam={seam} thumbOf={thumbOf} positions
    onShow={() => playback.seekPlayed(playback.order.length - 1)}
    onBoomerang={isTimedHere ? () => composed.setKnob("boomerang", true) : null}
    onFine={() => view.setFine((now) => new Set([...now, key]))} />;
}

type PreviewLabelProps = { view: View; layer: Layer | null; doc: Layer[]; format: string };

// The preview's label: the format, the layer selected, and the row shown alone.
function PreviewLabel({ view, layer, doc, format }: PreviewLabelProps): JSX.Element {
  const { solo, setSolo } = view;
  const soloName = solo === BASE ? t("base") : solo && nameOf(doc.find((l) => l.id === solo) || { id: solo });
  return (
    <div class="card-label">{t("preview · {format}", { format })}{layer ? ` · ${t("{name} selected", { name: nameOf(layer) })}` : ""}
      {soloName && <> · <span class="compose-solo">{t("showing only {name}", { name: soloName })}</span>
        <button type="button" class="btn text small" onClick={() => setSolo(null)}>{t("show all")}</button></>}</div>
  );
}

type InspectorCardProps = { editor: Editor; data: ComposeData; sheet: string };

// The selected layer's inspector, or what selecting one does.
function InspectorCard({ editor, data, sheet }: InspectorCardProps): JSX.Element {
  const { layer, row, view, playback, placing, sources } = editor;
  if (!layer) return <p class="note">{t("select a layer to set where it is held and how it moves")}</p>;
  const { position } = playback;
  const at = layer.pin[String(position)];
  const count = framesOf(layer, data.sets.find((s) => s.name === layer.set) || { count: 1 });
  const shown = at === null ? "hidden" : String(at ?? Math.min(position, count - 1));
  return <Inspector layer={layer} data={data} sheet={sheet} row={row} position={position}
    scope={view.scope} onScope={view.setScope} onPatch={placing.patch} onKey={(change) => placing.place(layer.id, change)}
    onClearKey={placing.clearKey} onRemove={() => sources.remove(layer.id)} onPin={placing.pin} onWindow={placing.setWindow}
    onReplace={() => view.setDrawer("replace")}
    onDuplicate={() => sources.duplicateOf(layer.id)}
    shown={shown} />;
}

type LayerMenuAtProps = {
  editor: Editor; doc: Layer[]; rows: LayerRowData[]; menu: { id: string; at: { x: number; y: number } }; onSelect: (id: string) => void;
};

// A row's right-click menu, at the pointer.
function LayerMenuAt({ editor, doc, rows, menu, onSelect }: LayerMenuAtProps): JSX.Element {
  const { view, rowEdits, sources, askName } = editor;
  const target = doc.find((l) => l.id === menu.id);
  const built = target
    ? layerMenu({ target, rows, isFull: doc.length >= MAX_LAYERS, solo: view.solo, actions: {
        rename: askName, duplicate: sources.duplicateOf,
        replace: (id) => { onSelect(id); view.setDrawer("replace"); },
        toFront: (id) => rowEdits.restack(toFront(doc, id)), behind: (id) => rowEdits.restack(behindBase(doc, id)),
        solo: (id) => view.setSolo((was) => (was === id ? null : id)), remove: (id) => sources.remove(id),
      } })
    : { label: t("layer menu"), items: [] };
  return <ContextMenu at={menu.at} {...built} onClose={() => view.setMenu(null)}
    onPick={(id) => { const item = menuRun(built, id); if (item) item.run(); }} />;
}

// Compose's inspector: the selected layer's set, the point it rides, its place on the frame in
// view and how its own frames line up with the base's. Each change comes up as a patch of the
// layer, or as a key on the frames the scope reaches (see compose_model.ts).

import type { JSX } from "preact";
import { Pills } from "./edit/pills.js";
import { FrameStrip } from "./compose_strip.js";
import { framesOf, isShadow, nameOf, offsetOf, sourceLabel } from "./compose_model.js";
import type { ComposeData, ComposeSet, Layer, LayerKey, PlanRow } from "./compose_model.js";
import { NumberField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Switch } from "../../ui/toggles.js";

const MODES: Segment[] = [["time", "own timing"], ["fit", "fit"], ["runs", "runs"], ["once", "once"], ["pin", "pin"]];
const SCOPES: Segment[] = [["this", "this frame"], ["from", "from here"], ["all", "all frames"]];
const MISSING: Segment[] = [["hold", "stay"], ["interpolate", "work out"], ["hide", "hide"]];
const BLENDS: Segment[] = [["normal", "normal"], ["add", "add"], ["multiply", "multiply"]];
const BLEND_HINT: Record<string, string> = {
  normal: "it covers what is under it",
  add: "its light is added to what is under it: a glow, a spark, fire",
  multiply: "it darkens what is under it: a shade, a stain",
};
const MODE_HINT: Record<string, string> = {
  time: "it plays at its own milliseconds against the base's (a sheet animation's; others run a frame a position)",
  fit: "its frames are spread over the base's",
  runs: "it cycles on its own; the file is as long as it takes to line up again",
  once: "it plays once from a position, then rests",
  pin: "each position names the frame it shows",
};

const number = (value: string): number | null => (value === "" || Number.isNaN(Number(value)) ? null : Number(value));
// What a field's input hears: its typed text.
type Typed = { currentTarget: { value: string } };
// The typed number, when it is one.
const typedNumber = (event: Typed): number | null => number(event.currentTarget.value);
// A switch's input, checked or not.
const isChecked = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

type Patch = (change: Partial<Layer>) => void;

type InspectorProps = {
  layer: Layer; data: ComposeData; sheet: string; row: PlanRow | null; position: number; scope: string;
  onScope: (scope: string) => void; onPatch: Patch; onKey: (change: LayerKey) => void; onClearKey: () => void;
  onRemove: () => void; shown: string; onPin: (value: string) => void; onWindow: (first: number, last: number) => void;
  onReplace: () => void; onDuplicate: () => void;
};

export function Inspector(props: InspectorProps): JSX.Element {
  return isShadow(props.layer) ? <ShadowInspector {...props} /> : <LayerInspector {...props} />;
}

type OffsetFieldProps = { name: "dx" | "dy" | "rot"; value: number; onKey: (change: LayerKey) => void };

// One number of the layer's placement, keyed on the frames the scope reaches.
function OffsetField({ name, value, onKey }: OffsetFieldProps): JSX.Element {
  const isTurn = name === "rot";
  return <NumberField label={isTurn ? "turn" : name}
    title={isTurn ? "degrees, clockwise, about its grip" : `pixels from the point, ${name === "dx" ? "right" : "down"}`}
    step={isTurn ? 5 : 1} value={value}
    onInput={(e) => { const n = typedNumber(e); if (n !== null) onKey({ [name]: n }); }} />;
}

type LookProps = { layer: Layer; row: PlanRow | null; onPatch: Patch; onKey: (change: LayerKey) => void };

// How it is laid on what is under it; its opacity is keyed like its place, by the scope.
function Look({ layer, row, onPatch, onKey }: LookProps): JSX.Element {
  const blend = layer.blend || "normal";
  return (
    <>
      <div class="ci-sec"><b>look</b><span class="count">{row ? `${Math.round(row.opacity ?? 100)}% · ${blend}` : ""}</span></div>
      {!isShadow(layer) && <><Pills label="blend" value={blend} options={BLENDS} onPick={(picked: string) => onPatch({ blend: picked })} />
        <span class="ci-hint">{BLEND_HINT[blend]}</span></>}
      <div class="ci-fields">
        <NumberField label="opacity %" title="how much of it shows, on the frames the scope reaches" min="0" max="100" step="5"
          value={row ? Math.round(row.opacity ?? 100) : layer.opacity ?? 100}
          onInput={(e) => { const n = typedNumber(e); if (n !== null) onKey({ opacity: Math.max(0, Math.min(100, n)) }); }} />
      </div>
    </>
  );
}

// A shadow's inspector: its size, softness and shrink, its look and its place under the feet.
function ShadowInspector({ layer, row, scope, onScope, onPatch, onKey, onClearKey, onRemove }: InspectorProps): JSX.Element {
  const isKeyed = !!row && row.keyed;
  const here = offsetOf(row);
  return (
    <div class="ci">
      <div class="ci-head">
        <b>{nameOf(layer)}</b>
        <span class="ci-actions"><button class="btn text small" onClick={onRemove}>remove</button></span>
      </div>
      <div class="ci-sec"><b>shadow</b><span class="count">under the base's pivot</span></div>
      <div class="ci-fields">
        <NumberField label="size %" title="its width against what the base draws" min="10" max="400" step="5" value={layer.size}
          onInput={(e) => { const n = typedNumber(e); if (n) onPatch({ size: Math.max(10, Math.min(400, n)) }); }} />
        <NumberField label="softness px" title="how far its edge is blurred" min="0" max="64" value={layer.softness}
          onInput={(e) => { const n = typedNumber(e); if (n !== null) onPatch({ softness: Math.max(0, Math.min(64, n)) }); }} />
      </div>
      <Switch label="shrink as the pivot rises" checked={!!layer.shrink} onChange={(e) => onPatch({ shrink: isChecked(e) })} />
      <span class="ci-hint">it stays on the ground line of the lowest frame; a jump makes it smaller</span>
      <Look layer={layer} row={row} onPatch={onPatch} onKey={onKey} />
      <div class="ci-sec"><b>place</b><span class="count">{isKeyed ? "moved on this frame" : "under the feet"}</span></div>
      <div class="ci-fields"><OffsetField name="dx" value={here.dx} onKey={onKey} /><OffsetField name="dy" value={here.dy} onKey={onKey} /></div>
      <Pills label="apply to" value={scope} options={SCOPES} onPick={onScope} />
      <div class="ci-fields">
        <button class="btn tonal small" disabled={!isKeyed} onClick={onClearKey}>back under the feet</button>
      </div>
    </div>
  );
}

// A layer of pictures: its set, the point it rides, its place, its look and its timing.
function LayerInspector(props: InspectorProps): JSX.Element {
  const { layer, data, sheet, onPatch, onRemove, onReplace, onDuplicate } = props;
  const set = data.sets.find((entry) => entry.name === layer.set);
  const sets = data.sets.map((entry): [string, string] => [entry.name, sourceLabel(entry.name, sheet)]);
  return (
    <div class="ci">
      <div class="ci-head">
        <b>{nameOf(layer)}</b>
        <span class="ci-actions">
          <button class="btn text small" title="a copy with the same keys" onClick={onDuplicate}>duplicate</button>
          <button class="btn text small" title="pick other pictures; its point and keys stay" onClick={onReplace}>replace</button>
          <button class="btn text small" onClick={onRemove}>remove</button>
        </span>
      </div>
      <Select label="its set" value={layer.set} options={sets}
        onChange={(e) => onPatch({ set: e.currentTarget.value, start: 0, pin: {}, use: undefined })} />
      <AttachSection {...props} set={set} />
      <PlaceSection {...props} />
      <Look layer={layer} row={props.row} onPatch={onPatch} onKey={props.onKey} />
      <TimingSection {...props} set={set} />
    </div>
  );
}

type WithSet = InspectorProps & { set: ComposeSet | undefined };

// The point of the base it rides, its own grip, and what it does where the base has no point.
function AttachSection({ layer, data, row, set, onPatch }: WithSet): JSX.Element {
  const points = data.base.points;
  return (
    <>
      <div class="ci-sec"><b>attach</b><span class={"count" + (row && row.missing ? " warn" : "")}>
        {points.includes(layer.to) ? "" : `the base has no ${layer.to} point`}</span></div>
      <Select label="to point" title="a point placed on the base in edit's anchors tool"
        value={layer.to} options={points.length ? points : [layer.to]}
        onChange={(e) => onPatch({ to: e.currentTarget.value })} />
      <Select label="its grip" title="the pivot of its frames, or a point of its own"
        value={layer.grip} options={["pivot", ...((set && set.points) || [])]}
        onChange={(e) => onPatch({ grip: e.currentTarget.value })} />
      <Pills label="no point" value={layer.missing} options={MISSING} onPick={(missing: string) => onPatch({ missing })} />
    </>
  );
}

// Where it stands on the frame in view, which frames that reaches, its side of the base and flip.
function PlaceSection({ layer, row, scope, onScope, onPatch, onKey, onClearKey }: InspectorProps): JSX.Element {
  const isKeyed = !!row && row.keyed;
  const here = offsetOf(row);
  return (
    <>
      <div class="ci-sec"><b>place</b><span class="count">{isKeyed ? "moved on this frame" : "follows the hand"}</span></div>
      <div class="ci-fields">
        <OffsetField name="dx" value={here.dx} onKey={onKey} /><OffsetField name="dy" value={here.dy} onKey={onKey} />
        <OffsetField name="rot" value={here.rot} onKey={onKey} />
      </div>
      <Pills label="apply to" value={scope} options={SCOPES} onPick={onScope} />
      <Pills label="order" value={row ? row.z : layer.order}
        options={[["front", "in front"], ["behind", "behind"]]} onPick={(z: LayerKey["z"]) => onKey({ z })} />
      <div class="ci-fields">
        <Switch label="flip" checked={layer.flip} onChange={(e) => onPatch({ flip: isChecked(e) })} />
        <button class="btn tonal small" disabled={!isKeyed} onClick={onClearKey}>follow the hand</button>
      </div>
      <Pills label="between keys" value={layer.between}
        options={[["hold", "hold"], ["linear", "linear"], ["ease", "ease"]]} onPick={(between: string) => onPatch({ between })} />
    </>
  );
}

// Which of its own frames it draws, and how they line up with the base's.
function TimingSection({ layer, set, position, shown, onPatch, onPin, onWindow }: WithSet): JSX.Element {
  return (
    <>
      <div class="ci-sec"><b>its timing</b><span class="count">{set ? `${framesOf(layer, set)} of ${set.count} frames` : ""}</span></div>
      {set && set.count > 1 && <FrameStrip set={set.name} count={set.count}
        range={layer.use || [0, set.count - 1]} onRange={onWindow} />}
      <Pills label="mode" value={layer.mode} options={MODES} onPick={(mode: string) => onPatch({ mode })} />
      <span class="ci-hint">{MODE_HINT[layer.mode]}</span>
      {(layer.mode === "runs" || layer.mode === "time") && <div class="ci-fields">
        <NumberField label="speed" min="0.1" step="0.5" value={layer.speed}
          onInput={(e) => { const n = typedNumber(e); if (n) onPatch({ speed: n }); }} />
        <NumberField label="starts at" min="0" value={layer.start}
          onInput={(e) => { const n = typedNumber(e); if (n !== null) onPatch({ start: n }); }} />
      </div>}
      {layer.mode === "once" && <div class="ci-fields">
        <NumberField label="from position" min="0" value={layer.at}
          onInput={(e) => { const n = typedNumber(e); if (n !== null) onPatch({ at: n }); }} />
        <Select label="before" value={layer.before} options={["first", "hidden"]}
          onChange={(e) => onPatch({ before: e.currentTarget.value })} />
        <Select label="after" value={layer.after} options={["last", "first", "hidden"]}
          onChange={(e) => onPatch({ after: e.currentTarget.value })} />
      </div>}
      {layer.mode === "pin" && <Select label={`position ${position} shows`} value={shown}
        options={["hidden", ...Array.from({ length: framesOf(layer, set) }, (_, n) => String(n))]}
        onChange={(e) => onPin(e.currentTarget.value)} />}
    </>
  );
}

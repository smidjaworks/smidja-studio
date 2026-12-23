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
import { clamp } from "../../lib/format.js";
import { t, tw, w } from "../../lib/i18n.js";

const MODES: [string, string][] = [["time", w("own timing")], ["fit", w("fit")], ["runs", w("runs")], ["once", w("once")], ["pin", w("pin")]];
const SCOPES: [string, string][] = [["this", w("this frame")], ["from", w("from here")], ["all", w("all frames")]];
const MISSING: [string, string][] = [["hold", w("stay")], ["interpolate", w("work out")], ["hide", w("hide")]];
const BLENDS: [string, string][] = [["normal", w("normal")], ["add", w("add")], ["multiply", w("multiply")]];
const BLEND_HINT: Record<string, string> = {
  normal: w("it covers what is under it"),
  add: w("its light is added to what is under it: a glow, a spark, fire"),
  multiply: w("it darkens what is under it: a shade, a stain"),
};
const MODE_HINT: Record<string, string> = {
  time: w("it plays at its own milliseconds against the base's (a sheet animation's; others run a frame a position)"),
  fit: w("its frames are spread over the base's"),
  runs: w("it cycles on its own; the file is as long as it takes to line up again"),
  once: w("it plays once from a position, then rests"),
  pin: w("each position names the frame it shows"),
};
// A list's choices with their words in the page's language.
const inWords = (list: [string, string][]): Segment[] => list.map(([id, label]) => [id, tw(label)]);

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
  return <NumberField label={isTurn ? t("turn") : name}
    title={isTurn ? t("degrees, clockwise, about its grip") : name === "dx" ? t("pixels from the point, right") : t("pixels from the point, down")}
    step={isTurn ? 5 : 1} value={value}
    onInput={(e) => { const n = typedNumber(e); if (n !== null) onKey({ [name]: n }); }} />;
}

type LookProps = { layer: Layer; row: PlanRow | null; onPatch: Patch; onKey: (change: LayerKey) => void };

// How it is laid on what is under it; its opacity is keyed like its place, by the scope.
function Look({ layer, row, onPatch, onKey }: LookProps): JSX.Element {
  const blend = layer.blend || "normal";
  return (
    <>
      <div class="ci-sec"><b>{t("look")}</b><span class="count">{row ? `${Math.round(row.opacity ?? 100)}% · ${blend}` : ""}</span></div>
      {!isShadow(layer) && <><Pills label={t("blend")} value={blend} options={inWords(BLENDS)} onPick={(picked: string) => onPatch({ blend: picked })} />
        <span class="ci-hint">{tw(BLEND_HINT[blend])}</span></>}
      <div class="ci-fields">
        <NumberField label={t("opacity %")} title={t("how much of it shows, on the frames the scope reaches")} min="0" max="100" step="5"
          value={row ? Math.round(row.opacity ?? 100) : layer.opacity ?? 100}
          onInput={(e) => { const n = typedNumber(e); if (n !== null) onKey({ opacity: clamp(n, 0, 100) }); }} />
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
        <span class="ci-actions"><button type="button" class="btn text small" onClick={onRemove}>{t("remove")}</button></span>
      </div>
      <div class="ci-sec"><b>{t("shadow")}</b><span class="count">{t("under the base's pivot")}</span></div>
      <div class="ci-fields">
        <NumberField label={t("size %")} title={t("its width against what the base draws")} min="10" max="400" step="5" value={layer.size}
          onInput={(e) => { const n = typedNumber(e); if (n) onPatch({ size: clamp(n, 10, 400) }); }} />
        <NumberField label={t("softness px")} title={t("how far its edge is blurred")} min="0" max="64" value={layer.softness}
          onInput={(e) => { const n = typedNumber(e); if (n !== null) onPatch({ softness: clamp(n, 0, 64) }); }} />
      </div>
      <Switch label={t("shrink as the pivot rises")} checked={!!layer.shrink} onChange={(e) => onPatch({ shrink: isChecked(e) })} />
      <span class="ci-hint">{t("it stays on the ground line of the lowest frame; a jump makes it smaller")}</span>
      <Look layer={layer} row={row} onPatch={onPatch} onKey={onKey} />
      <div class="ci-sec"><b>{t("place")}</b><span class="count">{isKeyed ? t("moved on this frame") : t("under the feet")}</span></div>
      <div class="ci-fields"><OffsetField name="dx" value={here.dx} onKey={onKey} /><OffsetField name="dy" value={here.dy} onKey={onKey} /></div>
      <Pills label={t("apply to")} value={scope} options={inWords(SCOPES)} onPick={onScope} />
      <div class="ci-fields">
        <button type="button" class="btn tonal small" disabled={!isKeyed} onClick={onClearKey}>{t("back under the feet")}</button>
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
          <button type="button" class="btn text small" title={t("a copy with the same keys")} onClick={onDuplicate}>{t("duplicate")}</button>
          <button type="button" class="btn text small" title={t("pick other pictures; its point and keys stay")} onClick={onReplace}>{t("replace")}</button>
          <button type="button" class="btn text small" onClick={onRemove}>{t("remove")}</button>
        </span>
      </div>
      <Select label={t("its set")} value={layer.set} options={sets}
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
      <div class="ci-sec"><b>{t("attach")}</b><span class={"count" + (row && row.missing ? " warn" : "")}>
        {points.includes(layer.to) ? "" : t("the base has no {point} point", { point: layer.to })}</span></div>
      <Select label={t("to point")} title={t("a point placed on the base in edit's anchors tool")}
        value={layer.to} options={points.length ? points : [layer.to]}
        onChange={(e) => onPatch({ to: e.currentTarget.value })} />
      <Select label={t("its grip")} title={t("the pivot of its frames, or a point of its own")}
        value={layer.grip} options={["pivot", ...((set && set.points) || [])]}
        onChange={(e) => onPatch({ grip: e.currentTarget.value })} />
      <Pills label={t("no point")} value={layer.missing} options={inWords(MISSING)} onPick={(missing: string) => onPatch({ missing })} />
    </>
  );
}

// Where it stands on the frame in view, which frames that reaches, its side of the base and flip.
function PlaceSection({ layer, row, scope, onScope, onPatch, onKey, onClearKey }: InspectorProps): JSX.Element {
  const isKeyed = !!row && row.keyed;
  const here = offsetOf(row);
  return (
    <>
      <div class="ci-sec"><b>{t("place")}</b><span class="count">{isKeyed ? t("moved on this frame") : t("follows the hand")}</span></div>
      <div class="ci-fields">
        <OffsetField name="dx" value={here.dx} onKey={onKey} /><OffsetField name="dy" value={here.dy} onKey={onKey} />
        <OffsetField name="rot" value={here.rot} onKey={onKey} />
      </div>
      <Pills label={t("apply to")} value={scope} options={inWords(SCOPES)} onPick={onScope} />
      <Pills label={t("order")} value={row ? row.z : layer.order}
        options={[["front", t("in front")], ["behind", t("behind")]]} onPick={(z: LayerKey["z"]) => onKey({ z })} />
      <div class="ci-fields">
        <Switch label={t("flip")} checked={layer.flip} onChange={(e) => onPatch({ flip: isChecked(e) })} />
        <button type="button" class="btn tonal small" disabled={!isKeyed} onClick={onClearKey}>{t("follow the hand")}</button>
      </div>
      <Pills label={t("between keys")} value={layer.between}
        options={[["hold", "hold"], ["linear", "linear"], ["ease", "ease"]]} onPick={(between: string) => onPatch({ between })} />
    </>
  );
}

// Which of its own frames it draws, and how they line up with the base's.
function TimingSection({ layer, set, position, shown, onPatch, onPin, onWindow }: WithSet): JSX.Element {
  return (
    <>
      <div class="ci-sec"><b>{t("its timing")}</b><span class="count">{set ? t("{n} of {count} frames", { n: framesOf(layer, set), count: set.count }) : ""}</span></div>
      {set && set.count > 1 && <FrameStrip set={set.name} count={set.count}
        range={layer.use || [0, set.count - 1]} onRange={onWindow} />}
      <Pills label={t("mode")} value={layer.mode} options={inWords(MODES)} onPick={(mode: string) => onPatch({ mode })} />
      <span class="ci-hint">{tw(MODE_HINT[layer.mode])}</span>
      {(layer.mode === "runs" || layer.mode === "time") && <div class="ci-fields">
        <NumberField label={t("speed")} min="0.1" step="0.5" value={layer.speed}
          onInput={(e) => { const n = typedNumber(e); if (n) onPatch({ speed: n }); }} />
        <NumberField label={t("starts at")} min="0" value={layer.start}
          onInput={(e) => { const n = typedNumber(e); if (n !== null) onPatch({ start: n }); }} />
      </div>}
      {layer.mode === "once" && <div class="ci-fields">
        <NumberField label={t("from position")} min="1" value={layer.at + 1}
          onInput={(e) => { const n = typedNumber(e); if (n !== null && n >= 1) onPatch({ at: n - 1 }); }} />
        <Select label={t("before")} value={layer.before} options={["first", "hidden"]}
          onChange={(e) => onPatch({ before: e.currentTarget.value })} />
        <Select label={t("after")} value={layer.after} options={["last", "first", "hidden"]}
          onChange={(e) => onPatch({ after: e.currentTarget.value })} />
      </div>}
      {layer.mode === "pin" && <Select label={t("position {n} shows", { n: position + 1 })} value={shown}
        options={[["hidden", t("hidden")] as [string, string], ...Array.from({ length: framesOf(layer, set) }, (_, n): [string, string] => [String(n), t("frame {n}", { n: n + 1 })])]}
        onChange={(e) => onPin(e.currentTarget.value)} />}
    </>
  );
}

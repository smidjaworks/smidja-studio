// The level editor's right-hand side (editor.tsx): what is selected, inspected and changed there (a
// character's sprite, a marker, a prop, a background layer with its seam check, or the level's own
// numbers when nothing is), and the drawer that adds a character. A tile layer's is tile_inspector.tsx.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { Drawer } from "../../ui/drawer.js";
import { EmptyState, GoTo, Loading } from "../../ui/empty.js";
import * as api from "../../lib/api.js";
import { checkedOf } from "./model.js";
import type { Layer, Level, LevelPatch, Marker, Prop, Slot, Sprite } from "./model.js";

type NumberKey = "w" | "h" | "view_w" | "view_h" | "tile" | "actor_h";
const NUMBERS: [NumberKey, string, number, number, number][] = [
  ["w", "width", 16, 65536, 16], ["h", "height", 16, 65536, 16], ["view_w", "camera width", 16, 8192, 16],
  ["view_h", "camera height", 16, 8192, 16], ["tile", "tile", 4, 256, 1], ["actor_h", "a character stands", 4, 2048, 1],
];
export const STATUS_WORDS: Record<string, string> = { approved: "approved", needs_review: "review", in_progress: "in progress", planned: "planned", missing: "missing" };
const statusOf = (status: string): string => STATUS_WORDS[status] || status;
const slotLabel = (slot: Slot): string => `${slot.owner} · ${slot.animation}${slot.direction ? ` · ${slot.direction}` : ""}`;
// A number typed into a field, or null while it is not one yet.
export const typed = (text: string): number | null => (String(text).trim() === "" || Number.isNaN(Number(text)) ? null : Number(text));

// A field's number, passed up as `key` once it is one.
const numberTo = <T,>(onChange: (patch: Partial<T>) => void) => (key: keyof T): InputHandler => (e) => {
  const value = typed(e.currentTarget.value);
  if (value !== null) onChange({ [key]: value } as Partial<T>); // one of T's number fields
};

// A slot's first frame, fitted into a 40 px square.
function SlotPicture({ slot }: { slot: Slot }): JSX.Element | null {
  const draw = slot.draw;
  if (!draw) return null;
  const frame = draw.frames[0];
  const scale = 40 / Math.max(frame.w, frame.h);
  return <span style={`width:${frame.w * scale}px;height:${frame.h * scale}px;background-image:url("${draw.image}");` +
    `background-size:${(draw.sheet_w ?? 0) * scale}px ${(draw.sheet_h ?? 0) * scale}px;background-position:${-frame.x * scale}px ${-frame.y * scale}px`}></span>;
}

type SlotDrawerProps = { slots: Slot[]; onPick: (slot: Slot) => void; onClose: () => void };

export function SlotDrawer({ slots, onPick, onClose }: SlotDrawerProps): JSX.Element {
  return (
    <Drawer title="add a character or NPC" hint="every slot of the catalog that has a sheet; it stays a pointer to the slot"
      label="add a character" onClose={onClose}>
      {slots.length === 0
        ? <EmptyState inline needs title="needs a character with a sheet" action={<GoTo href="#/catalog">catalog</GoTo>}>A
            pack or animate save of a slot's frame set gives it one, or assign a kept sheet to it in the catalog.</EmptyState>
        : <div class="lv-slots">{slots.map((slot) => <button type="button" key={slot.id} class="lv-slot" onClick={() => onPick(slot)}>
            <span class="lv-slot-pic">{slot.draw && <SlotPicture slot={slot} />}</span>
            <span class="lv-slot-text"><b>{slot.owner}</b><span class="hint">{slot.animation}{slot.direction ? ` · ${slot.direction}` : ""}</span></span>
            <span class={"chip" + (slot.status === "approved" ? " ok" : " warn")}>{statusOf(slot.status)}</span>
          </button>)}</div>}
    </Drawer>
  );
}

type SpriteInspectorProps = { sprite: Sprite; slot: Slot | null; slots: Slot[]; onChange: (patch: Partial<Sprite>) => void; onRemove: () => void };

export function SpriteInspector({ sprite, slot, slots, onChange, onRemove }: SpriteInspectorProps): JSX.Element {
  const options = slots.map((each) => ({ value: each.id, label: slotLabel(each), detail: statusOf(each.status) }));
  if (sprite.animation_id && !slots.some((each) => each.id === sprite.animation_id) && slot) options.unshift({ value: slot.id, label: slotLabel(slot), detail: "no sheet" });
  const num = numberTo<Sprite>(onChange);
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head"><b>{sprite.name || slot?.owner || "sprite"}</b>
        <span class="hint">{slot ? `${slot.owner_kind} · ${statusOf(slot.status)}` : "its slot is gone"}</span></div>
      <div class="knob"><span class="knob-label">slot</span>
        <SelectBox label="slot" value={sprite.animation_id || ""} options={options} placeholder="choose a slot…"
          onChange={(e) => onChange({ animation_id: e.currentTarget.value || null })} /></div>
      <TextField label="name in the game" value={sprite.name} placeholder={slot?.owner || ""}
        onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <div class="lv-form-row">
        <NumberField label="x" unit="px" min={0} value={String(sprite.x)} onInput={num("x")} />
        <NumberField label="y" unit="px" min={0} value={String(sprite.y)} onInput={num("y")} />
      </div>
      <NumberField label="scale" min={0.05} max={20} step={0.05} value={String(sprite.scale)} onInput={num("scale")} />
      <Switch label="flip" checked={sprite.flip} onChange={(e) => onChange({ flip: checkedOf(e) })} />
      {slot && slot.status !== "approved" && <p class="hint warn">This slot is {statusOf(slot.status)}: only approved slots go to the game.</p>}
      {slot && !slot.draw && <p class="hint warn">This slot has no sheet yet, so it is drawn as a box.</p>}
      <button type="button" class="btn text danger" onClick={onRemove}>remove from the level</button>
    </div>
  );
}

type MarkerInspectorProps = { marker: Marker; onChange: (patch: Partial<Marker>) => void; onRemove: () => void };

export function MarkerInspector({ marker, onChange, onRemove }: MarkerInspectorProps): JSX.Element {
  const num = numberTo<Marker>(onChange);
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head"><b>{marker.name}</b><span class="hint">a marker: a point the game looks up by name</span></div>
      <TextField label="name" value={marker.name} onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <div class="lv-form-row">
        <NumberField label="x" unit="px" min={0} value={String(marker.x)} onInput={num("x")} />
        <NumberField label="y" unit="px" min={0} value={String(marker.y)} onInput={num("y")} />
      </div>
      <button type="button" class="btn text danger" onClick={onRemove}>remove the marker</button>
    </div>
  );
}

type PropInspectorProps = { prop: Prop; onChange: (patch: Partial<Prop>) => void; onReplace: () => void; onRemove: () => void };

// A prop's place, size and side, and how Godot gets it.
function PropFields({ prop, onChange }: Pick<PropInspectorProps, "prop" | "onChange">): JSX.Element {
  const num = numberTo<Prop>(onChange);
  return (
    <>
      <div class="lv-form-row">
        <NumberField label="x" unit="px" min={0} value={String(prop.x)} onInput={num("x")} />
        <NumberField label="y" unit="px" min={0} value={String(prop.y)} onInput={num("y")} />
      </div>
      <NumberField label="scale" min={0.01} max={20} step={0.05} value={String(prop.scale)}
        onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null && value >= 0.01 && value <= 20) onChange({ scale: value }); }} />
      <Switch label="flip" checked={prop.flip} onChange={(e) => onChange({ flip: checkedOf(e) })} />
      <div class="knob"><span class="knob-label">drawn</span>
        <Segmented label="drawn" value={prop.front ? "front" : "behind"} options={[["behind", "behind the characters"], ["front", "in front"]]}
          onChange={(side) => onChange({ front: side === "front" })} /></div>
      <Switch label="solid: stood on" checked={prop.solid} onChange={(e) => onChange({ solid: checkedOf(e) })} />
      <p class="hint">In Godot a Sprite2D{prop.solid ? ", inside a StaticBody2D with a box round the picture" : ""}. Its point is the
        bottom middle.</p>
    </>
  );
}

export function PropInspector({ prop, onChange, onReplace, onRemove }: PropInspectorProps): JSX.Element {
  const draw = prop.draw;
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head"><b>{prop.name || "prop"}</b>
        <span class="hint">{draw ? `a prop · ${draw.w} × ${draw.h} picture` : "its picture is gone"}</span></div>
      <div class="lv-prop-pic">
        <span class={"lv-thumb" + (draw ? "" : " none")} style={draw ? `background-image:url("${draw.image}")` : ""} aria-hidden="true"></span>
        <button type="button" class="btn tonal small" onClick={onReplace}>{draw ? "replace the picture…" : "choose a picture…"}</button>
      </div>
      <TextField label="name in the game" value={prop.name} placeholder="prop" onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <PropFields prop={prop} onChange={onChange} />
      <button type="button" class="btn text danger" onClick={onRemove}>remove from the level</button>
    </div>
  );
}

// Whether a repeating layer's right edge runs into its left, and mending it when it does not.
function SeamCheck({ layer, onMended }: { layer: Layer; onMended: (entryId: string) => void }): JSX.Element {
  const showBanner = useBanner();
  const [strip, setStrip] = useState(64);
  const [isBusy, setBusy] = useState(false);
  const [seam] = useAnswer(() => api.levels.seam(layer.id), [layer.id, layer.image], { onError: (e) => showBanner.error(e) });
  const mend = (): void => {
    setBusy(true);
    api.levels.mend({ background_id: layer.id, strip })
      .then((answer) => { showBanner(answer.seam.wraps ? "mended: the edges now meet" : "mended, but the edges still differ"); onMended(answer.entry_id); })
      .catch((e) => showBanner.error(e))
      .finally(() => setBusy(false));
  };
  return (
    <div class="lv-seam">
      <span class="cap">wraps?</span>
      {!seam ? <Loading inline>measuring the edges…</Loading> : <><div class="lv-seam-edges" aria-label="the right edge beside the left">
          <span style={`background-image:url(${layer.image});background-position:right center`}></span>
          <i class={seam.wraps ? "" : "warn"}></i>
          <span style={`background-image:url(${layer.image});background-position:left center`}></span>
        </div><span class={"hint" + (seam.wraps ? "" : " warn")} role="status">{seam.wraps
          ? `The edges meet (ΔE ${seam.delta} down the seam).`
          : `The right edge doesn't meet the left: ΔE ${seam.delta} down the seam.`}</span>
        {!seam.wraps && <><NumberField label="strip" unit="px" min={4} max={1024} step={4} value={String(strip)}
            onInput={(e) => { const value = Number(e.currentTarget.value); if (value >= 4 && value <= 1024) setStrip(Math.round(value)); }} /><button type="button" class="btn tonal small" disabled={isBusy} onClick={mend}>{isBusy ? "mending…" : "mend the seam"}</button><p class="hint">Blends {strip} px at each edge into the picture's middle, so the edges meet. Makes a new picture; the old one
            stays in assets.</p></>}</>}
    </div>
  );
}

type LayerInspectorProps = {
  layer: Layer; onChange: (patch: Partial<Layer>) => void; onFront: (isFront: boolean) => void; onPicture: () => void; onMended: (entryId: string) => void;
};

// A drawn layer's scroll and repeat.
function LayerScroll({ layer, onChange }: Pick<LayerInspectorProps, "layer" | "onChange">): JSX.Element {
  return (
    <>
      <NumberField label="scroll" unit="× camera" min={0} max={4} step={0.05}
        value={layer.scroll === null ? "" : String(layer.scroll)} placeholder={String(layer.suggested)}
        onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null || e.currentTarget.value === "") onChange({ scroll: value }); }} />
      <p class="hint">1 moves with the ground, 0 stays put; blank uses {layer.suggested}, from its place in the stack.</p>
      <Switch label="repeat across" checked={layer.tileable} onChange={(e) => onChange({ tileable: checkedOf(e) })} />
    </>
  );
}

export function LayerInspector({ layer, onChange, onFront, onPicture, onMended }: LayerInspectorProps): JSX.Element {
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head"><b>{layer.name}</b>
        <span class="hint">{layer.type}{layer.variant ? ` · ${layer.variant}` : ""} · {statusOf(layer.status)}</span></div>
      {!layer.image && <EmptyState inline needs title="needs a picture">Choose one below, link one to this background in
        the catalog, or split one.</EmptyState>}
      <div class="lv-prop-pic">
        {layer.image && <span class="lv-thumb" style={`background-image:url("${layer.image}")`} aria-hidden="true"></span>}
        <button type="button" class="btn tonal small" onClick={onPicture}>{layer.image ? "replace the picture…" : "choose a picture…"}</button>
      </div>
      {layer.drawn && <Switch label="in front of the characters" checked={layer.front} onChange={(e) => onFront(checkedOf(e))} />}
      {layer.drawn && <LayerScroll layer={layer} onChange={onChange} />}
      {layer.drawn && layer.image && layer.tileable && <SeamCheck layer={layer} onMended={onMended} />}
    </div>
  );
}

export function LevelInspector({ level, onChange }: { level: Level; onChange: (patch: LevelPatch) => void }): JSX.Element {
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head"><b>the level</b><span class="hint">in game pixels</span></div>
      <div class="lv-form-row">
        {NUMBERS.map(([key, label, min, max, step]) => <NumberField key={key} label={label} unit="px" min={min} max={max} step={step}
          value={String(level[key])} onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null && value >= min && value <= max) onChange({ [key]: Math.round(value) }); }} />)}
      </div>
      <p class="hint">A character's standing height (catalog › characters) is drawn {level.actor_h} px tall here; a sprite's scale
        multiplies it.</p>
    </div>
  );
}

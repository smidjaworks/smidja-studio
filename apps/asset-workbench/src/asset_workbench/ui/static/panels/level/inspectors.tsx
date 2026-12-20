// The level editor's right-hand side (editor.tsx): what is selected, inspected and changed there (a
// character's sprite, a marker, a prop, a background layer with its seam check, or the level's own
// numbers when nothing is), and the drawer that adds a character. A tile layer's is tile_inspector.tsx.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { useAction } from "../../ui/action.js";
import { checkedOf, Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Knob, NumberField, TextField } from "../../ui/fields.js";
import { Drawer } from "../../ui/drawer.js";
import { EmptyState, GoTo, Loading } from "../../ui/empty.js";
import * as api from "../../lib/api.js";
import type { Layer, Level, LevelPatch, Marker, Prop, Slot, Sprite } from "./model.js";
import { sizeText } from "../../lib/format.js";
import { t, tw, w } from "../../lib/i18n.js";

type NumberKey = "w" | "h" | "view_w" | "view_h" | "tile" | "actor_h";
const NUMBERS: [NumberKey, string, number, number, number][] = [
  ["w", w("width"), 16, 65536, 16], ["h", w("height"), 16, 65536, 16], ["view_w", w("camera width"), 16, 8192, 16],
  ["view_h", w("camera height"), 16, 8192, 16], ["tile", w("tile"), 4, 256, 1], ["actor_h", w("a character stands"), 4, 2048, 1],
];
export const STATUS_WORDS: Record<string, string> = { approved: w("approved"), needs_review: w("to review"), in_progress: w("in progress"), planned: w("planned"), missing: w("missing") };
const statusOf = (status: string): string => tw(STATUS_WORDS[status] || status);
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
    <Drawer title={t("add a character or NPC")} hint={t("every slot of the catalog that has a sheet; it stays a pointer to the slot")}
      label={t("add a character")} onClose={onClose}>
      {slots.length === 0
        ? <EmptyState inline needs title={t("needs a character with a sheet")} action={<GoTo href="#/catalog">{t("catalog")}</GoTo>}>{t("A pack or animate save of a slot's frame set gives it one, or assign a kept sheet to it in the catalog.")}</EmptyState>
        : <div class="lv-slots stack gap-6">{slots.map((slot) => <button type="button" key={slot.id} class="lv-slot" onClick={() => onPick(slot)}>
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
  if (sprite.animation_id && !slots.some((each) => each.id === sprite.animation_id) && slot) options.unshift({ value: slot.id, label: slotLabel(slot), detail: t("no sheet") });
  const num = numberTo<Sprite>(onChange);
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head stack gap-2"><b>{sprite.name || slot?.owner || t("sprite")}</b>
        <span class="hint">{slot ? `${tw(slot.owner_kind)} · ${statusOf(slot.status)}` : t("its slot is gone")}</span></div>
      <Knob label={t("slot")}>
        <SelectBox label={t("slot")} value={sprite.animation_id || ""} options={options} placeholder={t("choose a slot…")}
          onChange={(e) => onChange({ animation_id: e.currentTarget.value || null })} /></Knob>
      <TextField label={t("name in the game")} value={sprite.name} placeholder={slot?.owner || ""}
        onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <div class="lv-form-row">
        <NumberField label="x" unit="px" min={0} value={String(sprite.x)} onInput={num("x")} />
        <NumberField label="y" unit="px" min={0} value={String(sprite.y)} onInput={num("y")} />
      </div>
      <NumberField label={t("scale")} min={0.05} max={20} step={0.05} value={String(sprite.scale)} onInput={num("scale")} />
      <Switch label={t("flip")} checked={sprite.flip} onChange={(e) => onChange({ flip: checkedOf(e) })} />
      {slot && slot.status !== "approved" && <p class="hint warn">{t("This slot is {status}: only approved slots go to the game.", { status: statusOf(slot.status) })}</p>}
      {slot && !slot.draw && <p class="hint warn">{t("This slot has no sheet yet, so it is drawn as a box.")}</p>}
      <button type="button" class="btn text danger" onClick={onRemove}>{t("remove from the level")}</button>
    </div>
  );
}

type MarkerInspectorProps = { marker: Marker; onChange: (patch: Partial<Marker>) => void; onRemove: () => void };

export function MarkerInspector({ marker, onChange, onRemove }: MarkerInspectorProps): JSX.Element {
  const num = numberTo<Marker>(onChange);
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head stack gap-2"><b>{marker.name}</b><span class="hint">{t("a marker: a point the game looks up by name")}</span></div>
      <TextField label={t("name")} value={marker.name} onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <div class="lv-form-row">
        <NumberField label="x" unit="px" min={0} value={String(marker.x)} onInput={num("x")} />
        <NumberField label="y" unit="px" min={0} value={String(marker.y)} onInput={num("y")} />
      </div>
      <button type="button" class="btn text danger" onClick={onRemove}>{t("remove the marker")}</button>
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
      <NumberField label={t("scale")} min={0.01} max={20} step={0.05} value={String(prop.scale)}
        onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null && value >= 0.01 && value <= 20) onChange({ scale: value }); }} />
      <Switch label={t("flip")} checked={prop.flip} onChange={(e) => onChange({ flip: checkedOf(e) })} />
      <Knob label={t("drawn")}>
        <Segmented label={t("drawn")} value={prop.front ? "front" : "behind"} options={[["behind", t("behind the characters")], ["front", t("in front")]]}
          onChange={(side) => onChange({ front: side === "front" })} /></Knob>
      <Switch label={t("solid: stood on")} checked={prop.solid} onChange={(e) => onChange({ solid: checkedOf(e) })} />
      <p class="hint">{prop.solid ? t("In Godot a Sprite2D, inside a StaticBody2D with a box round the picture. Its point is the bottom middle.")
        : t("In Godot a Sprite2D. Its point is the bottom middle.")}</p>
    </>
  );
}

export function PropInspector({ prop, onChange, onReplace, onRemove }: PropInspectorProps): JSX.Element {
  const draw = prop.draw;
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head stack gap-2"><b>{prop.name || t("prop")}</b>
        <span class="hint">{draw ? t("a prop · {size} picture", { size: sizeText(draw.w, draw.h) }) : t("its picture is gone")}</span></div>
      <div class="lv-prop-pic">
        <span class={"lv-thumb" + (draw ? "" : " none")} style={draw ? `background-image:url("${draw.image}")` : ""} aria-hidden="true"></span>
        <button type="button" class="btn tonal small" onClick={onReplace}>{draw ? t("replace the picture…") : t("choose a picture…")}</button>
      </div>
      <TextField label={t("name in the game")} value={prop.name} placeholder={t("prop")} onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <PropFields prop={prop} onChange={onChange} />
      <button type="button" class="btn text danger" onClick={onRemove}>{t("remove from the level")}</button>
    </div>
  );
}

// Whether a repeating layer's right edge runs into its left, and mending it when it does not.
function SeamCheck({ layer, onMended }: { layer: Layer; onMended: (entryId: string) => void }): JSX.Element {
  const showBanner = useBanner();
  const [strip, setStrip] = useState(64);
  // A failed mend is said in the banner, as the seam's own read is: the inspector has no problem line.
  const { busy: isBusy, run } = useAction();
  const [seam] = useAnswer(() => api.levels.seam(layer.id), [layer.id, layer.image], { onError: (e) => showBanner.error(e) });
  const mend = () => run(() => api.levels.mend({ background_id: layer.id, strip }), {
    say: (answer) => (answer.seam.wraps ? t("mended: the edges now meet") : t("mended, but the edges still differ")),
    onDone: (answer) => onMended(answer.entry_id),
  });
  return (
    <div class="lv-seam">
      <span class="cap">{t("wraps?")}</span>
      {!seam ? <Loading inline>{t("measuring the edges…")}</Loading> : <><div class="lv-seam-edges" aria-label={t("the right edge beside the left")}>
          <span style={`background-image:url(${layer.image});background-position:right center`}></span>
          <i class={seam.wraps ? "" : "warn"}></i>
          <span style={`background-image:url(${layer.image});background-position:left center`}></span>
        </div><span class={"hint" + (seam.wraps ? "" : " warn")} role="status">{seam.wraps
          ? t("The edges meet (ΔE {delta} down the seam).", { delta: seam.delta })
          : t("The right edge doesn't meet the left: ΔE {delta} down the seam.", { delta: seam.delta })}</span>
        {!seam.wraps && <><NumberField label={t("strip")} unit="px" min={4} max={1024} step={4} value={String(strip)}
            onInput={(e) => { const value = Number(e.currentTarget.value); if (value >= 4 && value <= 1024) setStrip(Math.round(value)); }} /><button type="button" class="btn tonal small" disabled={isBusy} onClick={mend}>{isBusy ? t("mending…") : t("mend the seam")}</button><p class="hint">{t("Blends {n} px at each edge into the picture's middle, so the edges meet. Makes a new picture; the old one stays in assets.", { n: strip })}</p></>}</>}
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
      <NumberField label={t("scroll")} unit={t("× camera")} min={0} max={4} step={0.05}
        value={layer.scroll === null ? "" : String(layer.scroll)} placeholder={String(layer.suggested)}
        onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null || e.currentTarget.value === "") onChange({ scroll: value }); }} />
      <p class="hint">{t("1 moves with the ground, 0 stays put; blank uses {n}, from its place in the stack.", { n: layer.suggested })}</p>
      <Switch label={t("repeat across")} checked={layer.tileable} onChange={(e) => onChange({ tileable: checkedOf(e) })} />
    </>
  );
}

export function LayerInspector({ layer, onChange, onFront, onPicture, onMended }: LayerInspectorProps): JSX.Element {
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head stack gap-2"><b>{layer.name}</b>
        <span class="hint">{tw(layer.type)}{layer.variant ? ` · ${layer.variant}` : ""} · {statusOf(layer.status)}</span></div>
      {!layer.image && <EmptyState inline needs title={t("needs a picture")}>{t("Choose one below, link one to this background in the catalog, or split one.")}</EmptyState>}
      <div class="lv-prop-pic">
        {layer.image && <span class="lv-thumb" style={`background-image:url("${layer.image}")`} aria-hidden="true"></span>}
        <button type="button" class="btn tonal small" onClick={onPicture}>{layer.image ? t("replace the picture…") : t("choose a picture…")}</button>
      </div>
      {layer.drawn && <Switch label={t("in front of the characters")} checked={layer.front} onChange={(e) => onFront(checkedOf(e))} />}
      {layer.drawn && <LayerScroll layer={layer} onChange={onChange} />}
      {layer.drawn && layer.image && layer.tileable && <SeamCheck layer={layer} onMended={onMended} />}
    </div>
  );
}

export function LevelInspector({ level, onChange }: { level: Level; onChange: (patch: LevelPatch) => void }): JSX.Element {
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head stack gap-2"><b>{t("the level")}</b><span class="hint">{t("in game pixels")}</span></div>
      <div class="lv-form-row">
        {NUMBERS.map(([key, label, min, max, step]) => <NumberField key={key} label={tw(label)} unit="px" min={min} max={max} step={step}
          value={String(level[key])} onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null && value >= min && value <= max) onChange({ [key]: Math.round(value) }); }} />)}
      </div>
      <p class="hint">{t("A character's standing height (catalog › characters) is drawn {n} px tall here; a sprite's scale multiplies it.", { n: level.actor_h })}</p>
    </div>
  );
}

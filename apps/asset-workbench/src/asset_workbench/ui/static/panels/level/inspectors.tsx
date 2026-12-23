// The level editor's right-hand side (editor.tsx): what is selected, inspected and changed there (a
// character's sprite, a marker, a prop, a background layer with its seam check, or the level's own
// numbers when nothing is). A tile layer's is tile_inspector.tsx.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { useAction } from "../../ui/action.js";
import { checkedOf, Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Knob, NumberField, TextField } from "../../ui/fields.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import * as api from "../../lib/api.js";
import { statusMeta } from "../../shared/catalog_status.js";
import { InspectHead, PlaceFields, rangedNumber, typed } from "./inspect_parts.js";
import { ACTOR_HEIGHT, LEVEL_SIZE, PROP_SCALE, SEAM_STRIP, SPRITE_SCALE, TILE_SIZE, VIEW_SIZE } from "./model.js";
import type { Layer, Level, LevelPatch, Marker, Prop, Range, Slot, Sprite } from "./model.js";
import { joined, sizeText } from "../../lib/format.js";
import { t, tw, w } from "../../lib/i18n.js";

type NumberKey = "w" | "h" | "view_w" | "view_h" | "tile" | "actor_h";
// The level's own numbers, each with its range and its step.
const NUMBERS: [NumberKey, string, Range, number][] = [
  ["w", w("width"), LEVEL_SIZE, 16], ["h", w("height"), LEVEL_SIZE, 16], ["view_w", w("camera width"), VIEW_SIZE, 16],
  ["view_h", w("camera height"), VIEW_SIZE, 16], ["tile", w("tile"), TILE_SIZE, 1], ["actor_h", w("a character stands"), ACTOR_HEIGHT, 1],
];
const slotLabel = (slot: Slot): string => `${slot.owner} · ${slot.animation}${slot.direction ? ` · ${slot.direction}` : ""}`;

type SpriteInspectorProps = { sprite: Sprite; slot: Slot | null; slots: Slot[]; onChange: (patch: Partial<Sprite>) => void; onRemove: () => void };

export function SpriteInspector({ sprite, slot, slots, onChange, onRemove }: SpriteInspectorProps): JSX.Element {
  const options = slots.map((each) => ({ value: each.id, label: slotLabel(each), detail: statusMeta(each.status).label }));
  if (sprite.animation_id && !slots.some((each) => each.id === sprite.animation_id) && slot) options.unshift({ value: slot.id, label: slotLabel(slot), detail: t("no sheet") });
  return (
    <div class="lv-inspect">
      <InspectHead name={sprite.name || slot?.owner || t("sprite")} hint={slot ? `${tw(slot.owner_kind)} · ${statusMeta(slot.status).label}` : t("its slot is gone")} />
      <Knob label={t("slot")}>
        <SelectBox label={t("slot")} value={sprite.animation_id || ""} options={options} placeholder={t("choose a slot…")}
          onChange={(e) => onChange({ animation_id: e.currentTarget.value || null })} /></Knob>
      <TextField label={t("name in the game")} value={sprite.name} placeholder={slot?.owner || ""}
        onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <PlaceFields thing={sprite} onChange={onChange} />
      <NumberField label={t("scale")} min={SPRITE_SCALE[0]} max={SPRITE_SCALE[1]} step={0.05} value={String(sprite.scale)}
        onInput={rangedNumber(SPRITE_SCALE, (scale) => onChange({ scale }))} />
      <Switch label={t("flip")} checked={sprite.flip} onChange={(e) => onChange({ flip: checkedOf(e) })} />
      {slot && slot.status !== "approved" && <p class="hint warn">{t("This slot is {status}: only approved slots go to the game.", { status: statusMeta(slot.status).label })}</p>}
      {slot && !slot.draw && <p class="hint warn">{t("This slot has no sheet yet, so it is drawn as a box.")}</p>}
      <button type="button" class="btn text danger" onClick={onRemove}>{t("remove from the level")}</button>
    </div>
  );
}

type MarkerInspectorProps = { marker: Marker; onChange: (patch: Partial<Marker>) => void; onRemove: () => void };

export function MarkerInspector({ marker, onChange, onRemove }: MarkerInspectorProps): JSX.Element {
  return (
    <div class="lv-inspect">
      <InspectHead name={marker.name} hint={t("a marker: a point the game looks up by name")} />
      <TextField label={t("name")} value={marker.name} onInput={(e) => onChange({ name: e.currentTarget.value })} />
      <PlaceFields thing={marker} onChange={onChange} />
      <button type="button" class="btn text danger" onClick={onRemove}>{t("remove the marker")}</button>
    </div>
  );
}

type PropInspectorProps = { prop: Prop; onChange: (patch: Partial<Prop>) => void; onReplace: () => void; onRemove: () => void };

// A prop's place, size and side, and how Godot gets it.
function PropFields({ prop, onChange }: Pick<PropInspectorProps, "prop" | "onChange">): JSX.Element {
  return (
    <>
      <PlaceFields thing={prop} onChange={onChange} />
      <NumberField label={t("scale")} min={PROP_SCALE[0]} max={PROP_SCALE[1]} step={0.05} value={String(prop.scale)}
        onInput={rangedNumber(PROP_SCALE, (scale) => onChange({ scale }))} />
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
      <InspectHead name={prop.name || t("prop")} hint={draw ? t("a prop · {size} picture", { size: sizeText(draw.w, draw.h) }) : t("its picture is gone")} />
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
        {!seam.wraps && <><NumberField label={t("strip")} unit="px" min={SEAM_STRIP[0]} max={SEAM_STRIP[1]} step={4} value={String(strip)}
            onInput={rangedNumber(SEAM_STRIP, (value) => setStrip(Math.round(value)))} /><button type="button" class="btn tonal small" disabled={isBusy} onClick={mend}>{isBusy ? t("mending…") : t("mend the seam")}</button><p class="hint">{t("Blends {n} px at each edge into the picture's middle, so the edges meet. Makes a new picture; the old one stays in assets.", { n: strip })}</p></>}</>}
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
      <InspectHead name={layer.name} hint={joined(tw(layer.type), layer.variant, statusMeta(layer.status).label)} />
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
      <InspectHead name={t("the level")} hint={t("in game pixels")} />
      <div class="lv-form-row">
        {NUMBERS.map(([key, label, range, step]) => <NumberField key={key} label={tw(label)} unit="px" min={range[0]} max={range[1]} step={step}
          value={String(level[key])} onInput={rangedNumber(range, (value) => onChange({ [key]: Math.round(value) }))} />)}
      </div>
      <p class="hint">{t("A character's standing height (catalog › characters) is drawn {n} px tall here; a sprite's scale multiplies it.", { n: level.actor_h })}</p>
    </div>
  );
}

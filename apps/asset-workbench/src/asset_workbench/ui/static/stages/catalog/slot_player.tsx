// The player (shared/anim_player.js) on a character's slot: the animation file the slot points at, or
// the animation it names on its sheet,
// with its status, the files it names and where it was made from, the character's other animations
// and directions to go to, and the ways on (animate, the scene step, another file, the slot's drawer). Opened from
// a tile of the reel and a sprite of the line-up.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { ChipGroup } from "../../ui/chip.js";
import { AnimPlayer } from "../../shared/anim_player.js";
import { playsOf } from "../../shared/catalog_slots.js";
import { DIRECTIONS, useAssign } from "../../shared/assign_dialog.js";
import { StatusTag, directionText } from "../../shared/catalog_status.js";
import { useLibrary } from "./portrait.js";
import { ownerOfType } from "./variation_model.js";
import type { LibraryById, LibraryEntry } from "./portrait.js";
import { folderName } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import type { Act, CatalogAnimation, CatalogData, CatalogDrawer, CatalogLink, Character, Lineage, OpenSet } from "./state.js";

type Slot = CatalogAnimation | null | undefined;
type Fact = [string, Children];
// Where a slot's frame set opens (in edit, in the scene step, ...), or why it cannot.
export type SetWay = { lineage?: Lineage; why?: string };
export type SceneWay = SetWay;

const fileName = (entry: LibraryEntry | null | undefined): string => (entry ? folderName(entry.file) : "");

// What a slot plays is shared with the board's character card (shared/catalog_slots.ts).
export { playsOf };

// The frame set behind a slot: the one its library sheet was saved from, else the one the slot was
// made from, with or without a sheet; or why there is none to open.
export function setOf(slot: Slot, byId: LibraryById | null): SetWay {
  const entry = slot && slot.sheet_ref && slot.sheet_ok !== false && byId ? byId.get(slot.sheet_ref) : null;
  const made = entry ? entry.provenance : null;
  if (made && made.project_path && made.set) return { lineage: { project_path: made.project_path, set: made.set } };
  const source = slot && slot.source && slot.source.kind === "frameset" && slot.source.ok !== false ? slot.source : null;
  if (source) return { lineage: { project_path: source.project, set: source.ref } };
  return { why: t("the frame set its sheet was made from is not known") };
}

// Where a slot's animation opens in compose's scene step: its sheet's set (the set the library sheet
// was saved from, else the frame set the slot was made from), with the sheet animation it names as
// the base. {lineage} for onOpenSet(lineage, "compose"), or {why} it cannot: a slot that is only an
// animation file has no sheet animation for a scene to ride.
export function sceneOf(slot: Slot, byId: LibraryById | null): SceneWay {
  if (!slot || !slot.sheet_ref || slot.sheet_ok === false) {
    return { why: t("only an animation file: a scene rides an animation of a sheet") };
  }
  const { lineage, why } = setOf(slot, byId);
  return lineage ? { lineage: { ...lineage, base: slot.anim_name || null } } : { why };
}

// A variation's slot of a type it follows is its base's (variation_model.ts, ownerOfType).
export function slotOf(data: CatalogData, character: Character, typeId: string, direction: string): CatalogAnimation | undefined {
  const owner = ownerOfType(data, character, typeId);
  return data.animations.find((a) => a.character_id === owner && a.anim_type_id === typeId && a.direction === direction);
}

// The slot's facts beside the player: what plays, its sheet, what the slot says, what it was made from.
function slotFacts(slot: Slot, url: string | null, byId: LibraryById): Fact[] {
  const ref = slot && slot.anim_ref && slot.anim_ok !== false ? slot.anim_ref : null;
  const source = frameSetOf(slot);
  const facts: Fact[] = [
    [t("animation"), ref ? <span class="mono">{fileName(byId.get(ref)) || ref}</span>
      : url ? <><span class="mono">{slot?.anim_name || t("all frames")}</span> {t("on the sheet")}</> : t("none")],
  ];
  if (slot && slot.sheet_ref) facts.push([t("sheet"), <span class="mono">{fileName(byId.get(slot.sheet_ref)) || slot.sheet_ref}</span>]);
  if (slot && slot.fps) facts.push([t("the slot says"), slot.frames ? t("{n} frames at {fps} fps", { n: slot.frames, fps: slot.fps }) : t("{fps} fps", { fps: slot.fps })]);
  if (source) facts.push([t("made from"), `${source.ref}${source.ok === false ? " " + t("(gone)") : ""}`]);
  return facts;
}

const frameSetOf = (slot: Slot): CatalogLink | null => (slot && slot.source && slot.source.kind === "frameset" ? slot.source : null);

// The anim type and direction shown, and what can be played of the character.
function useSlotChoice(data: CatalogData, character: Character, startType: string, startDirection: string) {
  const [typeId, setTypeId] = useState(startType);
  const [direction, setDirection] = useState(startDirection);
  const names = DIRECTIONS[character.directions] || [""];
  const isPlayable = (typeOf: string, side: string) => !!playsOf(slotOf(data, character, typeOf, side));
  const types = data.anim_types.filter((a) => names.some((side) => isPlayable(a.id, side)));
  const pickType = (id: string) => {
    setTypeId(id);
    if (!isPlayable(id, direction)) setDirection(names.find((side) => isPlayable(id, side)) ?? direction);
  };
  return { typeId, direction, setDirection, names, isPlayable, types, pickType };
}

type SlotChoice = ReturnType<typeof useSlotChoice>;

type SlotPlayerProps = {
  data: CatalogData;
  character: Character;
  typeId: string;
  direction: string;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
  onClose: () => void;
};

export function SlotPlayer({ data, character, typeId: startType, direction: startDirection, act, open, onOpenSet, onClose }: SlotPlayerProps): JSX.Element {
  const { byId } = useLibrary();
  const choice = useSlotChoice(data, character, startType, startDirection);
  const { typeId, direction } = choice;
  const { dialog, assign } = useAssign(act);
  const slot = slotOf(data, character, typeId, direction);
  const url = playsOf(slot);
  const type = data.anim_types.find((a) => a.id === typeId);

  if (dialog) return dialog;
  const title = [character.name, type ? type.name : "", directionText(direction)].filter(Boolean).join(" · ");
  const actions = <SlotActions slot={slot} scene={sceneOf(slot, byId)} onClose={onClose} onOpenSet={onOpenSet}
    onOpenSlot={() => open({ kind: "cell", ownerId: character.id, typeId })}
    onAssign={() => assign({ character, animTypeId: typeId, directions: [direction] })} />;
  // A slot with nothing to play reads as no file: the player draws its empty stage for "" as for null.
  return <AnimPlayer key={url} url={url ?? ""} title={title}
    status={slot ? <StatusTag status={slot.status} /> : null} facts={slotFacts(slot, url, byId)} head={<SlotHead choice={choice} />}
    actions={actions} onClose={onClose} />;
}

type SlotHeadProps = { choice: SlotChoice };

// The character's other animations and directions, beside the title.
function SlotHead({ choice }: SlotHeadProps): JSX.Element {
  const { typeId, direction, names, isPlayable, types } = choice;
  return (
    <>
      <ChipGroup label={t("animation")} value={typeId} className="cat-chips row gap-8" onChange={choice.pickType}
        options={types.map((a) => ({ value: a.id, label: a.name }))} />
      {names.length > 1 && <Segmented label={t("direction")} value={direction} onChange={choice.setDirection}
        options={names.map((side) => ({ value: side, label: directionText(side), disabled: !isPlayable(typeId, side) }))} />}
    </>
  );
}

type SlotActionsProps = {
  slot: Slot;
  scene: SceneWay;
  onOpenSlot: () => void;
  onAssign: () => void;
  onOpenSet?: OpenSet;
  onClose: () => void;
};

// The ways on: the slot's drawer, another file, the scene step, the frame set's animations.
function SlotActions({ slot, scene, onOpenSlot, onAssign, onOpenSet, onClose }: SlotActionsProps): JSX.Element {
  const source = frameSetOf(slot);
  return (
    <>
      <button type="button" class="btn tonal" onClick={() => { onClose(); onOpenSlot(); }}>{t("open the slot")}</button>
      <button type="button" class="btn tonal" onClick={onAssign}>{t("assign another file…")}</button>
      <span class="grow"></span>
      {onOpenSet && <button type="button" class="btn tonal" disabled={!scene.lineage}
        title={scene.lineage ? t("open its sheet's set in the scene step, with this animation as the base") : scene.why}
        onClick={() => { onClose(); if (scene.lineage) onOpenSet(scene.lineage, "compose"); }}>{t("open in the scene →")}</button>}
      {source && onOpenSet && source.ok !== false && <button type="button" class="btn filled"
        onClick={() => { onClose(); onOpenSet({ project_path: source.project, set: source.ref }, "animate"); }}>{t("open its animations")}</button>}
    </>
  );
}

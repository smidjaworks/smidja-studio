// "Assign to the catalog": a real sheet from the library, and which of its animations, becomes an
// anim type's, for a character (or an asset) and the directions picked. Opened from a library tile,
// from the sheet page next to its save, and from a character's slot (its menu's *all sheets…*,
// assign_menu.tsx). What is not given is chosen here: the sheet (the picker offers sheets only; a gif is a preview of one of their
// animations), then its animation, the owner, the anim type, the directions. An animation file
// handed in by its opener is still assigned on its own. A slot already pointing at another file, or
// at another animation of the sheet, is asked about, not replaced. What it reads from the catalog
// is assign_model.ts's.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogStage, PaneBar, TwoPane } from "../ui/two_pane.js";
import { SelectBox } from "../ui/select.js";
import { Captioned } from "../ui/fields.js";
import { ChipGroup } from "../ui/chip.js";
import { useAction } from "../ui/action.js";
import { PickerBody } from "./picker.js";
import { Media } from "./media.js";
import { directionText } from "./catalog_status.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { folderName } from "../lib/format.js";
import { t, tn, tw, errorText } from "../lib/i18n.js";
import { EMPTY_CATALOG, directionsOf, fpsOf, ownerKey, ownerOf, slotsOf, statusOf, takenSlots, usedByOf } from "./assign_model.js";
import type { AssignEntry, Owner, Slot } from "./assign_model.js";
import { AssignMenu } from "./assign_menu.js";
import type { Point, SlotAsk } from "./assign_menu.js";
import { assetKindWord } from "./sources.js";

export { underButton } from "./assign_menu.js";
export type { Point } from "./assign_menu.js";
export { MIRROR, directionsOf } from "./assign_model.js";

type AssignAsk = { character: { id: string; name: string }; animTypeId?: string; directions?: string[] | null; at?: Point };

// The assign dialog for a character's slots, for a catalog view: `assign({character, animTypeId,
// directions})` opens it, `dialog` is what to draw (null while closed), and a done assign goes
// through `act` so the catalog is read again. With `at`, where a slot's own button was pressed
// (`underButton`), the slot is settled already and a menu of animations opens there instead
// (assign_menu.tsx); its *all sheets…* comes here.
export function useAssign(act: (done: Promise<unknown>, said: string) => void) {
  const [asked, setAsked] = useState<AssignAsk | null>(null);
  if (asked && isSlotAsk(asked)) {
    const { at, ...rest } = asked;
    // A pick closes the menu before it is heard, so *all sheets…* asks again rather than keeping it.
    return { dialog: <AssignMenu key={`${at.x}:${at.y}`} ask={asked} onAssign={act}
      onAll={() => setAsked(rest)} onClose={() => setAsked(null)} />, assign: setAsked };
  }
  const dialog = asked && <AssignDialog owner={{ character_id: asked.character.id }} animTypeId={asked.animTypeId}
    directions={asked.directions} onClose={() => setAsked(null)}
    onDone={(slots) => { setAsked(null); act(Promise.resolve(slots), t("assigned to {name}", { name: asked.character.name })); }} />;
  return { dialog, assign: setAsked };
}

const isSlotAsk = (ask: AssignAsk): ask is SlotAsk => !!(ask.at && ask.animTypeId && ask.directions?.length);

type AssignDialogProps = {
  entry?: AssignEntry | null;
  owner?: Partial<Owner> | null;
  animTypeId?: string;
  directions?: string[] | null;
  onClose: () => void;
  onDone: (slots: Slot[]) => void;
};

// The sheet's animation chosen: the one picked, or the one called like the anim type, or the first.
function useSheetAnimation(entry: AssignEntry | null, chosen: string, typeName: string | undefined) {
  const isSheet = entry?.kind === "sheet";
  const ofSheet = useAnswer(() => (isSheet && entry ? api.catalog.animations.ofSheet(entry.id) : Promise.resolve({ animations: [] })),
    [entry?.id], { empty: { animations: [] } });
  const named = ofSheet.answer?.animations || [];
  const animation = isSheet ? (named.find((one) => one.name === chosen) || named.find((one) => one.name === typeName) || named[0] || null) : null;
  return { isSheet, named, animation, sheetUnread: ofSheet.error };
}

// What is being assigned to what, as chosen so far, and the assign itself.
function useAssignDialog({ entry: given = null, owner: givenOwner = null, animTypeId = "", directions: givenDirections = null, onDone }: AssignDialogProps) {
  const catalogAsked = useAnswer(() => api.catalog.read(), [], { empty: EMPTY_CATALOG });
  const catalog = catalogAsked.answer || EMPTY_CATALOG;
  const [entry, setEntry] = useState<AssignEntry | null>(given);
  const [owner, setOwner] = useState(ownerKey(givenOwner));
  const [typeId, setTypeId] = useState(animTypeId);
  const [picked, setPicked] = useState<string[] | null>(givenDirections);
  const [taken, setTaken] = useState("");
  const [chosen, setChosen] = useState("");
  const action = useAction({ inline: true });
  const typeName = catalog.anim_types.find((one) => one.id === typeId)?.name;
  const sheet = useSheetAnimation(entry, chosen, typeName);
  const who = ownerOf(owner);
  const character = who?.character_id ? catalog.characters.find((one) => one.id === who.character_id) : undefined;
  const names = who?.asset_id ? [""] : directionsOf(character?.directions);
  const directions = (picked || names).filter((direction) => names.includes(direction));
  // A sheet is assigned as the slot's sheet, an animation as its animation.
  const use = entry?.kind === "sheet" ? "sheet" : "animation";
  const already = takenSlots(slotsOf(catalog, typeId, who), directions, use === "sheet" ? "sheet_ref" : "anim_ref", entry?.id, sheet.animation);
  const assign = (replace: boolean) => {
    setTaken("");
    return action.run(() => api.catalog.animations.assign({
      entry_id: entry!.id, ...who, anim_type_id: typeId, directions, use, replace,
      ...(sheet.animation ? { animation: sheet.animation.name } : {}),
    }).catch((error: Error & { code?: string }) => {
      if (error.code === "catalog.slot_taken") { setTaken(errorText(error)); return null; }
      throw error;
    }), { onDone: (answer) => { if (answer) onDone(answer.animations); } });
  };
  const choose = (item: AssignEntry) => { setEntry(item); setChosen(""); };
  const unread = catalogAsked.error ? t("the catalog could not be read: {why}", { why: errorText(catalogAsked.error) })
    : sheet.sheetUnread ? t("the sheet's animations could not be read: {why}", { why: errorText(sheet.sheetUnread) }) : "";
  return {
    unread, catalog, entry, setEntry, choose, owner, setOwner, typeId, setTypeId, setPicked, setChosen, taken, ...sheet, ...action, who, names, directions,
    use, already, assign, usedBy: entry ? usedByOf(catalog, entry.id, sheet.animation) : [], isReady: !!(entry && who && typeId && directions.length > 0),
  };
}

type Assigning = ReturnType<typeof useAssignDialog>;

// The file being assigned on a stage, with another to choose instead; or the picker of sheets when none is yet.
function AssignFile({ assigning, isGiven }: { assigning: Assigning; isGiven: boolean }): JSX.Element {
  const { entry, isSheet, named, setEntry, choose } = assigning;
  if (!entry) {
    return <PickerBody inline places={["library"]} keep={(item) => item.kind === "sheet"}
      heading={t("sheets in assets")} useLabel={t("use this")} place="assign" onClick={choose} onUse={choose}
      empty={{ library: t("no sheets in assets yet; save one on the sheet page") }} />;
  }
  return (
    <>
      <PaneBar>
        <span class="hint grow">{entry.label || entry.id} · {assetKindWord(entry.kind)}{isSheet
          ? ` · ${tn(named.length, "{n} animation", "{n} animations")}`
          : entry.count ? ` · ${tn(entry.count, "{n} frame", "{n} frames")}` : ""}</span>
        {!isGiven && <button type="button" class="btn text small" onClick={() => setEntry(null)}>{t("choose another")}</button>}
      </PaneBar>
      <DialogStage><div class="assign-preview checker"><Media item={entry} src={api.library.imageUrl(entry.id)} className="px" /></div></DialogStage>
    </>
  );
}

// Which of the sheet's animations, and who already uses it.
function AnimationField({ assigning }: { assigning: Assigning }): JSX.Element {
  const { entry, named, animation, setChosen, usedBy } = assigning;
  return (
    <Captioned label={t("animation on {sheet}", { sheet: folderName(entry?.file || "") || entry?.label || "" })} className="assign-anims">
      {named.length
        ? <ChipGroup label={t("animation")} value={animation?.name} onChange={setChosen} className="cat-chips row gap-8"
          options={named.map((one) => ({ value: one.name, label: `${one.name} · ${one.count} · ${fpsOf(one)} fps` }))} />
        : <span class="hint">{t("This sheet has no animations yet: make one on its sheet page, or assign the sheet alone.")}</span>}
      {usedBy.length > 0 && <span class="hint">{t("{name} is used by {who}.", { name: animation?.name ?? "", who: usedBy.join(", ") })}</span>}
    </Captioned>
  );
}

// The owner, the anim type, the directions, and whether the slots are already taken.
function SlotFields({ assigning }: { assigning: Assigning }): JSX.Element {
  const { catalog, owner, setOwner, setPicked, typeId, setTypeId, who, names, directions, taken, already, use } = assigning;
  const owners = [
    ...catalog.characters.map((one) => ({ value: ownerKey({ character_id: one.id }), label: one.name, detail: `${tw(one.role)} · ${tn(one.directions, "{n} direction", "{n} directions")}` })),
    ...catalog.assets.map((one) => ({ value: ownerKey({ asset_id: one.id }), label: one.name, detail: t("asset") })),
  ];
  return (
    <>
      <Captioned label={t("character or asset")}>
        <SelectBox label={t("character or asset")} value={owner} placeholder={t("choose…")} options={owners} searchable={owners.length > 8}
          onChange={(event) => { setOwner(event.currentTarget.value); setPicked(null); }} /></Captioned>
      <Captioned label={t("anim type")}>
        <ChipGroup label={t("anim type")} value={typeId} onChange={setTypeId} className="cat-chips row gap-8"
          options={catalog.anim_types.map((one) => ({ value: one.id, label: who ? `${one.name} · ${statusOf(catalog, one.id, who)}` : one.name }))} /></Captioned>
      {names.length > 1 && <Captioned label={t("directions")}>
        <ChipGroup label={t("directions")} value={directions} onChange={setPicked} className="cat-chips row gap-8"
          options={names.map((direction) => [direction, directionText(direction)])} /></Captioned>}
      {(taken || already.length > 0) && <div class="assign-taken" role="status">
        <b>{taken || tn(already.length, "{which} already points at another {use}", "{which} already point at another {use}",
          { which: already.map((slot) => directionText(slot.direction) || t("the slot")).join(", "), use })}</b>
        <span class="hint">{t("Replace it? The status stays as it is; frames, fps and size are read from this file where the slot has none.")}</span>
      </div>}
    </>
  );
}

// The foot's outcome: how many slots of whose anim type, once all of it is chosen.
function outcomeOf({ catalog, who, typeId, directions, isReady }: Assigning): string {
  if (!isReady || !who) return "";
  const owner = who.character_id ? catalog.characters.find((one) => one.id === who.character_id) : catalog.assets.find((one) => one.id === who.asset_id);
  const type = catalog.anim_types.find((one) => one.id === typeId);
  return tn(directions.length, "{n} {type} slot of {owner}", "{n} {type} slots of {owner}", { type: type?.name ?? "", owner: owner?.name ?? "" });
}

export function AssignDialog(props: AssignDialogProps): JSX.Element {
  const { onClose } = props;
  const assigning = useAssignDialog(props);
  const { busy, problem, unread, isSheet, already, taken, directions, isReady } = assigning;
  const isReplacing = already.length > 0 || !!taken;
  const count = Math.max(directions.length, 1);
  return (
    <Dialog size="tool" label={t("assign to the catalog")} onClose={onClose} locked={busy}>
      <DialogHeader title={t("assign to the catalog")} onClose={onClose} />
      <TwoPane main={<AssignFile assigning={assigning} isGiven={!!props.entry} />}
        side={<>{isSheet && <AnimationField assigning={assigning} />}<SlotFields assigning={assigning} /><DialogError error={problem || unread} /></>} />
      <DialogFoot outcome={outcomeOf(assigning)} onCancel={onClose} busy={busy} disabled={!isReady} danger={isReplacing}
        commit={isReplacing ? tn(count, "replace {n} slot", "replace {n} slots") : tn(count, "assign to {n} slot", "assign to {n} slots")}
        onCommit={() => assigning.assign(isReplacing)} />
    </Dialog>
  );
}

// What a host says once the saved sheet is assigned.
export const assignedLine = (slots: ReadonlyArray<unknown>): string =>
  tn(slots.length, "assigned to {n} slot in the catalog", "assigned to {n} slots in the catalog");

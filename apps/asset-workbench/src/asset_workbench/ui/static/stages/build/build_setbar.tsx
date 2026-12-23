// The build page's bar under the open tabs (build.tsx, set_tabs.tsx): pick | edit on the edit place,
// the open set's version and where it came from, the kept renders it does not have, "replace without
// asking", "+ import…" and "this set"; and the question a refused overwrite asks. Which set or sheet
// is open is the tab row's (editor tabs canvas 2026-12-22; a select here before).

import type { JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import { Segmented, Switch, checkedOf } from "../../ui/toggles.js";
import { MenuButton } from "../../ui/menus.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { useAction } from "../../ui/action.js";
import { useKeys } from "../../lib/keys.js";
import { folderName } from "../../lib/format.js";
import { IconChevronDown } from "../../ui/icons.js";
import { useClickAway, useAnswer } from "../../lib/hooks.js";
import { assignRows, duplicateRow, renameRow } from "../../shared/set_make.js";
import { VersionSelect } from "../../shared/frameset_versions.js";
import { versionSpaceOf } from "../../shared/version_remove.js";
import { belongsLabel } from "../../shared/belongs_to.js";
import { characterLabel, familyOrder } from "../../shared/set_characters.js";
import type { SetCharacter } from "../../shared/set_characters.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { openSetOf } from "./build_state.js";

// A set in the list; a footage set also says which footage folder it is from, and a folder of
// frames opened as it is is `external` (fields the server adds to the schema's summary).
export type SetRow = Schema<"FrameSetSummary"> & { source?: string | null; external?: boolean };
export type BuildState = Omit<Answer<"getBuildState">, "sets"> & { sets: SetRow[] };

// Two buttons, two kinds of action: "+ import…" brings frames in from outside, "this set"
// acts on the open one (a copy, a flipped copy, removing it).
export const imports = () => [
  { id: "folder", label: t("from a folder of images"), desc: t("every image in it, in natural order") },
  { id: "video", label: t("from a video"), desc: t("decoded into frames") },
  { id: "renders", label: t("from your renders"), desc: t("choose kept renders in assets") },
];
// The library kind a step's save makes, which "assign to catalog…" offers (while the catalog is
// a place: with it turned off in settings › features the row is not there).
export const savedKindOf = (step: string): string | null => (step === "pack" ? "sheet" : null);
const offersAssignOn = (step: string): boolean => savedKindOf(step) !== null;

type SetAction = { id: string; label: string; desc: string; disabled?: boolean; danger?: boolean };

// A folder of frames opened as it is was not made here: it can be mirrored, not copied or removed.
// `belongs` is *belongs to…*'s label (shared/belongs_to.tsx), for a set that has a catalog row.
export function thisSetRows(set: string | null, external: boolean, step: string, belongs?: string | null): (SetAction | "divider")[] {
  return [
    ...(step === "edit" ? [{ id: "size", label: t("character size…"), desc: t("the heights of the frames, and a new set at one height") }] : []),
    ...(step === "edit" ? [{ id: "recolour", label: t("recolour…"), desc: t("its colours as groups, moved in place or into a new set") }] : []),
    // What the set can become, as its tile's menu says it (shared/set_make.tsx): the same rows first.
    { id: "qwen-edit", label: t("edit with a pipeline…"), desc: t("an instruction for one frame or all of them, as a new set") },
    { id: "mirror", label: t("mirrored copy…"), desc: t("every frame flipped, as a set of its own") },
    { id: "moves", label: t("make moves…"), desc: t("from its first frame: a clip per move, on a sheet") },
    duplicateRow(set, external),
    ...(offersAssignOn(step) ? assignRows() : []),
    "divider",
    // Its versions take room: every one that can go, asked with sizes (sets canvas 2026-11-23, D1).
    { id: "versions", label: t("remove older versions…"), desc: t("each version's size; the ones in use stay"), disabled: external },
    { id: "manage", label: t("manage sets…"), desc: t("every set of this game: sizes, what uses them, remove") },
    ...(belongs ? [{ id: "belongs", label: belongs, desc: t("the catalog character it is of; its sets are grouped under it") }] : []),
    renameRow(external),
    { id: "remove", label: t("remove set…"), desc: external ? t("a folder of yours; nothing here to delete") : t("asks first, and says what goes with it"), danger: true, disabled: external },
  ];
}

// Where a set stands in "open a set ▾" (set_tabs.tsx): under its character, a variation's under its base's
// family (sets and characters canvas 2026-11-23, C1), the sets of no character last; while no set
// has a character, by where they come from (canvas 2026-10-24, G2): the game's own, then each
// footage folder's, and one group (no footage) needs no headings.
export function setGrouping(sets: SetRow[], characters: SetCharacter[], game: string | null | undefined) {
  const order = familyOrder(characters);
  const ownerAt = (set: SetRow): number => { const at = order.findIndex((one) => one.id === set.character_id); return at < 0 ? order.length : at; };
  const byCharacter = sets.some((set) => ownerAt(set) < order.length);
  const isHeaded = sets.some((set) => set.source);
  const whereFrom = (set: SetRow): string => (set.source ? t("{source} · footage", { source: set.source }) : game || t("this game"));
  const groupOf = (set: SetRow): string => {
    if (!byCharacter) return isHeaded ? whereFrom(set) : "";
    return ownerAt(set) < order.length ? characterLabel(order[ownerAt(set)], characters) : t("no character");
  };
  const listed = byCharacter ? [...sets].sort((a, b) => ownerAt(a) - ownerAt(b))
    : [...sets.filter((set) => !set.source), ...sets.filter((set) => set.source)];
  return { listed, groupOf, byCharacter };
}

type SetBarProps = {
  step: string; state: BuildState; replace: boolean; onReplace: (on: boolean) => void;
  onOpen: (name: string) => void; onNewSet: () => void; onAddNewer: () => Promise<unknown>; newer: string[];
  onImport: (door: string) => void; onThisSet: (action: string) => void;
  // Pick or edit chosen on the edit place: the open set's tab goes to that step (Q3 B).
  onMode?: ((step: string) => void) | null;
  // Another version of the open set chosen: the current switches to it (no version is made).
  onVersion: (n: number) => void;
  // A version row's ×: asks before version `n` goes (shared/version_remove.tsx).
  onRemoveVersion?: (n: number) => void;
  // The game's characters, the sets grouped under theirs (shared/set_characters.ts).
  characters?: SetCharacter[];
};

// Pick or edit, the open set's tab's mode (editor tabs canvas 2026-12-22, Q3 B), on the edit place;
// then the version the places work on, but on the sheet place, whose tab is a sheet.
function Opener({ step, state, onMode, onVersion, onRemoveVersion }: SetBarProps): JSX.Element {
  const held = state.versions;
  const active = state.active;
  const space = useOpenSpace(active, held);
  const toMode = (mode: string) => { if (mode !== step && onMode) onMode(mode); };
  return (
    <>
      {(step === "pick" || step === "edit") && onMode && <Segmented className="setbar-mode" label={t("pick or edit")} value={step}
        options={[["pick", t("pick")], ["edit", t("edit")]]} onChange={toMode} />}
      {held && active && step !== "pack" && step !== "animate" && <VersionSelect className="setbar-version" size="sm" held={held} value={held.current}
        thumbOf={(n) => api.framesets.thumbUrl(null, active, 56, 0, n)} onChange={(n) => n !== held.current && onVersion(n)}
        space={space} onRemove={onRemoveVersion} />}
    </>
  );
}

// What each version of the open set takes on disk, read again whenever its versions change.
function useOpenSpace(active: string | null, held: BuildState["versions"]) {
  const key = held ? `${held.current}:${held.versions.map((each) => each.n).join(",")}` : "";
  const [space] = useAnswer(() => (active && held ? versionSpaceOf({ name: active }) : null), [active, key], { empty: null });
  return space;
}

export function SetBar(props: SetBarProps): JSX.Element {
  const { step, state, replace, onReplace, onOpen, onNewSet, onAddNewer, newer, onImport, onThisSet, characters = [] } = props;
  const active = openSetOf(state);
  const belongs = active && active.id ? belongsLabel(active.character_id, characters) : null;
  return (
    <div class="setbar">
      <Opener {...props} />
      {active && active.external && <span class="setbar-note">{active.source ? t("footage from {source}", { source: active.source }) : t("a folder of frames, not built from renders")}</span>}
      {active && active.from && state.sets.some((set) => set.name === active.from) &&
        <button type="button" class="btn text small setbar-from" title={t("open {set}, the set this one was made from; it was not changed", { set: active.from })}
          onClick={() => onOpen(active.from!)}>{t("↩ from {set}", { set: active.from })}</button> /* checked just above */}
      <NewerRenders ids={newer} set={state.active} onAdd={onAddNewer} onChoose={onNewSet} />
      <span class="grow"></span>
      <Switch label={t("replace without asking")}
        title={t("let every save overwrite what an earlier save wrote, without asking first")}
        checked={replace} onChange={(e) => onReplace(checkedOf(e))} />
      <MenuButton label={t("+ import…")} title={t("frames from a folder, a video or your renders")} items={imports()}
        onPick={onImport} />
      <MenuButton label={t("this set")} caret title={t("copy, flip or remove the open set")} items={thisSetRows(state.active, !!(active && active.external), step, belongs)}
        disabled={!state.active} onPick={onThisSet} />
    </div>
  );
}

// The refusal of a save that would overwrite, as a question: "<file> already
// exists" and where (the refusal's path: a file, or the folder pick and edit save
// into). The save is held until the person answers.
export function ReplaceAsk({ path, onAnswer }: { path: unknown; onAnswer: (yes: boolean) => void }): JSX.Element {
  const what = String(path || "");
  const leaf = folderName(what);
  const folder = what.slice(0, what.length - leaf.length).replace(/[\\/]+$/, "");
  return (
    <div class="replace-ask" role="alert">
      <div class="replace-ask-text">
        <b>{t("{file} already exists", { file: leaf })}</b>
        <span>{what === leaf ? t("from an earlier save; replace it?")
          : t("in {folder}, from an earlier save; replace it?", { folder })}</span>
      </div>
      <button type="button" class="btn tonal small" onClick={() => onAnswer(false)}>{t("keep the old one")}</button>
      <button type="button" class="btn filled small" autofocus onClick={() => onAnswer(true)}>{t("replace")}</button>
    </div>
  );
}

type NewerRendersProps = { ids: string[]; set: string | null; onAdd: () => Promise<unknown>; onChoose: () => void };

// The kept renders shown as pictures; the rest are counted.
const NEWER_SHOWN = 8;

// The popover's open state; closed by a press anywhere outside, or Escape, as every popover is
// (ui-components.md), which hands the focus back to the chip.
function useNewerPopover() {
  const [isShown, setShown] = useState(false);
  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const chipRef = useRef<HTMLButtonElement | null>(null);
  useClickAway(wrapRef, () => setShown(false), isShown);
  useKeys((e, key) => {
    if (key !== "escape") return false;
    setShown(false);
    chipRef.current && chipRef.current.focus();
    return true;
  }, { active: isShown, typing: "escape" });
  return { isShown, setShown, wrapRef, chipRef };
}

// Kept renders the open set was not built from: a chip that opens what they are and
// adds them in one click. Nothing changes until that click.
function NewerRenders({ ids, set, onAdd, onChoose }: NewerRendersProps): JSX.Element | null {
  const { isShown, setShown, wrapRef, chipRef } = useNewerPopover();
  const { busy, run } = useAction();
  if (ids.length === 0) return null;
  const add = () => run(onAdd).then(() => setShown(false));
  return (
    <span class="newer" ref={wrapRef}>
      <button type="button" ref={chipRef} class="newer-chip" aria-expanded={isShown} onClick={() => setShown(!isShown)}>
        {tn(ids.length, "+{n} kept render not in the set", "+{n} kept renders not in the set")} <IconChevronDown size="sm" /></button>
      {isShown && <div class="newer-pop" role="dialog" aria-label={t("kept renders not in the frame set")}>
        <span class="newer-label">{t("kept, and not in {set}", { set })}</span>
        <div class="newer-thumbs row gap-6">
          {ids.slice(0, NEWER_SHOWN).map((id) => <Thumb key={id} item={renderRef(id)} w={96} alt={t("a kept render")} lazy={false} />)}
          {ids.length > NEWER_SHOWN && <span class="hint">{t("+{n} more", { n: ids.length - NEWER_SHOWN })}</span>}
        </div>
        <div class="newer-actions">
          <button type="button" class="btn tonal small" onClick={onChoose}>{t("choose in assets")}</button>
          <button type="button" class="btn filled small" disabled={busy} aria-busy={busy} onClick={add}>
            {t("add {n} to {set}", { n: ids.length, set })}</button>
        </div>
        <span class="hint">{t("added at the end of the set; the set is not changed until you click.")}</span>
      </div>}
    </span>
  );
}

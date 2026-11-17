// "Remove set…": says what would go before it goes. The counts come from the footprint routes
// when the sheet opens; nothing is deleted until the red button (RemoveDialog, canvas 2026-10-24, 1A). The set bar asks it for the
// open set of the open project; the frame sets place asks it for any number of sets, each in
// its own project, open or not.

import type { JSX } from "preact";
import { useBanner } from "../ui/banner.js";
import { bytesText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { RemoveDialog, type UsedRow } from "./remove_dialog.js";
import { useAnswer } from "../lib/hooks.js";
import { t, tn, tw, w } from "../lib/i18n.js";

type Footprint = Answer<"frameSetFootprint">;
type Counted = "frames" | "versions" | "cutouts" | "sheets" | "animations" | "scenes" | "pictures" | "bytes";

// The labels are marked words, drawn with tw().
const ROWS: ReadonlyArray<[Counted, string]> = [
  ["frames", w("frames")],
  ["versions", w("versions")],
  ["cutouts", w("cutouts")],
  ["sheets", w("sprite sheet")],
  ["animations", w("animation")],
];
// What only some sets have, so its row shows only when there is any: compose's scene of the set,
// and the pictures added to its sheet or dropped on its scene.
const EXTRA_ROWS: ReadonlyArray<[Counted, string]> = [
  ["scenes", w("composed scene")],
  ["pictures", w("added pictures")],
];

// A set to remove: the open project's when it names no `project` (its folder).
type SetRef = { name: string; project?: string | null };

const footprint = ({ name, project }: SetRef): Promise<Footprint> =>
  (project ? api.framesets.footprint(project, name) : api.build.footprint(name));
const removeOne = ({ name, project }: SetRef): Promise<unknown> => (project ? api.framesets.remove(project, name) : api.build.remove(name));

// What stays, in words: the sets made from these that are not going too, and the renders.
function staysLine(found: ReadonlyArray<Footprint> | null, sets: ReadonlyArray<SetRef>): string {
  const isOne = sets.length === 1;
  const going = new Set(sets.map((set) => set.name));
  const children = found ? [...new Set(found.flatMap((each) => each.made_from))].filter((name) => !going.has(name)) : [];
  const said = { names: children.join(", ") };
  const kept = children.length === 0 ? ""
    : isOne ? tn(children.length, "{names} was made from this set and keeps working; the “↩ from” button goes away.",
      "{names} were made from this set and keep working; the “↩ from” button goes away.", said)
    : tn(children.length, "{names} was made from these and keeps working; the “↩ from” button goes away.",
      "{names} were made from these and keep working; the “↩ from” button goes away.", said);
  return [t("Sheets and animations already kept in assets stay."), kept, joinedLine(found, going), t("The renders the frames came from are not touched.")]
    .filter(Boolean).join(" ");
}

// The other sets' sheets these frames were packed on: they stay, but cannot be packed again.
function joinedLine(found: ReadonlyArray<Footprint> | null, going: ReadonlySet<string>): string {
  const sheets = found ? [...new Set(found.flatMap((each) => each.joined_into))].filter((name) => !going.has(name)) : [];
  return sheets.length === 0 ? "" : tn(sheets.length,
    "The sheet of {names} holds these frames too: it stays as it is, but packing it again will not find them.",
    "The sheets of {names} hold these frames too: they stay as they are, but packing them again will not find them.",
    { names: sheets.join(", ") });
}

// The catalog entries that link to the sets, each once; a set's name leads when several go.
function usersOf(found: ReadonlyArray<Footprint> | null, isOne: boolean): UsedRow[] {
  const names = (found || []).flatMap((each) => each.used_by.map((use) => (isOne ? use : `${each.name}: ${use}`)));
  return [...new Set(names)].map((name): UsedRow => [name]);
}

type RemoveSheetProps = { sets: ReadonlyArray<SetRef>; onClose: () => void; onDone: (results: unknown[]) => void };

// `sets` are `{name, project?}` to remove, `onDone(results)` hears what was deleted, one answer per set.
// The question is the shared RemoveDialog's, with the footprint as what goes with it.
export function RemoveSheet({ sets, onClose, onDone }: RemoveSheetProps): JSX.Element {
  const showBanner = useBanner();
  const key = sets.map((set) => `${set.project || ""}/${set.name}`).join("\n");
  const [found] = useAnswer(() => Promise.all(sets.map(footprint)), [key],
    { onError: (error) => { showBanner.error(error); onClose(); } });
  const remove = async () => {
    const results: unknown[] = [];
    try {
      for (const set of sets) results.push(await removeOne(set));
    } catch (error) {
      // What the server refused with, as every answer's error.
      showBanner.error(error as Error);
    }
    // Whatever went is gone even when a later one failed, so the page hears of it either way.
    if (results.length) onDone(results);
  };
  const total = (field: Counted) => (found || []).reduce((sum, each) => sum + each[field], 0);
  const isOne = sets.length === 1;
  const size = found ? ` (${bytesText(total("bytes"))})` : "";
  return <RemoveDialog what={isOne ? sets[0].name : tn(sets.length, "{n} frame set", "{n} frame sets")}
    action={isOne ? t("remove set") : t("remove {n} sets", { n: sets.length })}
    lead={isOne ? t("Goes with it{size}:", { size }) : t("Goes with them{size}:", { size })}
    goes={found ? [...ROWS, ...EXTRA_ROWS.filter(([field]) => total(field) > 0)].map(([field, label]): [string, number] => [tw(label), total(field)]) : null}
    used={usersOf(found, isOne)}
    usedLead={t("The catalog links here. These lose their set, and the game export holds them back until they are given another:")}
    stays={staysLine(found, sets)} onConfirm={remove} onClose={onClose} />;
}

// What a host says once sets are removed (the set bar and the frame sets view alike): one by its name.
export function removedLine(results: ReadonlyArray<unknown>): string {
  if (results.length !== 1) return tn(results.length, "removed {n} set and what was built from it", "removed {n} sets and what was built from them");
  const [result] = results as { name: string }[]; // one answer per set, each naming it
  return t("removed {name} and its versions, sheet and animations", { name: result.name });
}

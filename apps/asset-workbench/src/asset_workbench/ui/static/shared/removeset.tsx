// "Remove set…": says what would go before it goes. The counts come from the footprint routes
// when the sheet opens; nothing is deleted until the red button (RemoveDialog, canvas 2026-10-24, 1A). The set bar asks it for the
// open set of the open project; the frame sets place asks it for any number of sets, each in
// its own project, open or not.

import type { JSX } from "preact";
import { useBanner } from "../ui/banner.js";
import { bytesText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { RemoveDialog } from "./remove_dialog.js";
import { useAnswer } from "../lib/hooks.js";

type Footprint = Answer<"frameSetFootprint">;
type Counted = "frames" | "picks" | "cutouts" | "sheets" | "animations" | "bytes";

const ROWS: ReadonlyArray<[Counted, string]> = [
  ["frames", "frames"],
  ["picks", "picks"],
  ["cutouts", "cutouts"],
  ["sheets", "sprite sheet"],
  ["animations", "animation"],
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
  return `Sheets and animations already kept in assets stay. ${children.length > 0
    ? `${children.join(", ")} ${children.length === 1 ? "was" : "were"} made from ${isOne ? "this set" : "these"} and keep${children.length === 1 ? "s" : ""} working; the “↩ from” button goes away. `
    : ""}The renders the frames came from are not touched.`;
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
  return <RemoveDialog what={isOne ? sets[0].name : `${sets.length} frame sets`}
    action={isOne ? "remove set" : `remove ${sets.length} sets`}
    lead={`Goes with ${isOne ? "it" : "them"}${found ? ` (${bytesText(total("bytes"))})` : ""}:`}
    goes={found ? ROWS.map(([field, label]): [string, number] => [label, total(field)]) : null}
    stays={staysLine(found, sets)} onConfirm={remove} onClose={onClose} />;
}

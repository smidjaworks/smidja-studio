// How much a game export writes, on its commit, and what it wrote, in the toast after it.

import { folderName } from "../../lib/format.js";
import { listText, t, tn } from "../../lib/i18n.js";

type Done = Answer<"exportGameAssets">;

// "4 sheets, 14 sounds": the sheets alone where no sound goes.
export const countsText = (sheets: number, sounds: number): string => [
  (sheets > 0 || sounds === 0) && tn(sheets, "{n} sheet", "{n} sheets"), sounds > 0 && tn(sounds, "{n} sound", "{n} sounds"),
].filter(Boolean).join(", ");

// The toast after an export: what was written and where, then what was not and why. The sounds left as
// they are in the game are counted, as there may be hundreds.
export function wroteText({ written, manifest, skipped, sounds }: Done, folder: string): string {
  const lists = [manifest, sounds?.manifest].flatMap((path) => (path ? [folderName(path)] : []));
  const what = listText([countsText(written.length, sounds?.written.length ?? 0), ...lists]);
  const kept = sounds?.skipped.length ?? 0;
  return [
    t("wrote {what} to {folder}", { what, folder }),
    skipped.length > 0 && t("skipped {what}", { what: skipped.map((each) => `${each.id} (${each.why})`).join(", ") }),
    kept > 0 && tn(kept, "{n} sound not written again", "{n} sounds not written again"),
  ].filter(Boolean).join("; ");
}

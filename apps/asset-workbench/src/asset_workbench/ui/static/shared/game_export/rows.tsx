// What the lists of a game export share, the sheets' and the sounds': how many are ready, what a row's
// files are in the game, the first row held back, and the list while the plan is read.

import type { JSX } from "preact";
import { t, tw, w } from "../../lib/i18n.js";
import { Loading } from "../../ui/empty.js";

export const readyLine = (rows: ReadonlyArray<{ on: boolean }>): string =>
  t("{ready} ready · {held} held back", { ready: rows.filter((row) => row.on).length, held: rows.filter((row) => !row.on).length });

// What a row's files are in the game's folder, from the plan; nothing before a folder is chosen.
const IN_GAME: Record<string, string> = { new: w("new"), update: w("update"), changed: w("changed") };
export const inGameOf = ({ write }: { write?: string }): string => (write && IN_GAME[write] ? tw(IN_GAME[write]) : "");

export const ListWaits = (): JSX.Element => <div class="game-list-empty"><Loading inline>{t("reading the catalog…")}</Loading></div>;

type HeldLineProps = { held: ReadonlyArray<{ name: string; why: string }> };

// Under a list: the first row that can go and is held back, why, and how to export it anyway.
export function HeldLine({ held }: HeldLineProps): JSX.Element | null {
  if (held.length === 0) return null;
  const [{ name: id, why }] = held;
  return (
    <p class="hint game-held">{why ? t("{id} is held back: {why}.", { id, why }) : t("{id} is held back.", { id })}{" "}
      {held.length > 1 ? t("Tick it to export it anyway ({n} more held back).", { n: held.length - 1 }) : t("Tick it to export it anyway.")}</p>
  );
}

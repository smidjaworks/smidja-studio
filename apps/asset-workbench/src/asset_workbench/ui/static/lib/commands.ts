// What can be done right now, for the ctrl+K palette (panels/command.tsx). A part of the page
// that can act -- the shell, a build step on its open set -- says what it offers while it is
// drawn, and the palette reads every offer as it opens. A command is
// `{ id, label, detail, run, disabled, key }`; a part's commands sit under one `group` heading
// ("on fox-run", "settings"). `key` names the keymap action that does the same ("board.fit"),
// so the palette shows its key as bound now. Nothing is kept once the part is gone. A command
// that opens a feature names it (`feature: "catalog"`); while that feature is off the palette is
// not offered it (lib/flags.ts), so no part has to ask. The server's search hits are read here
// too (`searchHits`), filtered the same way. A command that opens an experimental place says so
// (`experimental`, read off the place's item), and the palette ends its row in the mini badge.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import * as api from "./api.js";
import { enabledOnly } from "./flags.js";

export type Command = {
  id: string;
  label: string;
  detail?: string;
  run: () => void;
  disabled?: boolean;
  key?: string;
  feature?: string;
  experimental?: boolean;
};
export type OfferedCommand = Command & { group: string };
type Offer = { current: { group: string; commands: ReadonlyArray<Command | null | false> | null } };

const offers = new Set<Offer>();

// `group` is the heading, `commands` the list; both may change on every draw, the newest are read.
export function useCommands(group: string, commands: ReadonlyArray<Command | null | false> | null): void {
  const latest = useRef<Offer["current"]>({ group, commands });
  latest.current = { group, commands };
  useEffect(() => {
    const offer = latest as Offer;
    offers.add(offer);
    return () => { offers.delete(offer); };
  }, []);
}

// Every command on offer, each with its group, in the order the parts were drawn.
export function commandsNow(): OfferedCommand[] {
  const offered: OfferedCommand[] = [];
  for (const offer of offers) {
    const { group, commands } = offer.current;
    for (const command of commands || []) {
      if (command && !command.disabled) offered.push({ ...command, group });
    }
  }
  return enabledOnly(offered);
}

// What the server's search finds for `needle` (/search.json), without the hits of a feature that
// is off: a catalog character's hit names the catalog, as a command does, so the palette is not
// offered it while the catalog is turned off.
export function searchHits(needle: string): Promise<Schema<"SearchHit">[]> {
  return api.search(needle).then((answer) => enabledOnly(answer.hits));
}

// Whether what was typed is a file's path, not a name: as Godot copies one (`res://…`), or whole on
// disk (`D:\\games\\…`, `/home/…/idle.png`), in quotes or not.
export const isFilePath = (text: string): boolean => /^["']?(res:\/\/.|[a-z]:[\\/].|\\\\.|\/.+\.\w+["']?$)/i.test(text.trim());

// What made the file at `path`, as hits; none when it says nothing or is not there. `q` is empty,
// so the assets open on the hit and are not narrowed by the path.
export function madeByHits(path: string): Promise<(Schema<"SearchHit"> & { q: string })[]> {
  return api.catalog.madeBy(path).then((answer) => enabledOnly(answer.hits).map((hit) => ({ ...hit, q: "" })), () => []);
}

// How well `text` fits `needle`, lower is better, or null when it does not: the whole of it,
// its start, the start of a word in it, anywhere in it. The server ranks names the same way.
export function rank(text: unknown, needle: unknown): number | null {
  const haystack = String(text || "").toLowerCase();
  const wanted = String(needle || "").toLowerCase().trim();
  if (!wanted) return 3;
  if (!haystack.includes(wanted)) return null;
  if (haystack === wanted) return 0;
  if (haystack.startsWith(wanted)) return 1;
  if (haystack.split(/[\s_-]+/).some((word) => word.startsWith(wanted))) return 2;
  return 3;
}

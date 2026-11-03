// What can be done right now, for the ctrl+K palette (panels/command.js). A part of the page
// that can act -- the shell, a build step on its open set -- says what it offers while it is
// drawn, and the palette reads every offer as it opens. A command is
// `{ id, label, detail, run, disabled, key }`; a part's commands sit under one `group` heading
// ("on fox-run", "settings"). `key` names the keymap action that does the same ("board.fit"),
// so the palette shows its key as bound now. Nothing is kept once the part is gone.

import { useEffect, useRef } from "../vendor/hooks.module.js";

export type Command = {
  id: string;
  label: string;
  detail?: string;
  run: () => void;
  disabled?: boolean;
  key?: string;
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
  return offered;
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

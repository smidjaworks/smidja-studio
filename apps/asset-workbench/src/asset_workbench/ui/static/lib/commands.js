"use strict";

// What can be done right now, for the ctrl+K palette (panels/command.js). A part of the page
// that can act -- the shell, a build step on its open set -- says what it offers while it is
// drawn, and the palette reads every offer as it opens. A command is
// `{ id, label, detail, run, disabled, key }`; a part's commands sit under one `group` heading
// ("on fox-run", "settings"). `key` names the keymap action that does the same ("board.fit"),
// so the palette shows its key as bound now. Nothing is kept once the part is gone.

import { useEffect, useRef } from "../vendor/hooks.module.js";

const offers = new Set();

// `group` is the heading, `commands` the list; both may change on every draw, the newest are read.
export function useCommands(group, commands) {
  const latest = useRef(null);
  latest.current = { group, commands };
  useEffect(() => {
    const offer = latest;
    offers.add(offer);
    return () => offers.delete(offer);
  }, []);
}

// Every command on offer, each with its group, in the order the parts were drawn.
export function commandsNow() {
  const out = [];
  for (const offer of offers) {
    const { group, commands } = offer.current;
    for (const command of commands || []) {
      if (command && !command.disabled) out.push({ ...command, group });
    }
  }
  return out;
}

// How well `text` fits `needle`, lower is better, or null when it does not: the whole of it,
// its start, the start of a word in it, anywhere in it. The server ranks names the same way.
export function rank(text, needle) {
  const t = String(text || "").toLowerCase();
  const n = String(needle || "").toLowerCase().trim();
  if (!n) return 3;
  if (!t.includes(n)) return null;
  if (t === n) return 0;
  if (t.startsWith(n)) return 1;
  if (t.split(/[\s_-]+/).some((word) => word.startsWith(n))) return 2;
  return 3;
}

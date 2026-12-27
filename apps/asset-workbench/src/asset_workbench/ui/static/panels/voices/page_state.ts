// What the voices place shows and has open: what narrows the list, the lines ticked, the line or
// the voice in the pane (in the address, so a link opens it), and which dialog is up.

import { useState } from "../../vendor/hooks.module.js";
import { toggled } from "../../lib/collections.js";
import { usePref } from "../../lib/prefs.js";
import { setHashParams, useHashParam } from "../../lib/route.js";
import type { Grouping, Line, Shown } from "./model.js";

const isGrouping = (value: unknown): boolean => value === "character" || value === "dialog";

export type Casting = { who: string; inLanguage: boolean };

export function useShown() {
  const who = useHashParam("who");
  const [narrow, setNarrow] = useState<Omit<Shown, "who">>({ text: "", state: null });
  const [by, setBy] = usePref<Grouping>("voices.by", "character", { valid: isGrouping });
  const change = ({ who: next, ...rest }: Partial<Shown>): void => {
    if (next !== undefined) setHashParams({ who: next });
    if (Object.keys(rest).length) setNarrow((now: Omit<Shown, "who">) => ({ ...now, ...rest }));
  };
  return { shown: { ...narrow, who } as Shown, change, by, setBy };
}

// Ticked lines, those still there.
export function useTicked(lines: ReadonlyArray<Line>) {
  const [ids, setIds] = useState<ReadonlySet<string>>(new Set());
  return {
    ids, lines: lines.filter((line) => ids.has(line.id)),
    toggle: (id: string): void => setIds((now: ReadonlySet<string>) => toggled(now, id)),
    clear: (): void => setIds(new Set()),
  };
}

export function useOpened() {
  const line = useHashParam("line");
  const voice = useHashParam("voice");
  const [casting, setCasting] = useState<Casting | null>(null);
  const [many, setMany] = useState<string | null>(null);
  const [writing, setWriting] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Line[] | null>(null);
  const [heard, setHeard] = useState<Line[] | null>(null);
  return {
    line, voice, casting, setCasting, many, setMany, writing, setWriting, removing, setRemoving, heard, setHeard,
    showLine: (id: string): void => setHashParams({ line: id, voice: null }),
    showVoice: (id: string): void => setHashParams({ voice: id, line: null }),
  };
}

export type Opened = ReturnType<typeof useOpened>;

// What the voices side shows and has open: what narrows the list, the lines ticked, the line or
// the voice in the pane (in the address, so a link opens it), and which dialog is up.

import { useEffect, useState } from "../../../vendor/hooks.module.js";
import { toggled } from "../../../lib/collections.js";
import { usePref } from "../../../lib/prefs.js";
import { setHashParams, useHashParam } from "../../../lib/route.js";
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

// The lines ticked among those shown. One the list stops showing is let go of, so nothing is done to
// a line that is not on screen.
export function useTicked(shown: ReadonlyArray<Line>) {
  const [ids, setIds] = useState<ReadonlySet<string>>(new Set());
  const lines = shown.filter((line) => ids.has(line.id));
  useEffect(() => { if (lines.length !== ids.size) setIds(new Set(lines.map((line) => line.id))); }, [lines.length, ids]);
  return {
    ids, lines,
    toggle: (id: string): void => setIds((now: ReadonlySet<string>) => toggled(now, id)),
    clear: (): void => setIds(new Set()),
  };
}

// Lines heard in order; `press` tells one press of *play* from the next, of the same dialog too.
export type Hearing = { lines: Line[]; press: number };

export function useOpened() {
  const line = useHashParam("line");
  const voice = useHashParam("voice");
  const [casting, setCasting] = useState<Casting | null>(null);
  const [many, setMany] = useState<string | null>(null);
  const [writing, setWriting] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Line[] | null>(null);
  const [hearing, setHearing] = useState<Hearing | null>(null);
  return {
    line, voice, casting, setCasting, many, setMany, writing, setWriting, removing, setRemoving, hearing,
    hear: (lines: Line[]): void => setHearing((now: Hearing | null) => ({ lines, press: (now?.press ?? 0) + 1 })),
    stopHearing: (): void => setHearing(null),
    showLine: (id: string): void => setHashParams({ line: id, voice: null }),
    showVoice: (id: string): void => setHashParams({ voice: id, line: null }),
  };
}

export type Opened = ReturnType<typeof useOpened>;

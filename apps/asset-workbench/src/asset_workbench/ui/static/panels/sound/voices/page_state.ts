// What the voices side shows and has open: what narrows the list, the line or the voice
// in the pane (in the address, so a link opens it), and which dialog is up.

import { useState } from "../../../vendor/hooks.module.js";
import { usePref } from "../../../lib/prefs.js";
import { setHashParams, useHashParam } from "../../../lib/route.js";
import { useHearing } from "../listen_bar.js";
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

export function useOpened() {
  const line = useHashParam("line");
  const voice = useHashParam("voice");
  const [casting, setCasting] = useState<Casting | null>(null);
  const [many, setMany] = useState<string | null>(null);
  const [writing, setWriting] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Line[] | null>(null);
  return {
    line, voice, casting, setCasting, many, setMany, writing, setWriting, removing, setRemoving, ...useHearing(),
    showLine: (id: string): void => setHashParams({ line: id, voice: null }),
    showVoice: (id: string): void => setHashParams({ voice: id, line: null }),
  };
}

export type Opened = ReturnType<typeof useOpened>;

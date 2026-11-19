// The engines an export writes for (the catalog's game export, a level's export): read from the
// server in its order, and drawn as cards, each with a line on what it writes (dialog consistency
// canvas 2026-11-18, 4A). An engine's name is a proper name; what it writes is the caller's words.

import type { ComponentChildren } from "preact";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { tw } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import type { OptionCard } from "../ui/options.js";

// An engine's id and its name.
export type EngineChoice = [string, string];

type UseEnginesOptions = { first: EngineChoice[]; after?: EngineChoice[] };

// The engines the server writes `writes` for, in its order, then `after` (the game export's
// plain); `first` while they are read, and when they cannot be (the banner says why).
export function useEngines(writes: "level" | "sheet", { first, after = [] }: UseEnginesOptions): EngineChoice[] {
  const showBanner = useBanner();
  const [choices] = useAnswer(() => api.levels.engines(writes)
    .then((engines): EngineChoice[] => [...engines.map((engine): EngineChoice => [engine.name, engine.label]), ...after]), [],
  { initial: first, onError: (error) => showBanner.error(error) });
  return choices ?? first;
}

// The engines as cards: the name, and under it `writes(id)`, what that engine writes (none said
// for an engine the caller has no words for).
export const engineCards = (engines: ReadonlyArray<EngineChoice>, writes: (id: string) => ComponentChildren | undefined): OptionCard[] =>
  engines.map(([id, label]) => ({ id, title: tw(label), body: writes(id) }));

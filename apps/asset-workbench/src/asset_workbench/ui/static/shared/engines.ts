// The engines a game export writes its sheets for: read from the server in its
// order. An engine's name is a proper name; what it writes is the caller's words.

import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";

// An engine's id and its name.
type EngineChoice = [string, string];

type UseEnginesOptions = { first: EngineChoice[]; after?: EngineChoice[] };

// The engines the server writes sheets for, in its order, then `after` (the game export's plain);
// `first` while they are read, and when they cannot be (the banner says why).
export function useEngines({ first, after = [] }: UseEnginesOptions): EngineChoice[] {
  const showBanner = useBanner();
  const [choices] = useAnswer(() => api.catalog.gameEngines()
    .then((engines): EngineChoice[] => [...engines.map((engine): EngineChoice => [engine.name, engine.label]), ...after]), [],
  { initial: first, onError: (error) => showBanner.error(error) });
  return choices ?? first;
}

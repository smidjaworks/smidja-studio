// Which features the page shows (settings › features), read from the server once as the page
// starts. app.tsx waits for `loadFlags()` before it reads the address, so a link to a place that is
// turned off already finds no route to it (lib/flags.ts holds what is off; the registries' own
// accessors leave it out). Should the server not answer, every feature stays on.
//
// The provider hands the answer (each feature with its switch, and the version running) to the
// settings › features section, the one part of the page that edits flags. A change reloads the
// page, as a change of language does: the places, routes, palette and keys are drawn afresh from
// the new switches, with nothing left of the old ones.

import { createContext } from "../vendor/preact.module.js";
import { useContext } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { takeFeatures } from "../lib/flags.js";

type FeaturesAnswer = Answer<"getFeatures">;
type FeatureChanges = BodyOf<"changeFeatures">["changes"];
export type Flags = { answer: FeaturesAnswer | null; change: (changes: FeatureChanges) => Promise<void> };

// Module state on purpose: read once for the page's life, before anything is drawn.
let answered: FeaturesAnswer | null = null;
let loading: Promise<void> | null = null;

export function loadFlags(): Promise<void> {
  loading ??= api.features.read().then(
    (answer) => { answered = answer; takeFeatures(answer.features); },
    () => { /* no answer: every feature stays on, and the page still works */ },
  );
  return loading;
}

// Turn some features, then draw the page again from the new switches; a refusal is thrown.
function changeFeatures(changes: FeatureChanges): Promise<void> {
  return api.features.change(changes).then(() => location.reload());
}

const FlagsContext = createContext<Flags>({ answer: null, change: changeFeatures });

type FlagsProviderProps = { children: Children };

export function FlagsProvider({ children }: FlagsProviderProps): JSX.Element {
  return <FlagsContext.Provider value={{ answer: answered, change: changeFeatures }}>{children}</FlagsContext.Provider>;
}

// For settings › features only: what the server said, and turning a feature.
export function useFlags(): Flags {
  return useContext(FlagsContext);
}

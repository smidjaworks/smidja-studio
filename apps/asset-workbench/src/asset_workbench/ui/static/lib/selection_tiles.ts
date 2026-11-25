// What edit's selection rule tiles show (canvas Av9UErvhCUZhjEPSGzscG4, S2): the frame with what a
// rule takes lit ("frame", B, the default) or the rule on a little sprite ("rule", A). Chosen in
// settings › appearance, *selection tiles show*, and remembered as a global pref (it belongs to no
// game); the selection tab redraws as soon as it is changed, the settings lying over it.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { pref, setPref } from "./prefs.js";

export type RuleTilePicture = "frame" | "rule";

const KEY = "edit.selection_tiles";
const listeners = new Set<() => void>();
const isPicture = (value: unknown): boolean => value === "frame" || value === "rule";

export const selectionTiles = (): RuleTilePicture => pref<RuleTilePicture>(KEY, "frame", isPicture);

export function setSelectionTiles(picture: RuleTilePicture): void {
  setPref(KEY, picture, { scope: "global" });
  listeners.forEach((listener) => listener());
}

// The choice as it stands, drawn again whenever it changes.
export function useSelectionTiles(): RuleTilePicture {
  const [, setTurn] = useState(0);
  useEffect(() => {
    const listener = (): void => setTurn((turn) => turn + 1);
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  }, []);
  return selectionTiles();
}

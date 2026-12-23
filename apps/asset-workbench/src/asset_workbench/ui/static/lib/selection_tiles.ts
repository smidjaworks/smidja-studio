// What edit's selection rule tiles show (canvas Av9UErvhCUZhjEPSGzscG4, S2): the frame with what a
// rule takes lit ("frame", B, the default) or the rule on a little sprite ("rule", A). Chosen in
// settings › appearance, *selection tiles show*, and remembered as a global pref (it belongs to no
// game); the selection tab redraws as soon as it is changed, the settings lying over it.

import { globalChoice } from "./global_choice.js";

export type RuleTilePicture = "frame" | "rule";

const picture = globalChoice<RuleTilePicture>("edit.selection_tiles", ["frame", "rule"], "frame");
export const setSelectionTiles = picture.set;
// The choice as it stands, drawn again whenever it changes.
export const useSelectionTiles = picture.use;

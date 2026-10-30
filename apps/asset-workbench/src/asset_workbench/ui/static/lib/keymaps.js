"use strict";

// The keymap as this app uses it: the scopes in the order settings lists them, named, and the
// keys kept in the shared preferences (`keymap`, global: every game shares them). Every place's
// scope is declared by the place's own module as it loads (lib/keymap.js `defineKeys`); app.js
// imports every place, so the list is whole before settings can be opened.

import { installOverrides, nameScopes } from "./keymap.js";
import { defineKnobs, installKnobs, nameKnobScopes } from "./knobs.js";
import { pref, setPref } from "./prefs.js";
import { w } from "./i18n.js";
// The build stages' keys and knobs, declared before any stage is shown (sprite-workbench's pages
// are served under /build-ui/ and load the first time one is opened).
import "/build-ui/stage_keys.js";

const PREF = "keymap";
const KNOBS_PREF = "knobs";

// The knobs no one place owns (lib/knobs.js): what the canvases share.
defineKnobs("canvas", {
  zoom_step: { default: 1.25, label: w("zoom step"), hint: w("the board's and a level's zoom buttons; edit has its own"), kind: "number", min: 1.1, max: 2, step: 0.05, unit: "×" },
});

export const SCOPES = [
  ["shell", w("shell")],
  ["board", w("board")],
  ["board.page", w("board page")],
  ["board.pick", w("board: what the writer reads")],
  ["gallery", w("gallery")],
  ["compare", w("compare")],
  ["library", w("library")],
  ["framesets", w("frame sets")],
  ["viewer", w("viewer")],
  ["players", w("players")],
  ["level", w("level")],
  ["level.play", w("level play")],
  ["story.step", w("story: a step")],
  ["story.map", w("story: the map")],
  ["story.step", w("story: a step")],
  ["story.map", w("story: the map")],
  ["pick", w("pick")],
  ["edit", w("edit")],
  ["edit.tools", w("edit tools")],
  ["compose", w("compose")],
  ["animate", w("animate")],
  ["settings", w("settings")],
];

const valid = (v) => !!v && typeof v === "object" && !Array.isArray(v)
  && Object.values(v).every((keys) => Array.isArray(keys) && keys.every((c) => typeof c === "string"));
const validKnobs = (v) => !!v && typeof v === "object" && !Array.isArray(v);

// After the preferences are read (and read again): the kept keys and knobs over the defaults.
export function loadKeymap() {
  nameScopes(SCOPES);
  installOverrides(pref(PREF, {}, valid), (overrides) => setPref(PREF, overrides, { scope: "global" }));
  nameKnobScopes([["shell", w("shell")], ["canvas", w("canvases")], ...SCOPES.slice(1)]);
  installKnobs(pref(KNOBS_PREF, {}, validKnobs), (values) => setPref(KNOBS_PREF, values, { scope: "global" }));
}

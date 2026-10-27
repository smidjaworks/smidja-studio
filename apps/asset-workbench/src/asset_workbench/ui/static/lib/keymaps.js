"use strict";

// The keymap as this app uses it: the scopes in the order settings lists them, named, and the
// keys kept in the shared preferences (`keymap`, global: every game shares them). Every place's
// scope is declared by the place's own module as it loads (lib/keymap.js `defineKeys`); app.js
// imports every place, so the list is whole before settings can be opened.

import { installOverrides, nameScopes } from "./keymap.js";
import { pref, setPref } from "./prefs.js";
import { w } from "./i18n.js";

const PREF = "keymap";

export const SCOPES = [
  ["shell", w("shell")],
  ["board", w("board")],
  ["gallery", w("gallery")],
  ["compare", w("compare")],
  ["library", w("library")],
  ["framesets", w("frame sets")],
  ["viewer", w("viewer")],
  ["players", w("players")],
  ["level", w("level")],
  ["level.play", w("level play")],
  ["pick", w("pick")],
  ["edit", w("edit")],
  ["edit.tools", w("edit tools")],
  ["compose", w("compose")],
  ["animate", w("animate")],
  ["settings", w("settings")],
];

const valid = (v) => !!v && typeof v === "object" && !Array.isArray(v)
  && Object.values(v).every((keys) => Array.isArray(keys) && keys.every((c) => typeof c === "string"));

// After the preferences are read (and read again): the kept keys over the defaults.
export function loadKeymap() {
  nameScopes(SCOPES);
  installOverrides(pref(PREF, {}, valid), (overrides) => setPref(PREF, overrides, { scope: "global" }));
}

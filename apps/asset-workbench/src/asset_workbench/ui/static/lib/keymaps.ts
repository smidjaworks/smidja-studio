// The keymap as this app uses it: the scopes in the order settings lists them, named, and the
// keys kept in the shared preferences (`keymap`, global: every game shares them). Every place's
// scope is declared by the place's own module as it loads (lib/keymap.js `defineKeys`); app.tsx
// imports every place, so the list is whole before settings can be opened. A scope that belongs
// to a place names its feature; while that place is turned off (settings › features,
// lib/flags.ts) its keys and knobs are left out of settings › keys and › behaviour.

import { installOverrides, nameScopes, type KeyOverrides } from "./keymap.js";
import { defineKnobs, installKnobs, nameKnobScopes, type KnobValues } from "./knobs.js";
import { pref, setPref } from "./prefs.js";
import { w } from "./i18n.js";
import { enabledOnly } from "./flags.js";
// The build stages' keys and knobs, declared before any stage is shown (the stage pages
// load the first time one is opened).
import "../stages/build/stage_keys.js";

const PREF = "keymap";
const KNOBS_PREF = "knobs";

// The knobs no one place owns (lib/knobs.js): what the canvases share.
defineKnobs("canvas", {
  zoom_step: { default: 1.25, label: w("zoom step"), hint: w("the board's and a level's zoom buttons; edit has its own"), kind: "number", min: 1.1, max: 2, step: 0.05, unit: "×" },
});

type KeyScope = { id: string; name: string; feature?: string };

const scope = (id: string, name: string, feature?: string): KeyScope => ({ id, name, feature });

export const SCOPES: ReadonlyArray<KeyScope> = [
  scope("shell", w("shell")),
  scope("board", w("board")),
  scope("board.page", w("board page")),
  scope("jobs", w("jobs page")),
  scope("prompts", w("prompts")),
  scope("assets", w("assets")),
  scope("review", w("review")),
  scope("compare", w("compare")),
  scope("frame_edit", w("edit with a pipeline")),
  scope("framesets", w("frame sets")),
  scope("viewer", w("viewer")),
  scope("viewer.crop", w("viewer: a crop")),
  scope("players", w("players")),
  scope("lists", w("lists")),
  scope("level", w("level"), "levels"),
  scope("level.play", w("level play"), "levels"),
  scope("story.step", w("story: a step"), "story"),
  scope("story.map", w("story: the map"), "story"),
  scope("story.flow", w("story: a dialog's flow"), "story"),
  scope("voices", w("voices"), "voices"),
  scope("pick", w("pick")),
  scope("edit", w("edit")),
  scope("edit.tools", w("edit tools")),
  scope("edit.filmstrip", w("edit: the filmstrip")),
  scope("compose", w("scene")),
  scope("animate", w("animate")),
  scope("settings", w("settings")),
];

const isRecord = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === "object" && !Array.isArray(value);
const isKeyOverrides = (value: unknown): value is KeyOverrides => isRecord(value)
  && Object.values(value).every((keys) => Array.isArray(keys) && keys.every((chord) => typeof chord === "string"));

// The scopes settings lists, [[id, name], …], and the ids of those it leaves out.
function listedScopes(): { listed: [string, string][]; hidden: string[] } {
  const shown = enabledOnly(SCOPES);
  return {
    listed: shown.map((entry): [string, string] => [entry.id, entry.name]),
    hidden: SCOPES.filter((entry) => !shown.includes(entry)).map((entry) => entry.id),
  };
}

// After the preferences are read (and read again): the kept keys and knobs over the defaults.
export function loadKeymap(): void {
  const { listed, hidden } = listedScopes();
  nameScopes(listed, hidden);
  installOverrides(pref<KeyOverrides>(PREF, {}, isKeyOverrides), (overrides) => setPref(PREF, overrides, { scope: "global" }));
  nameKnobScopes([["shell", w("shell")], ["canvas", w("canvases")], ...listed.slice(1)], hidden);
  installKnobs(pref<KnobValues>(KNOBS_PREF, {}, isRecord), (values) => setPref(KNOBS_PREF, values, { scope: "global" }));
}

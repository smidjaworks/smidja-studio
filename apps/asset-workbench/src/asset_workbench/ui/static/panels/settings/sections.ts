// The settings dialog's sections and rows (settings.tsx): the side list, every setting in its
// section's order (the server's from its registry, the page's own after the row each follows),
// and what a search finds. Pure, so the page only draws.

import type { ComponentType } from "preact";
import {
  IconChat, IconChecklist, IconComfy, IconDownload, IconExternal, IconFlag, IconGlobe, IconGrid, IconInfo, IconKeyboard, IconLibrary, IconMic, IconPalette, IconPipette, IconPlug, IconSliders, IconSparkles,
  IconTerminal, IconVolume, IconWindowRestore,
} from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";
import type { Binding } from "../../lib/keymap.js";
import type { KnobState } from "../../lib/knobs.js";
import type { FeatureSearchRow } from "../features_section.js";
import { tw, w } from "../../lib/i18n.js";

export type SettingsAnswer = Schema<"Settings">;
// What the form holds: the settings as read, and what was typed over them.
export type SettingsForm = Record<string, unknown>;
// `feature` names the feature a section belongs to (the palette leaves its entry out while that
// is off, lib/commands.ts); the side list has it only while the server sends it a row.
export type Section = { id: string; name: string; icon: ComponentType<IconProps>; about: string; feature?: string };

// A row of a section: one the server describes (its key as `id`), or one of the page's own.
// `experimental` and `added_in` are the server's mark of a row whose feature is experimental.
export type SettingRowDef = {
  id: string;
  section: string;
  label: string;
  hint?: string;
  group?: string;
  kind?: Schema<"SettingDescribed">["kind"];
  options?: { value: string; label: string }[];
  // A chips row whose chips may all be off.
  none_ok?: boolean;
  wide?: boolean;
  rows?: Schema<"Named">[];
  columns?: Schema<"Named">[];
  experimental?: boolean;
  added_in?: string;
  after?: string;
};
export type KeyScope = { id: string; name: string; actions: Record<string, Binding> };
export type KnobScope = { id: string; name: string; knobs: Record<string, KnobState> };
type KeySearchRow = { id: string; section: "keys"; label: string; hint: string; scope: KeyScope; action: string; binding: Binding };
type KnobSearchRow = { id: string; section: "behaviour" | "sound"; label: string; hint: string; knobScope: KnobScope; knob: string; def: KnobState };
// What a search can find: a setting, a feature, a key or a knob.
export type FoundRow = SettingRowDef | FeatureSearchRow | KeySearchRow | KnobSearchRow;

// The side list; a string heads the sections after it. Each id is also a palette command
// (app/commands.ts) and the section's name in the address (#/settings/<id>).
export const SECTIONS: (string | Section)[] = [
  w("services"),
  { id: "connections", name: w("connections"), icon: IconPlug, about: w("what the workbench talks to, and whether each one answers") },
  { id: "comfyui", name: w("ComfyUI"), icon: IconComfy, about: w("generate, refine and describe render here") },
  { id: "llm", name: w("LLM"), icon: IconSparkles, about: w("writes and rewrites prompts, and answers in the board chat") },
  { id: "web_search", name: w("web search"), icon: IconGlobe, about: w("the board chat's web line searches through this"), feature: "web-search" },
  { id: "voice_server", name: w("voice server"), icon: IconMic, about: w("makes the characters' voices, records their lines and makes sound effects, on this computer"), feature: "voices" },
  { id: "model_prompts", name: w("model prompts"), icon: IconChat, about: w("what the workbench says to a model, in its own words; edit one to change what every later call sends") },
  { id: "models", name: w("models"), icon: IconChecklist, about: w("the models the starter pipelines run, and others known to work; what each licence lets you do") },
  w("workbench"),
  { id: "library", name: w("assets"), icon: IconLibrary, about: w("where kept pictures land, for every game") },
  { id: "gallery", name: w("tiles and viewer"), icon: IconGrid, about: w("what tiles and the viewer show in each place; a place's show… menu changes it there") },
  { id: "sound", name: w("playback"), icon: IconVolume, about: w("how loud clips and tracks play, in every game") },
  { id: "programs", name: w("programs"), icon: IconExternal, about: w("the image editors “open a copy in…” offers") },
  { id: "window", name: w("window"), icon: IconWindowRestore, about: w("where another game opens: this window, a new one, or ask each time") },
  { id: "appearance", name: w("appearance"), icon: IconPalette, about: w("how the workbench looks and which language it speaks") },
  { id: "palettes", name: w("palettes"), icon: IconPipette, about: w("named colours kept for every game: generate's palette, the colour box and the board's swatches offer them") },
  { id: "features", name: w("features"), icon: IconFlag, about: w("what the workbench shows; turn a part off to hide it everywhere") },
  { id: "keys", name: w("keys"), icon: IconKeyboard, about: w("what each key does, in every place; click a key to change it") },
  { id: "behaviour", name: w("behaviour"), icon: IconSliders, about: w("how the places behave: sizes, steps and delays, for every game") },
  { id: "log", name: w("log"), icon: IconTerminal, about: w("a dock along the page's foot: what the workbench does, live") },
  { id: "updates", name: w("updates"), icon: IconDownload, about: w("which version this is, and whether a newer one is out") },
  { id: "about", name: w("about the app"), icon: IconInfo, about: w("what this copy runs on and where it keeps things, for a bug report") },
];
export const PAGES: Section[] = SECTIONS.filter((section): section is Section => typeof section !== "string");
export const TABS = PAGES.map((section) => section.id);
export const sectionName = (id: string): string => tw(PAGES.find((section) => section.id === id)?.name ?? id);

// The side list as it stands now: a feature's section is there only while the server sends its
// rows (a row of a feature that is off is not sent).
export const sectionsShown = (rows: SettingRowDef[]): (string | Section)[] => SECTIONS.filter((section) =>
  typeof section === "string" || !section.feature || rows.some((row) => row.section === section.id));

// Every setting, in its section's order: what a section draws and what the search reads. The
// server's settings come from its registry (settings_registry.py, sent as `settings.described`:
// key, section, label, hint, kind, options, wide); these are the page's own rows, which the
// server does not keep, each after the row it follows.
const PAGE_ROWS: SettingRowDef[] = [
  { id: "programs", section: "programs", after: "library_path", label: w("programs images open in"), hint: w("Aseprite, Clip Studio Paint, Photoshop, GIMP, Krita, and what editors.yaml adds") },
  { id: "theme", section: "appearance", after: "programs", label: w("theme"), hint: w("plum dusk or light; dark mode lies over either"), wide: true },
  { id: "language", section: "appearance", after: "theme", label: w("language"), hint: w("changing it reloads the page") },
  { id: "selection_tiles", section: "appearance", after: "language", label: w("selection tiles show"), hint: w("edit › selection: the frame with what a rule takes lit, or the rule on a little sprite") },
  { id: "forges", section: "llm", after: "target_model", label: w("forges"), hint: w("the rules prompts are written by, one forge per target model; import your own as a .md file"), wide: true },
  { id: "sound_volume", section: "sound", group: w("players"), label: w("volume"), hint: w("where a clip or a track starts; the slider in a player changes it too") },
  { id: "clip_opens_muted", section: "sound", group: w("players"), label: w("a clip opens muted"), hint: w("on: every clip opens muted, and unmuting one does not carry to the next") },
  { id: "hover_sound", section: "sound", group: w("previews"), label: w("hover previews play sound"), hint: w("a clip pointed at in a grid plays aloud, at the volume above; silent while something else plays") },
  { id: "open_game_in", section: "window", label: w("another game opens"), hint: w("in this window, in a new one, or ask each time; a game that has a window shows it") },
  { id: "check_now", section: "updates", after: "update_check", label: w("check now"), hint: w("asks the release feed at once") },
];

export function rowsFrom(described: Schema<"SettingDescribed">[] = []): SettingRowDef[] {
  const rows: SettingRowDef[] = [];
  const add = (row: SettingRowDef): void => { rows.push(row); PAGE_ROWS.filter((own) => own.after === row.id).forEach(add); };
  described.forEach((setting) => add({ ...setting, id: setting.key }));
  PAGE_ROWS.filter((own) => !rows.includes(own)).forEach((own) => rows.push(own));
  return rows;
}

// A search's words, without case or accents ("slozka" finds "složka").
const fold = (text: unknown): string => String(text ?? "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

export function matches(row: FoundRow, query: string): boolean {
  const said = fold([tw(row.label), tw(row.hint), sectionName(row.section), row.label, row.hint].join(" "));
  return fold(query).split(/\s+/).filter(Boolean).every((word) => said.includes(word));
}

// Each key action is a row the search can find, under "keys › <place>".
export const keySearchRows = (scopes: KeyScope[]): KeySearchRow[] => scopes.flatMap((scope) => Object.entries(scope.actions)
  .map(([id, binding]) => ({ id: `key:${scope.id}.${id}`, section: "keys" as const, label: binding.label, hint: scope.name, scope, action: id, binding })));

// The knobs settings › playback draws in its players group, not behaviour: the players' seek.
export const SOUND_KNOBS = "players";
// The players' knobs, which settings › playback draws and resets beside its own rows.
export const playersOf = (scopes: ReadonlyArray<KnobScope>): KnobScope | undefined => scopes.find((scope) => scope.id === SOUND_KNOBS);
export const knobSection = (scope: string): "behaviour" | "sound" => (scope === SOUND_KNOBS ? "sound" : "behaviour");

// Each knob likewise, under "behaviour › <place>" (the players' under "playback").
export const knobSearchRows = (scopes: KnobScope[]): KnobSearchRow[] => scopes.flatMap((scope) => Object.entries(scope.knobs)
  .map(([id, knob]) => ({ id: `knob:${scope.id}.${id}`, section: knobSection(scope.id), label: knob.label, hint: knob.hint || scope.name, knobScope: scope, knob: id, def: knob })));

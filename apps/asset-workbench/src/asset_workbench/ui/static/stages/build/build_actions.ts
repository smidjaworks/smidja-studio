// The build page's actions (build.tsx): what "+ import…" and "this set" do, the newer renders
// added, a derive made and said, and the two menus offered to the ctrl+K palette.

import * as api from "../../lib/api.js";
import { useCommands } from "../../lib/commands.js";
import { imports, savedKindOf, thisSetRows } from "./build_setbar.js";
import type { BuildBase } from "./build.js";
import { assignSavedSheet, duplicateSet, frameSubject, openFrameEdit } from "../../shared/set_make.js";
import { runMake } from "../../shared/make_list.js";
import { belongsLabel } from "../../shared/belongs_to.js";
import { t, tn } from "../../lib/i18n.js";
import { workingWhile } from "../../ui/banner.js";
import { replacedText, trimVersions, trimmedText } from "./version_keep.js";

// What a derive made, said in the banner: its new size, or its height and how many were rescaled.
// (The answer's resize and normalise are open objects in the schema; these are their fields.)
function derivedSize(built: Answer<"deriveFrameSet">): string {
  const resize = built.resize as { to: number[] } | null;
  const normalise = built.normalise as { median: number; scales: (number | null)[] } | null;
  return resize
    ? t(" at {width}×{height}", { width: resize.to[0], height: resize.to[1] })
    : normalise
    ? t(" at {median} px tall ({n} rescaled)", { median: normalise.median, n: normalise.scales.filter((scale) => scale != null).length })
    : "";
}

// What a derive saved, said in the banner: the set's next version, or a new set and what it came from.
function derivedLine(built: Answer<"deriveFrameSet">): string {
  const size = derivedSize(built);
  if (built.version) return t("saved v{n} of {name}{size}: {what}", { n: built.version.n, name: built.name, size, what: built.version.what });
  const from = built.source!.set; // a derived set always names the one it was made from
  return t("made {name}{size} from {from}; {from} is unchanged", { name: built.name, size, from });
}

// What a recolour made, said in the banner: the sets, the variation, and a sheet that was not packed.
function recolouredLine(made: Answer<"recolourSets">): string {
  const names = made.sets.map((set) => set.name).join(", ");
  const variant = made.variant ? " · " + t("{name} is in the catalog", { name: made.variant.name }) : "";
  const notes = made.sets.filter((set) => set.note).map((set) => `${set.name}: ${set.note}`);
  return t("made {names} in the look {look}; the originals are unchanged", { names, look: made.look.name }) + variant + (notes.length ? ` · ${notes.join("; ")}` : "");
}

// The set bar's actions: add the newer renders, derive, duplicate, open, assign, and the menus.
export function setActions(build: BuildBase) {
  const { props, state, showBanner, reread, sheets, newer } = build;
  const failed = (error: unknown) => showBanner.error(error as Error); // what an api call throws
  const adding = tn(newer.length, "adding {n} render to {set}…", "adding {n} renders to {set}…", { set: state?.active ?? "" });
  const addNewer = () => workingWhile(showBanner, adding, api.build.make({ render_ids: newer, name: state!.active!, mode: "add" } as BodyOf<"buildFrameSet">)) // the bar offers it only on an open set; the order has the server's default
    .then((result) => {
      showBanner.done(t("added {n} to {set}: now {count} frames", { n: newer.length, set: result.name, count: result.frames.length }));
      sheets.setAdded((count: number) => count + 1);
      reread();
    }).catch(failed);
  // Edit's "remove background", "resize" and "normalise": the open set's next version (A1), the
  // versions before it the way back; or, from "save as a new set…", a new set made from the open one
  // and opened in its place, the open one unchanged.
  // A version that replaces says what came of the current (3A); the keep-the-newest switch trims after it (3B).
  const derive = (body: BodyOf<"deriveFrameSet">) => api.build.derive(body).then(async (built) => {
    const trimmed = built.version ? await trimVersions() : 0;
    const notes = built.notes && built.notes.length ? [built.notes.join("; ")] : [];
    const replaced = built.replaced ? [replacedText(built.replaced)] : [];
    showBanner.done([derivedLine(built), ...replaced, trimmedText(trimmed), ...notes].filter(Boolean).join(" · "));
    reread();
    return built;
  });
  // Edit's "recolour · new set…": the look laid on the chosen sets as new sets, the open set's opened.
  const recolour = (body: BodyOf<"recolourSets">) => build.track(t("recolouring"), (id: string) => api.recolour.sets(body, id), { stage: "edit" })
    .then((made: Answer<"recolourSets">) => {
      if (!("sets" in made)) return made;
      showBanner.done(recolouredLine(made));
      reread();
      return made;
    });
  const importFrom = (door: string) => (door === "renders" ? props.onNewSet() : sheets.open("importing", door));
  const thisSet = (action: string) => {
    if (action === "duplicate") duplicate(build, failed);
    else if (action === "mirror") sheets.open("mirroring", true);
    else if (action === "qwen-edit") editSet(build);
    else if (action === "moves") runMake("make:moves", [frameSubject(state!.active!, 0)]).catch(failed); // enabled only on an open set
    else if (action === "manage") props.onManage();
    else if (action === "pick") props.onStart?.("pick");
    else if (action === "rename") sheets.open("renaming", state!.active!); // the menu is enabled only on an open set
    else if (action === "remove") sheets.open("removing", state!.active!); // the menu is enabled only on an open set
    else if (action === "size") sheets.setSizeAsk((count: number) => count + 1);
    else if (action === "recolour") sheets.setRecolourAsk((count: number) => count + 1);
    else if (action === "assign") assignSaved(build, failed);
    else if (action === "belongs") sheets.open("belonging", state!.active!); // offered only for an open set with a row
    else if (action === "versions") sheets.open("versioning", { only: null });
  };
  // A version row's ×: the same question, that version alone ticked.
  const removeVersion = (n: number) => sheets.open("versioning", { only: n });
  const open = (setName: string) => workingWhile(showBanner, t("opening {name}…", { name: setName }), api.build.open(setName)).then(reread).catch(failed);
  // The set bar's version select: the current switched to the chosen version (none is made),
  // every place reads it.
  const makeCurrent = (n: number): Promise<unknown> => workingWhile(showBanner, t("switching to v{n}…", { n }), api.build.makeCurrent(n))
    .then((answer) => { showBanner.done(t("v{n} is the current", { n: answer.made.n })); reread(); }).catch(failed);
  return { addNewer, derive, recolour, importFrom, thisSet, open, makeCurrent, removeVersion };
}

// "edit with a pipeline…": the open set's dialog (frame_edit.tsx); the set it makes is listed.
function editSet({ state, reread }: BuildBase): void {
  const open = state!; // "this set" acts only on an open set
  const active = open.sets.find((set) => set.name === open.active);
  if (!active) return;
  openFrameEdit({ set: active.name, count: active.count, taken: open.sets.map((set) => set.name) }, { onMade: reread });
}

// An unchanged copy of the open set (shared/set_make.tsx).
function duplicate({ state, showBanner, reread }: BuildBase, failed: (error: unknown) => void) {
  const open = state!; // "this set" acts only on an open set
  workingWhile(showBanner, t("copying {name}…", { name: open.active! }), duplicateSet(open.active!, open.sets.map((set) => set.name))) // "this set" acts only on an open set
    .then((line) => { showBanner.done(line); reread(); }).catch(failed);
}

// The newest sheet or animation saved from the open set, offered to the catalog.
function assignSaved({ props, state, showBanner, sheets }: BuildBase, failed: (error: unknown) => void) {
  assignSavedSheet(state!.active!, savedKindOf(props.name) ?? undefined) // "this set" acts only on an open set
    .then((found) => (found.saved ? sheets.open("assigning", found.saved) : showBanner(found.missing))).catch(failed);
}

// The set bar's two menus, offered to the ctrl+K palette while a set is open.
export function useBuildCommands({ props, state, characters }: BuildBase, { thisSet, importFrom }: Pick<ReturnType<typeof setActions>, "thisSet" | "importFrom">) {
  const active = state && state.active;
  const activeSet = state && state.sets.find((set) => set.name === state.active);
  const belongs = activeSet && activeSet.id ? belongsLabel(activeSet.character_id, characters) : null;
  useCommands(active ? t("on {set}", { set: active }) : t("frames"), active
    ? [
      ...thisSetRows(active, !!(activeSet && activeSet.external), props.name, belongs)
        .flatMap((item) => (item === "divider" ? [] : [item]))
        .map((item) => ({ id: item.id, label: item.label, detail: t("this set · {what}", { what: item.desc }), disabled: item.disabled, run: () => thisSet(item.id) })),
      ...imports().map((item) => ({ id: "import:" + item.id, label: t("import {what}", { what: item.label }), detail: t("+ import… · {what}", { what: item.desc }), run: () => importFrom(item.id) })),
    ]
    : []);
}

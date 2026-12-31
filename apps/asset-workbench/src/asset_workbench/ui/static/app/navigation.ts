// What moves the shell between projects, places and steps: opening a project (from the
// address, the library's lineage or the palette), a place of the rail on the step its half was
// last on, a place opened on something the address carries, and the catalog on an entry.

import * as api from "../lib/api.js";
import { hashPath, placeHref, setHashParams } from "../lib/route.js";
import { setPref } from "../lib/prefs.js";
import { t, tn } from "../lib/i18n.js";
import type { PlaceParams } from "../lib/route.js";
import { coverPlace, openingWhile } from "../lib/boot.js";
import { workingWhile } from "../ui/banner.js";
import type { Toaster } from "../ui/banner.js";
import { gameNameAt, openingText, openingTextOf } from "../shared/game_names.js";
import { sameFolder } from "../lib/system.js";
import { NEW_AREA, showArea } from "../stages/catalog/backgrounds.js";
import { showItem } from "../stages/catalog/catalog.js";
import { showCharacter } from "../stages/catalog/characters.js";
import type { View as CatalogView } from "../stages/catalog/character_head.js";
import type { Lineage as CatalogLineage } from "../stages/catalog/state.js";
import type { HistoryNode } from "../shared/history_model.js";
import { CLI_ID, firstStepOf, halfOf, halfOfPlace, isBuildHalf, resumeBuildStep, resumeStage } from "./steps.js";
import { keyOf } from "./stage.js";
import { askForGame } from "./open_game.js";
import { relocater } from "./relocate_game.js";
import { switchGame } from "./game_switch.js";
import type { GameWindowAsk } from "./game_switch.js";
import type { ShellCore } from "./core.js";
import type { Studio } from "./projects.js";

// Where an output came from, as the catalog and the library name it: the project that made it and,
// for a frame set, the set (and, with the scene step, the sheet animation the scene rides: the
// catalog's *open in scene*).
// `sheet`: a sheet of the set's to open on the sheet place (the assets' *by source*).
export type Lineage = Omit<CatalogLineage, "set"> & { set?: string; sheet?: string };
// A palette hit, with what was typed to find it.
type PaletteHit = Schema<"SearchHit"> & { q?: string };

// What the address had open of the game left: another game has no such quest or dialog.
const LAST_GAMES = { quest: null, dialog: null };

// Another game opened by `work`: under the opening cover from the click (lib/boot.ts); past the
// cover's patience, a working toast.
const openingGame = <T>(showBanner: Toaster, words: string, work: Promise<T>): Promise<T> =>
  openingWhile(words, work, () => showBanner.working(words));

// Something of the game at `path` opened by `work`, said as `words`: the game already open stays on
// screen under a toast; another one opens under the cover.
function openingIn<T>(core: ShellCore, path: string, words: string, work: Promise<T>): Promise<T> {
  const { studio } = core.projects;
  const isOpen = !!studio && (sameFolder(studio.folder, path) || sameFolder(studio.game_folder, path));
  return isOpen ? workingWhile(core.showBanner, words, work) : openingGame(core.showBanner, openingText(gameNameAt(path)), work);
}

// Opening and closing projects. `keepPlace` stays in the place shown (a tab chosen); otherwise the
// project's steps come up. `name` is a step asked for by the address; it wins over the one the
// project was last on.
function projectOpeners(core: ShellCore) {
  const { projects, showBanner } = core;
  const landOn = (answer: Studio, id: string, name: string | null | undefined, keepPlace = false) => {
    // Another game's place reads everything anew: it does so under the cover, whichever way led here.
    if (id !== core.activeId) coverPlace(openingTextOf(id, answer.game_folder));
    if (!keepPlace) core.place.setLibraryOpen(false);
    // Marked active at once, so the list read before the open never shows it as a second, unlisted tab.
    if (id !== CLI_ID) projects.setEntries((list) => list.map((entry) => ({ ...entry, is_active: entry.id === id })));
    projects.take(answer);
    core.asks.setOpenAsk(null);
    core.asks.setGodotAsk(null);
    if (name) core.steps.setStage(id, name);
    projects.refresh();
  };
  const openEntry = (id: string, name?: string | null, keepPlace = false, isAnother = false) => {
    openingGame(showBanner, openingTextOf(id), api.projects.open(id))
      .then((answer) => { if (isAnother) setHashParams(LAST_GAMES); return landOn(answer, id, name ?? core.steps.stageById[keyOf(id)], keepPlace); })
      .catch((error) => showBanner.error(error));
  };
  return {
    landOn, openEntry,
    // Another game in this window, as a game tab did: the place shown stays unless a step is asked for.
    openHere: (id: string, step?: string | null) => openEntry(id, step, !step, true),
    // A game taken off the list, opened again with the label and output folder it had.
    reopen: (entry: { path: string; label: string; output_root?: string | null }) => {
      openingGame(showBanner, openingText(entry.label),
        api.projects.openPath(entry.path, { label: entry.label, output_root: entry.output_root || undefined }))
        .then(([answer, id]) => landOn(answer, id, null))
        .catch((error) => showBanner.error(error));
    },
  };
}

type ProjectOpeners = ReturnType<typeof projectOpeners>;

// The open set's scene rides `base`, when its saved sheet carries an animation of that name;
// its layers and holds stay as they are.
function chooseSceneBase(base: string): Promise<unknown> {
  return api.build.composeState().then((now) => {
    if (!now.sheet || now.base.animation === base || !now.base.animations.some((animation) => animation.name === base)) return null;
    return api.build.composeLayers(now.document.layers, base, now.document.holds || {});
  });
}

// The project a lineage names; one with none is the server's to refuse, as it always was.
const pathOf = (lineage: Lineage): string => lineage.project_path as string;

// From the library: back to the frame set an output was built from, or to the renders behind it,
// in the project that made it (found, or added, by path).
function lineageOpeners(core: ShellCore, { landOn }: ProjectOpeners) {
  const { showBanner } = core;
  return {
    // `step` null opens the set where it would resume (the frame sets place: resumeBuildStep).
    openFrameSet: (lineage: Lineage, step: string | null = "pick") => {
      const set = lineage.set as string; // a frame set's lineage names its set
      const opened = api.projects.openPath(pathOf(lineage))
        .then(([, id]) =>
          api.build.open(set)
            .then(() => (lineage.sheet ? api.build.openSheet(lineage.sheet) : null))
            .then(() => (step === "compose" && lineage.base ? chooseSceneBase(lineage.base) : null))
            .then(() => Promise.all([api.state(), step ? null : api.events()]))
            .then(([answer, log]) => landOn(answer, id, step || resumeBuildStep(log ? log.events : [], set))));
      openingIn(core, pathOf(lineage), openingText(set), opened).catch((error) => showBanner.error(error));
    },
    // The project at `path` made the open one, without leaving the place shown: the catalog's
    // missing directions render on the line of the project their frame set is in.
    // A null path is the server's to refuse, as it always was.
    openProjectAt: (path: string | null) => api.projects.openPath(path as string).then(([answer]) => {
      core.projects.take(answer);
      core.projects.refresh();
      return answer;
    }),
    openRenders: (lineage: Lineage) => {
      openingIn(core, pathOf(lineage), t("opening the renders…"), api.projects.openPath(pathOf(lineage)))
        .then(([answer, id]) => { landOn(answer, id, null); core.place.setPlace("assets"); })
        .catch((error) => showBanner.error(error));
    },
  };
}

// A place opened on something: its address written whole first, so the place, drawn again, reads
// what to show from it (the route written after finds the path already there).
function placeVisits(core: ShellCore) {
  const { address, place } = core;
  const visitPlace = (target: string, params: PlaceParams) => {
    history.pushState(null, "", placeHref(target, params));
    address.routeSeen.current = hashPath(location.hash);
    place.setPlace(target);
    core.asks.revisit();
  };
  return {
    visitPlace,
    // The assets opened on what `params` ask (?state=&q=).
    visitAssets: (params: PlaceParams) => visitPlace("assets", params),
    // The game place opened on one of its tabs ("manage pipelines…").
    visitGame: (tab: string | null) => visitPlace("game", { tab }),
    // A character, an asset or a background in the catalog, open there (its form, or its drawer).
    openInCatalog: (kind: string, id: string, view: CatalogView | null = null) => {
      if (kind === "character") showCharacter(id, view);
      else showItem({ kind: kind as "asset" | "background", id }); // the catalog makes only these besides characters
      core.catalog.setTab(kind === "character" ? "characters" : `${kind}s`);
      place.setPlace("catalog");
      core.asks.revisit();
    },
    // An area in the catalog's backgrounds, or, with none named, the form of a new one.
    openArea: (id: string | null) => {
      showArea(id ?? NEW_AREA);
      core.catalog.setTab("backgrounds");
      place.setPlace("catalog");
      core.asks.revisit();
    },
  };
}

// A place of the rail chosen. Generate, edit, sheet and layers show the project's steps, on the
// step that place was last on: a frames place starts on its own step, generate where the project
// would resume.
function goPlaceOf(core: ShellCore) {
  return (id: string | undefined) => {
    const half = id ? halfOfPlace(id) : undefined;
    if (!half) { if (id) core.place.setPlace(id); return; }
    core.place.setPlace("projects");
    const { activeId } = core;
    if (!activeId || halfOf(core.steps.stage) === half) return;
    const last = core.lastStep.current[activeId]?.[half];
    core.steps.setStage(activeId, last || (isBuildHalf(half) ? firstStepOf(half)
      : resumeStage({ studio: core.projects.studio, pipeline: core.pipelines.activePipeline, buildOnly: false })));
  };
}

type Visits = ReturnType<typeof placeVisits> & ReturnType<typeof lineageOpeners> & ProjectOpeners;

// A palette hit opened: go where it lives. `step` is the build step Tab chose for a set or project.
function openHit(core: ShellCore, go: Visits, hit: PaletteHit, step?: string | null): void {
  const { place, activeId } = core;
  if (hit.kind === "project") {
    place.setPlace("projects");
    if (hit.id !== activeId) switchGame(core, go.openHere, { id: hit.id, label: hit.label }, step).catch((error) => core.showBanner.error(error));
    else if (step) core.steps.setStage(activeId, step);
  } else if (hit.kind === "frameset") {
    go.openFrameSet({ project_path: hit.project as string, set: hit.id }, step || "pick"); // a set's hit names its project
  } else if (["character", "asset", "background"].includes(hit.kind)) {
    go.openInCatalog(hit.kind, hit.id);
  } else if (hit.kind === "library") {
    // Narrowed by what was typed, so the entry is among what the library shows, and opened.
    go.visitPlace("assets", { q: hit.q, item: hit.id, state: "all" });
  } else if (hit.kind === "prompt") {
    setPref("prompts_place.query", hit.q || "", { scope: "global" });
    go.visitPlace("prompts", { item: hit.id });
  }
}

// A step of an item's history was opened (shared/history.tsx): go where the item is and
// open it there: a render, or a kept picture, in the assets (a render's asset has its id).
function openHistoryNode(core: ShellCore, go: Visits, node: HistoryNode): void {
  const { address, place } = core;
  if (node.kind === "frameset") {
    go.openFrameSet({ project_path: node.project as string, set: node.id }); // a set's node names its project
  } else if (node.kind === "library" || node.here) {
    const params = { item: node.id, state: "all" };
    if (place.place === "assets") setHashParams(params, { push: true });
    else address.pendingParams.current = params;
    place.setPlace("assets");
  } else {
    address.pendingParams.current = { item: node.id, state: "all" };
    go.openRenders({ project_path: node.project as string }); // a render's node names its project
  }
}

// Everything above, for this draw of the shell.
export function shellActions(core: ShellCore) {
  const openers = projectOpeners(core);
  const go: Visits = { ...openers, ...lineageOpeners(core, openers), ...placeVisits(core) };
  const goPlace = goPlaceOf(core);
  return {
    ...go, goPlace,
    // Another game, in this window or a window of its own (app/game_switch.ts).
    switchGame: (game: GameWindowAsk) => { switchGame(core, go.openHere, game).catch((error) => core.showBanner.error(error)); },
    openHit: (hit: PaletteHit, step?: string | null) => openHit(core, go, hit, step),
    openHistoryNode: (node: HistoryNode) => openHistoryNode(core, go, node),
    // `intent` is "frames" when the footage door (or the menu's frames item) was used.
    addProject: (intent: string) => askForGame(core, go.landOn, intent === "frames" ? "frames" : "idea"),
    // A listed game whose folder is not found here, read from where it is now.
    relocateEntry: relocater(core, go.landOn),
    // What was added to the catalog from pictures (the gallery's renders, the library's pictures).
    madeInCatalog: (made: { kind: string; id: string; name: string; view?: CatalogView; isNew?: boolean }) => {
      if (made.isNew !== false) core.showBanner.done(t("made {name}", { name: made.name }));
      core.projects.bump();
      go.openInCatalog(made.kind, made.id, made.view ?? null);
    },
    // A frame set built from pictures (the gallery's build, rotate): the project's `then` step opens on it.
    built: (result: { name: string; frames: unknown[]; notes: string[] }, then: string) => {
      core.showBanner.done(t("built {name}: {frames}", { name: result.name, frames: tn(result.frames.length, "{n} frame", "{n} frames") }) +
        (result.notes.length ? ` · ${result.notes.join("; ")}` : ""));
      core.projects.bump();
      core.place.setPlace("projects");
      core.steps.setStage(core.activeId, then);
    },
  };
}

export type ShellActions = ReturnType<typeof shellActions>;

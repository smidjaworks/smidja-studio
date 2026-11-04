"use strict";

// The root: a title bar, the open projects as tabs, the stepper, and
// one stage at a time. Project selection, stage navigation, the chosen pipeline
// and settings live here; each stage fetches and owns its own data.

import { render } from "./vendor/preact.module.js";
import { useEffect, useRef, useState } from "./vendor/hooks.module.js";
import { html } from "./lib/html.js";
import { folderName } from "./lib/format.js";
import { applyRememberedTheme, useTheme } from "./lib/hooks.js";
import { loadPrefs, pref, setPref } from "./lib/prefs.js";
import { applyRememberedLanguage } from "./lib/language.js";
import { formatRoute, hashPath, isPlace, navItems, parseRoute, respellOld, setHashParams } from "./lib/route.js";
import { FlagsProvider, loadFlags } from "./state/flags.js";
import { BannerProvider, useBanner } from "./ui/banner.js";
import { JobsPill, ProgressProvider, useJobs, useLiveJob, useRenderLine, useViewer } from "./state/progress.js";
import { setShowDefaults } from "./lib/show_parts.js";
import { OPEN_SETTINGS_EVENT } from "./shared/show_menu.js";
import { RefineProvider, useRefineLoops } from "./state/refine.js";
import { ComfyHealthProvider, useComfyHealth } from "./state/comfy.js";
import { offered, UPDATE_SEEN_PREF, UPDATE_TOLD_PREF, UpdatesProvider, useUpdates } from "./state/updates.js";
import { ServerHealthProvider } from "./state/server.js";
import { ComfyStatus } from "./shared/comfy_status.js";
import { PipelineIcon, kindOf } from "./shared/pipeline_kind.js";
import { MenuButton } from "./ui/menus.js";
import { IconChevronDown, IconClock, IconGear, IconMoon, IconPause, IconPlay, IconPlus, IconTerminal, IconX } from "./ui/icons.js";
import * as api from "./lib/api.js";
import { ActivityRail } from "./panels/activity/activity.js";
import { LogDock, useLogErrors } from "./panels/log/log.js";
import { Settings, TABS as SETTINGS_TABS, sectionName } from "./panels/settings/settings.js";
import { CommandPalette } from "./panels/command.js";
import { OpenDialog } from "./stages/open.js";
import { Landing } from "./stages/landing.js";
import { PipelineStage } from "./stages/pipeline.js";
import { PromptsStage } from "./stages/prompts/prompts.js";
import { GenerateStage } from "./stages/generate/generate.js";
import { GenerateTabs, tabNames } from "./stages/generate_tabs.js";
import { PipelineDialog } from "./stages/pipeline_dialog.js";
import { AssetsView } from "./stages/assets/assets.js";
import { OPEN_ITEM_EVENT } from "./shared/history.js";
import { PlacesRail } from "./panels/places.js";
import { Stepper } from "./panels/stepper.js";
import { PromptsPlace } from "./panels/prompts_place.js";
import { GamePlace } from "./panels/game.js";
import { LevelsPlace } from "./panels/level/levels.js";
import { StoryPlace } from "./panels/story/story.js";
import { BoardPlace, showOnBoard } from "./panels/board/board.js";
import { FrameSetsPlace } from "./panels/frame_sets.js";
import { BuildStage } from "./stages/build/build.js";
import { CatalogView, showItem } from "./stages/catalog/catalog.js";
import { showCharacter } from "./stages/catalog/characters.js";
import { CatalogTabs } from "./stages/catalog/row.js";
import { TABS, useCatalog } from "./stages/catalog/state.js";
import { defineKeys, useKeymap } from "./lib/keymap.js";
import { loadKeymap } from "./lib/keymaps.js";
import { defineKnobs } from "./lib/knobs.js";
import { useCommands } from "./lib/commands.js";
import { Loading } from "./ui/empty.js";
import { MergeDialog, SourcesDialog } from "./shared/games.js";
import { t, tn, tw, w } from "./lib/i18n.js";

// Which features are on (settings › features), before anything reads the places or the address:
// the router, the rail, the palette and the keys are drawn from the places turned on.
await loadFlags();

// The chain has two halves, each a place of the rail: make is *generate* (prompts to renders)
// and build is *compose* (frames to a sheet and its animations, sprite-workbench's own pages).
// A step's id is what the server and the stages call it; its name is what the stepper and the
// address say (the generate step reads "render" and the compose step "scene", so no place holds
// a step of its own name). A build step's `event` is the activity event that says it has been
// saved for a frame set. What each make step draws is `makeViews` in App; the build steps are
// one BuildStage.
const STEPS = [
  { id: "pipeline", name: w("pipeline"), half: "make" },
  { id: "prompts", name: w("prompts"), half: "make" },
  { id: "generate", name: w("render"), half: "make" },
  { id: "pick", name: w("pick"), half: "build", event: "picked" },
  { id: "edit", name: w("edit"), half: "build", event: "cutout" },
  // The sheet step packs the frames and names the animations the sheet carries.
  { id: "pack", name: w("sheet"), half: "build", event: "packed" },
  { id: "compose", name: w("scene"), half: "build", event: "composed" },
];
const MAKE_STEPS = STEPS.filter((s) => s.half === "make");
const BUILD_STEPS = STEPS.filter((s) => s.half === "build");
// The rail's place for each half, and back (nav.json's `half`).
const HALF_OF_PLACE = Object.fromEntries(navItems().filter((p) => p.half).map((p) => [p.id, p.half]));
const PLACE_OF = Object.fromEntries(Object.entries(HALF_OF_PLACE).map(([id, half]) => [half, id]));
const halfOf = (id) => (id === "animate" ? "build" : STEPS.find((s) => s.id === id)?.half ?? null);
// "animate" was a step of its own; asked for, it opens the sheet step on its animations.
const STEP_NAMES = [...STEPS.map((s) => s.id), "animate"];
const BUILD_NAMES = BUILD_STEPS.map((s) => s.id);
// A folder opened from the command line has no projects.json entry.
const CLI_ID = "cli";

// Only the pin is remembered (a shared preference); the activity bar itself is closed on every
// start. What counts as new is "since the bar was last open", kept per project folder.
const PIN_PREF = "activity.pinned";
// Where the pin was kept before preferences lived on the server, read when none is there yet.
const PIN_KEY = "asset-workbench:activity-pinned";
// What was seen, per project folder ("<second>:<n>"); a shared preference, since the browser
// keeps storage per port. SEEN_KEY is where it was kept before, read when none is there yet.
const SEEN_PREF = "activity.seen";
const SEEN_KEY = "asset-workbench:activity-seen:";
// Whether the log dock was left open; its button shows only when settings › log turns it on.
const LOG_PREF = "log.open";
// The shell's keys (lib/keymap.js), heard in every place: no place may reuse them.
defineKeys("shell", {
  palette: { keys: ["ctrl+k"], label: w("open the palette") },
  closeActivity: { keys: ["escape"], label: w("close the activity rail"), fixed: true, hint: false },
});
// The shell's knobs (lib/knobs.js, settings › behaviour).
defineKnobs("shell", {
  hints: { default: true, label: w("key hints under the views"), hint: w("the strip at the foot of a grid or a canvas"), kind: "switch" },
});
// What the palette says for each settings tab (panels/settings.js names them by id).
const SETTINGS_NAMES = {
  comfyui: w("ComfyUI host"), llm: w("LLM provider, key and model"), library: w("assets folder"),
  programs: w("programs images open in"), appearance: w("theme and language"), keys: w("what each key does; change a key"),
  behaviour: w("sizes, steps and delays of the places"), log: w("the log button"),
};

function stored(key) {
  try {
    return localStorage.getItem(key);
  } catch (error) {
    return null; // storage can be blocked; everything still works for this session
  }
}

function seenOf(folder) {
  const all = pref(SEEN_PREF, {});
  return (all && all[folder]) ?? stored(SEEN_KEY + folder);
}

function keepSeen(folder, value) {
  setPref(SEEN_PREF, { ...pref(SEEN_PREF, {}), [folder]: value }, { scope: "global" });
}

// Events are stamped to the second, so "what is new" is the events after the last second
// seen plus any extra ones stamped in that same second: `at` is that second, `n` how many
// events carried it when the bar was last open.
function unseenCount(events, seen) {
  let newer = 0;
  let same = 0;
  for (const event of events) {
    const at = Date.parse(event.at);
    if (at > seen.at) newer += 1;
    else if (at === seen.at) same += 1;
  }
  return newer + Math.max(0, same - seen.n);
}

function seenNow(events) {
  const at = Date.parse(events[0].at) || 0; // newest first
  return { at, n: events.filter((event) => Date.parse(event.at) === at).length };
}

const ASKED = new URLSearchParams(location.search);
// A stage named in the address (--stage) is where every project opens; without one, a project
// resumes on its first unfinished step (see resumeStage).
// The hash (#/projects/workflow/gallery) says where the page was when it was reloaded; ?stage= stays as an alias.
const TAB_NAMES = TABS.map(([id]) => id);
respellOld();
const INITIAL_ROUTE = parseRoute(location.hash, STEP_NAMES, TAB_NAMES);
const ASKED_STAGE = STEP_NAMES.includes(ASKED.get("stage")) ? ASKED.get("stage") : null;
// The hash's step is for the project the page was reloaded on, once; ?stage= is for every project.
// A hash naming compose without a step opens it on pick.
const HASH_STAGE = INITIAL_ROUTE?.stage || (INITIAL_ROUTE?.half === "build" ? "pick" : null);

// Where a project that was set up before should open: the first step it has not finished.
export function resumeStage({ studio, pipeline, buildOnly }) {
  const stages = studio ? studio.stages : {};
  if (buildOnly) return "pick";
  if ((stages.generate?.count || 0) > 0) return "generate";
  if (pipeline && (stages.prompts?.count || 0) > 0) return "generate";
  return pipeline ? "prompts" : "pipeline";
}

function App() {
  const { dark, toggleDark } = useTheme();
  const showBanner = useBanner();
  const [entries, setEntries] = useState([]);
  const [studio, setStudio] = useState(null);
  const [hasFolder, setHasFolder] = useState(null);
  const [settings, setSettings] = useState(null);
  const [showSettings, setShowSettings] = useState(false);
  const [settingsTab, setSettingsTab] = useState(null);
  // The rail's places. "projects" stands for generate and compose, the open project's steps:
  // which of the two is lit follows the step shown. The assets, the prompts and the catalog
  // are shared by every project and open with one or without.
  const [place, setPlaceNow] = useState(INITIAL_ROUTE?.place ?? "projects");
  // Only a place the router knows opens: one turned off (settings › features) is not there.
  const setPlace = (next) => { if (isPlace(next)) setPlaceNow(next); };
  const catalogOpen = place === "catalog";
  const inProjects = place === "projects";
  const setLibraryOpen = (on) => setPlace(on ? "assets" : "projects");
  // Closed until asked for: `activityOpen` shows it over the stage, `pinned` docks it beside.
  // Closed, the drawer slides out by itself (the shared Drawer's `open`).
  const [activityOpen, setActivityOpen] = useState(false);
  const [pinned, setPinned] = useState(() => pref(PIN_PREF, stored(PIN_KEY) === "1"));
  const [logOpen, setLogOpenNow] = useState(() => pref(LOG_PREF, false) === true);
  const setLogOpen = (next) => { setLogOpenNow(next); setPref(LOG_PREF, next, { scope: "global" }); };
  // The open dialog, when it is up: "idea" or "frames", the door it was opened by.
  const [openAsk, setOpenAsk] = useState(null);
  // Projects closed from their tab, for the "+ open" menu and the dialog to bring back.
  const [closedProjects, setClosedProjects] = useState([]);
  const [events, setEvents] = useState([]);
  const [stageById, setStageById] = useState({});
  const [pipelineById, setPipelineById] = useState({});
  // The ctrl+K palette, open or not; `visit` is up each time it opens a place on something, so
  // that place is drawn again and reads what it was asked to show from the address.
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [visit, setVisit] = useState(0);
  // Bumped after a save, so state (the step ticks) and the tabs re-fetch.
  const [version, setVersion] = useState(0);
  // The open game's sources dialog ({ adding } opens it on the folder browser), when it is up.
  const [sourcesAsk, setSourcesAsk] = useState(null);
  // The shared catalog of before, still to be split into games: asked once a session until done.
  const [merge, setMerge] = useState(null);

  const [entriesLoaded, setEntriesLoaded] = useState(false);
  const refreshProjects = () =>
    api.projects.list().then((d) => { setEntries(d.entries); setEntriesLoaded(true); }).catch(() => setEntriesLoaded(true));
  const bump = () => setVersion((v) => v + 1);
  const shown = pinned || activityOpen;
  const setPin = (next) => {
    setPinned(next);
    setPref(PIN_PREF, next, { scope: "global" });
  };
  const hideActivity = () => setActivityOpen(false);
  // Pinned, the button un-docks it; otherwise it opens and closes the drawer.
  const toggleActivity = () => {
    if (pinned) { setPin(false); setActivityOpen(false); } else if (activityOpen) hideActivity(); else setActivityOpen(true);
  };
  const jumpFromActivity = (stageName) => {
    if (!pinned) hideActivity();
    if (["assets", "library", "gallery"].includes(stageName)) setLibraryOpen(true);
    else { setPlace("projects"); setStage(activeId, stageName); }
  };
  const closeActivity = () => { if (pinned) setPin(false); else hideActivity(); };
  const { job: liveJob } = useLiveJob();
  const { recheck: recheckComfy } = useComfyHealth();
  const showLog = settings?.show_log === true;
  const logErrors = useLogErrors(showLog, logOpen);

  useEffect(() => { api.settings.read().then(setSettings).catch(() => {}); }, []);
  // What tiles and the viewer show in each place by default (settings › gallery).
  useEffect(() => { setShowDefaults(settings); }, [settings]);
  useEffect(() => {
    const open = (/** @type {any} */ e) => { setSettingsTab(e.detail || null); setShowSettings(true); };
    window.addEventListener(OPEN_SETTINGS_EVENT, open);
    return () => window.removeEventListener(OPEN_SETTINGS_EVENT, open);
  }, []);

  // A newer version (update check canvas 2026-10-28, B2): a toast once per version, and a dot on
  // the gear until settings › updates is looked at. After an install this app started, a toast
  // says it worked (or did not), once.
  const updates = useUpdates();
  const openUpdates = () => { setSettingsTab("updates"); setShowSettings(true); };
  const newer = offered(updates.status);
  useEffect(() => {
    if (!newer || pref(UPDATE_TOLD_PREF, null) === newer.version) return;
    setPref(UPDATE_TOLD_PREF, newer.version, { scope: "global" });
    showBanner.info(t("smidja studio {version} is out; you have {mine}", { version: newer.version, mine: updates.status.version }),
      { key: "update", sticky: true, action: { label: t("see what's new…"), onClick: openUpdates } });
  }, [newer?.version]);
  useEffect(() => {
    const said = updates.status;
    if (!said?.updated && !said?.install_error) return;
    if (said.updated) showBanner.done(t("updated to {to} from {from}", said.updated), { key: "updated" });
    else showBanner.warn(said.install_error, { key: "updated" });
    updates.seenUpdated().catch(() => {});
  }, [!!updates.status?.updated, !!updates.status?.install_error]);
  const updateDot = newer && pref(UPDATE_SEEN_PREF, null) !== newer.version;
  useEffect(() => { api.games.proposal().then((p) => p.needed && setMerge(p)).catch(() => {}); }, []);
  useEffect(() => { refreshProjects(); }, [version]);
  useEffect(() => {
    api.projects.closed().then((d) => setClosedProjects(d.entries)).catch(() => setClosedProjects([]));
  }, [version, entries.length]);
  useEffect(() => {
    api.state()
      .then((data) => { setStudio(data); setHasFolder(true); })
      .catch(() => { setStudio(null); setHasFolder(false); });
  }, [version]);

  // The activity log tells which build steps have been saved for the open frame set.
  useEffect(() => {
    if (!studio) { setEvents([]); return; }
    api.events().then((d) => setEvents(d.events)).catch(() => setEvents([]));
  }, [version, studio && studio.folder]);

  // Escape closes the drawer; a pinned bar is part of the page and stays.
  useKeymap("shell", { closeActivity: () => hideActivity() }, { active: activityOpen && !pinned, typing: "escape" });

  // ctrl+K (cmd+K) opens the palette from anywhere, a field included; a dialog open over the page
  // hears its keys first, so it stays the dialog's.
  useKeymap("shell", {
    palette: (event) => {
      event.preventDefault();
      setPaletteOpen((open) => !open);
    },
  }, { typing: true });

  // How many events are newer than the last time the bar was open for this project.
  // A project never seen before starts at zero, not at its whole history.
  const seenKey = studio ? studio.folder : null;
  const [seen, setSeen] = useState({ key: null, at: null });
  useEffect(() => {
    if (!seenKey) return;
    const was = seenOf(seenKey);
    const [at, n] = String(was || "").split(":").map(Number);
    setSeen(Number.isFinite(at) && Number.isFinite(n) && was != null
      ? { key: seenKey, at, n }
      : { key: seenKey, at: null, n: 0 });
  }, [seenKey]);
  useEffect(() => {
    if (!seenKey || seen.key !== seenKey || events.length === 0) return;
    if (!shown && seen.at !== null) return;
    const now = seenNow(events);
    if (now.at !== seen.at || now.n !== seen.n) {
      keepSeen(seenKey, `${now.at}:${now.n}`);
      setSeen({ key: seenKey, ...now });
    }
  }, [events, shown, seenKey, seen.key, seen.at, seen.n]);
  const unseen = seen.key === seenKey && seen.at !== null ? unseenCount(events, seen) : 0;

  const listedActive = entries.find((e) => e.is_active)?.id ?? null;
  const activeId = listedActive ?? (hasFolder === true ? CLI_ID : null);
  // A project that has frame sets but never had prompts (one that began as a
  // folder of frames) opens on pick, not on the make steps it has no use for.
  const buildSets = studio?.build?.sets?.length || 0;
  const buildOnly = buildSets > 0 && !((studio?.stages?.prompts?.count || 0) > 0);
  // Null until the project's pipeline is known and the resume effect below has picked its step.
  const stage = stageById[activeId] ?? null;
  // The catalog's data and tab, held here because the row above the page shows its tabs.
  const catalog = useCatalog(catalogOpen);
  useEffect(() => { if (INITIAL_ROUTE?.tab) catalog.setTab(INITIAL_ROUTE.tab); }, []);
  // Raised when "animate" is asked for, so the sheet step opens on its animations.
  const [animationsAsk, setAnimationsAsk] = useState(0);
  const setStage = (id, name) => {
    if (name === "animate") setAnimationsAsk((n) => n + 1);
    setStageById((m) => ({ ...m, [id]: name === "animate" ? "pack" : name }));
  };
  // The status strip's "view" takes you back to the stage that owns the job.
  // A refine loop's job belongs to the prompts step, where its row shows it.
  useViewer((name) => { setPlace("projects"); setStage(activeId, name === "refine" ? "prompts" : name); });
  const loops = useRefineLoops();
  loops.setOpener(() => { setLibraryOpen(false); setStage(activeId, "prompts"); });
  useEffect(() => loops.reset(!!activeId), [activeId]);
  const activePipeline = activeId ? pipelineById[activeId] ?? null : null;
  // The open project's remembered choices are read before its stage is drawn, since the
  // stages start from them; `prefsFor` is the project folder they were read for (its id can
  // settle from "cli" to its listed one, which is no reason to read them again).
  const prefsKey = studio ? studio.folder : null;
  const [prefsFor, setPrefsFor] = useState(undefined);
  useEffect(() => {
    let live = true;
    loadPrefs().then(() => { loadKeymap(); if (live) setPrefsFor(prefsKey); });
    return () => { live = false; };
  }, [prefsKey]);
  const [checkedById, setCheckedById] = useState({}); // projects whose saved pipeline has been looked up
  // The open project's render line, run on the server. After a restart it opens paused when a
  // render was cut off or others were waiting, and it pauses itself when ComfyUI stops answering
  // with renders waiting, so nothing renders until the person says so.
  const renderLine = useRenderLine(studio && activeId ? activeId : null);
  const heldBy = renderLine.line && renderLine.line.paused && ["restarted", "comfy"].includes(renderLine.line.reason)
    ? renderLine.line.reason : null;
  const leftOver = heldBy ? renderLine.line.entries.filter((e) => e.state === "waiting" || e.state === "interrupted") : [];
  const cutOff = leftOver.find((e) => e.state === "interrupted");
  const cutOffLeft = cutOff ? (cutOff.items || []).filter((i) => i.status === "queued" || i.status === "running").length : 0;

  // Each project remembers its chosen preset in its own folder (pipeline.json),
  // so the choice outlives the session; sessionStorage only covers an older
  // project whose choice was made before that file existed.
  useEffect(() => {
    if (!studio || !activeId || pipelineById[activeId] != null) return;
    const id = activeId;
    const checked = () => setCheckedById((m) => (m[id] ? m : { ...m, [id]: true }));
    api.generate.pipeline().then(({ pipeline }) => {
      let saved = pipeline;
      try {
        saved = saved || sessionStorage.getItem("pipeline:" + studio.folder);
      } catch (error) {
        /* storage can be blocked; the saved file is still honoured */
      }
      if (saved) setPipelineById((m) => (m[id] != null ? m : { ...m, [id]: saved }));
      checked();
    }).catch(checked);
  }, [studio, activeId]);

  // A project opens on its first unfinished step, decided once its saved pipeline is known and then
  // left alone, so writing prompts or rendering never moves the user. A stage asked for in the
  // address wins, and so does any step the person has already moved to.
  const hashStageUsed = useRef(false);
  // False while a project named in the address is still being opened.
  const [projectSettled, setProjectSettled] = useState(!INITIAL_ROUTE?.projectId);
  const resumeReady = !!studio && !!activeId && (activePipeline != null || !!checkedById[activeId]);
  useEffect(() => {
    if (!resumeReady || !projectSettled || stageById[activeId] != null) return;
    const fromHash = hashStageUsed.current ? null : HASH_STAGE;
    hashStageUsed.current = true;
    setStage(activeId, fromHash || ASKED_STAGE || resumeStage({ studio, pipeline: activePipeline, buildOnly }));
  }, [resumeReady, activeId, projectSettled]);

  // The address follows the page: a hash per place, project and step (or catalog tab), so a
  // reload, Back or a pasted link returns to it. Held back while a project named in the address is
  // being opened or a step is still being resolved, so the hash asked for is not overwritten.
  const routeWritten = useRef(false);
  // An address that moves from outside (a link, a typed address, Back) must not be written over
  // by the page's old place, query and all: a write for a change still being drawn (a catalog
  // tab read late) once put #/catalog back over #/assets?state=kept. `routeSeen` is the path the
  // page last wrote or took in; a different one waits for its hashchange. `adopting` is the place
  // that hashchange asked for, until the page shows it: a write for any other place is stale.
  const routeSeen = useRef(/** @type {string | null} */ (null));
  const adopting = useRef(/** @type {string | null} */ (null));
  // What a history step asks to open once the place or step it lives in is shown: the
  // query the route write below would drop ({item} for the library, {image} for the gallery).
  const pendingParams = useRef(null);
  const wantedProject = useRef(INITIAL_ROUTE?.projectId ?? null);
  // A project named in the address is opened once the list is known; one that is not there is ignored.
  useEffect(() => {
    if (projectSettled || !entriesLoaded) return;
    const id = wantedProject.current;
    wantedProject.current = null;
    const settle = () => setProjectSettled(true);
    if (!id || id === listedActive || !entries.some((e) => e.id === id)) {
      settle();
      return;
    }
    api.projects.open(id)
      .then((data) => landOn(data, id, null))
      .then(refreshProjects)
      .catch((e) => showBanner.error(e))
      .then(settle);
  }, [entriesLoaded, projectSettled]);
  useEffect(() => {
    if (!projectSettled || (inProjects && !stage)) return;
    const hash = formatRoute({
      place, projectId: inProjects ? listedActive : null, stage, tab: catalogOpen ? catalog.tab : null,
      half: halfOf(stage),
    });
    const at = hashPath(location.hash);
    if (adopting.current !== null) {
      if (place !== adopting.current) return;
      adopting.current = null;
    } else if (routeSeen.current !== null && at !== routeSeen.current && at !== hash.slice(1)) return;
    if (at !== hash.slice(1)) {
      // An older spelling of the place shown (a workflow link) is only respelled: its query stays.
      const now = parseRoute(location.hash, STEP_NAMES, TAB_NAMES);
      const respelled = now && now.place === place &&
        (place !== "projects" || ((!now.stage || now.stage === stage) && (!now.projectId || now.projectId === listedActive))) &&
        (place !== "catalog" || !now.tab || now.tab === catalog.tab);
      const query = location.hash.includes("?") ? location.hash.slice(location.hash.indexOf("?")) : "";
      if (respelled) history.replaceState(history.state, "", hash + query);
      else history[routeWritten.current ? "pushState" : "replaceState"](null, "", hash);
    }
    routeWritten.current = true;
    routeSeen.current = hashPath(location.hash);
    if (pendingParams.current) {
      setHashParams(pendingParams.current);
      pendingParams.current = null;
    }
  }, [place, stage, inProjects, listedActive, catalog.tab, projectSettled]);
  useEffect(() => {
    const onHash = () => {
      respellOld();
      const route = parseRoute(location.hash, STEP_NAMES, TAB_NAMES);
      // Taken in as it is: one the page cannot read is written over by the next change.
      if (!route) { routeSeen.current = hashPath(location.hash); return; }
      const target = route.projectId && route.projectId !== activeId && entries.some((e) => e.id === route.projectId)
        ? route.projectId : activeId;
      // A change of the query alone (the lightbox, Back from it) is the page's own business.
      const same = route.place === place &&
        (route.place !== "catalog" || !route.tab || route.tab === catalog.tab) &&
        (route.place !== "projects" || (target === activeId &&
          (route.stage ? route.stage === stage : !route.half || route.half === halfOf(stage))));
      if (same) { routeSeen.current = hashPath(location.hash); return; }
      adopting.current = route.place;
      setPlace(route.place);
      if (route.place === "catalog" && route.tab) catalog.setTab(route.tab);
      if (route.place !== "projects" || !target) return;
      // Setting the step here would be overwritten by openEntry's stale copy of it, so it goes along.
      if (target !== activeId) openEntry(target, route.stage);
      else if (route.stage) setStage(target, route.stage);
      else if (route.half) goPlace(PLACE_OF[route.half]);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  });

  // The chosen pipeline's kind, for the icon on its stepper note. Looked up again when the
  // choice changes or anything is saved (a kind set by hand in the pipeline dialog bumps).
  const [pipelineKind, setPipelineKind] = useState(null);
  useEffect(() => {
    if (!studio || !activePipeline) { setPipelineKind(null); return; }
    api.generate.workflows()
      .then((d) => setPipelineKind(d.workflows.find((w) => w.ref === activePipeline || w.name === activePipeline)?.type ?? null))
      .catch(() => setPipelineKind(null));
  }, [studio && studio.folder, activePipeline, version]);

  // The step each half was last on, per project, so generate and compose on the rail go back to it.
  const lastStep = useRef({});
  useEffect(() => {
    const half = halfOf(stage);
    if (activeId && half) lastStep.current[activeId] = { ...lastStep.current[activeId], [half]: stage };
  }, [activeId, stage]);
  // A place of the rail chosen. Generate and compose show the project's steps, on the step that
  // half was last on: compose starts on pick, generate where the project would resume.
  const goPlace = (id) => {
    const half = HALF_OF_PLACE[id];
    if (!half) { setPlace(id); return; }
    setPlace("projects");
    if (!activeId || halfOf(stage) === half) return;
    const last = lastStep.current[activeId]?.[half];
    setStage(activeId, last || (half === "build" ? "pick" : resumeStage({ studio, pipeline: activePipeline, buildOnly: false })));
  };

  // The assets opened on what `params` ask (?state=&q=): the address is written whole first, so
  // the place reads them from it as it is drawn again.
  const visitAssets = (params) => {
    const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    history.pushState(null, "", formatRoute({ place: "assets" }) + (query ? "?" + query : ""));
    routeSeen.current = hashPath(location.hash);
    setPlace("assets");
    setVisit((n) => n + 1);
  };

  // The game place opened on one of its tabs ("manage pipelines…"): the address is written whole
  // first, so the place reads its tab from it.
  const visitGame = (tab) => {
    history.pushState(null, "", formatRoute({ place: "game" }) + (tab ? "?tab=" + tab : ""));
    routeSeen.current = hashPath(location.hash);
    setPlace("game");
    setVisit((n) => n + 1);
  };

  const setPipeline = (ref) => {
    setPipelineById((m) => ({ ...m, [activeId]: ref }));
    api.generate.setPipeline(ref).then(() => api.generate.tabs()).then(setGenTabs)
      .catch((error) => showBanner.error(error));
  };

  // The generate place's tabs, each a run setup of its own (stages/generate_tabs.js): the
  // pipeline, prompts and render steps are the active tab's, and every tab's renders share
  // the project's line. Switching tabs draws those steps again for the tab now active.
  const [genTabs, setGenTabs] = useState(null);
  const [workflows, setWorkflows] = useState([]);
  const [everyAsk, setEveryAsk] = useState(false);
  useEffect(() => {
    if (!studio) { setGenTabs(null); return; }
    api.generate.tabs().then(setGenTabs).catch(() => setGenTabs(null));
  }, [studio && studio.folder, version]);
  useEffect(() => {
    if (!studio) return;
    api.generate.workflows().then((d) => setWorkflows(d.workflows)).catch(() => setWorkflows([]));
  }, [studio && studio.folder, version]);
  // The answer of a change to the tabs: the active one's pipeline is the stepper's now.
  const takeTabs = (data, step) => {
    setGenTabs(data);
    const tab = data.tabs.find((t) => t.id === data.active);
    setPipelineById((m) => ({ ...m, [activeId]: tab ? tab.pipeline : null }));
    if (step) setStage(activeId, step);
    bump();
  };
  const tabError = (e) => showBanner.error(e);
  // Each generate tab's name by id, open or closed, for the assets' run groups and filters.
  const genTabNames = genTabs
    ? Object.fromEntries(Object.entries(tabNames([...genTabs.tabs, ...genTabs.closed], workflows)).map(([id, named]) => [id, named.name]))
    : {};
  // How many renders wait for review in the open game: the assets' badge and generate's hand-off.
  const [toReview, setToReview] = useState(0);
  const [assetsTick, setAssetsTick] = useState(0);
  useEffect(() => {
    if (!studio) { setToReview(0); return; }
    api.assets.facets("state:review").then((d) => setToReview(d.states.to_review)).catch(() => {});
  }, [studio && studio.folder, version, assetsTick, liveJob && liveJob.id, liveJob && liveJob.running]);
  // A render that ends well says so with a link into the review stage (assets canvas U2): the
  // newest run that waits, filtered to it. One toast, replaced by the next run's.
  const { jobs } = useJobs();
  const rendering = useRef(new Set());
  useEffect(() => {
    const now = new Set(jobs.filter((j) => j.render && j.running).map((j) => j.id));
    // An ended job is forgotten, or kept with its problem when its stage is not on screen.
    const ended = [...rendering.current].filter((id) => !now.has(id) && !jobs.some((j) => j.id === id && j.problem));
    rendering.current = now;
    if (!ended.length || !studio) return;
    api.assets.facets("state:review").then((d) => {
      const [run, , count] = (d.runs || [])[0] || [];
      if (!run || !count) return;
      showBanner.done(tn(d.states.to_review, "rendered; {n} waits for review", "rendered; {n} wait for review"), {
        key: "review",
        action: { label: tn(count, "review {n} →", "review {n} →"), onClick: () => visitAssets({ state: "to_review", q: "run:" + run, review: "1" }) },
      });
    }).catch(() => {});
  }, [jobs]);
  const openGenTab = (id) => api.generate.openTab(id).then((d) => takeTabs(d)).catch(tabError);
  // A new tab opens on the step it needs next: a pipeline, else prompts; a copy stays where it is.
  // A duplicate's knobs were copied on the server, so the remembered choices are read again first.
  const newGenTab = (start, opts = {}) => api.generate.newTab(start, opts)
    .then((d) => loadPrefs().then(() => takeTabs(d, start === "this" ? null : opts.pipeline ? "prompts" : "pipeline")))
    .catch(tabError);
  const closeGenTab = (id) => api.generate.closeTab(id)
    .then((d) => { takeTabs(d); showBanner.done(t("closed the tab; its renders stay in the assets, and + new tab can reopen it")); })
    .catch(tabError);
  const reopenGenTab = (id) => api.generate.reopenTab(id).then((d) => takeTabs(d)).catch(tabError);
  // Renamed in its dialog, which shows a refusal itself, so the error is not caught here.
  const renameGenTab = (id, name) => api.generate.renameTab(id, name).then(setGenTabs);

  // `keepPlace` stays in the place shown (a tab chosen); otherwise the project's steps come up.
  function landOn(data, id, name, keepPlace = false) {
    if (!keepPlace) setLibraryOpen(false);
    // Marked active at once, so the list read before the open never shows it as a second, unlisted tab.
    if (id !== CLI_ID) setEntries((list) => list.map((e) => ({ ...e, is_active: e.id === id })));
    setStudio(data);
    setHasFolder(true);
    setOpenAsk(null);
    if (name) setStage(id, name);
    refreshProjects();
  }

  // `name` is a step asked for by the address; it wins over the one the project was last on.
  function openEntry(id, name, keepPlace = false) {
    api.projects
      .open(id)
      .then((data) => landOn(data, id, name ?? stageById[id], keepPlace))
      .catch((e) => showBanner.error(e));
  }

  // From the library: back to the frame set an output was built from, or to the
  // renders behind it, in the project that made it (found, or added, by path).
  // `lineage.base`, with the scene step, is the sheet animation the scene rides (the catalog's
  // *open in scene*): chosen as compose's own header would, before the step is shown.
  function openFrameSet(lineage, step = "pick") {
    api.projects
      .openPath(lineage.project_path)
      .then(([, id]) =>
        api.build.open(lineage.set)
          .then(() => (step === "compose" && lineage.base ? chooseSceneBase(lineage.base) : null))
          .then(() => api.state()).then((data) => landOn(data, id, step))
      )
      .catch((e) => showBanner.error(e));
  }

  // The open set's scene rides `base`, when its saved sheet carries an animation of that name;
  // its layers and holds stay as they are.
  function chooseSceneBase(base) {
    return api.build.composeState().then((now) => {
      if (!now.sheet || now.base.animation === base || !now.base.animations.some((a) => a.name === base)) return null;
      return api.build.composeLayers(now.document.layers, base, now.document.holds || {});
    });
  }

  // The project at `path` made the open one, without leaving the place shown: the catalog's
  // missing directions render on the line of the project their frame set is in.
  function useProjectAt(path) {
    return api.projects.openPath(path).then(([data]) => {
      setStudio(data);
      setHasFolder(true);
      refreshProjects();
      return data;
    });
  }

  function openRenders(lineage) {
    api.projects
      .openPath(lineage.project_path)
      .then(([data, id]) => { landOn(data, id, null); setPlace("assets"); })
      .catch((e) => showBanner.error(e));
  }

  // A step of an item's history was opened (shared/history.tsx): go where the item is and
  // open it there: a render, or a kept picture, in the assets (a render's asset has its id).
  function openHistoryNode(node) {
    const show = (params, there) => {
      if (there) setHashParams(params, { push: true });
      else pendingParams.current = params;
    };
    if (node.kind === "frameset") {
      openFrameSet({ project_path: node.project, set: node.id });
    } else if (node.kind === "library" || node.here) {
      show({ item: node.id, state: "all" }, place === "assets");
      setPlace("assets");
    } else {
      pendingParams.current = { item: node.id, state: "all" };
      openRenders({ project_path: node.project });
    }
  }
  useEffect(() => {
    const onOpen = (event) => openHistoryNode(event.detail);
    window.addEventListener(OPEN_ITEM_EVENT, onOpen);
    return () => window.removeEventListener(OPEN_ITEM_EVENT, onOpen);
  });

  // A palette hit opened: go where it lives. `step` is the build step Tab chose for a set or project.
  function openHit(hit, step) {
    // A place opened on something: its address written whole first, so the place, drawn again,
    // reads what to show from it (the route written after finds the path already there).
    const visitPlace = (target, params) => {
      const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
      history.pushState(null, "", formatRoute({ place: target }) + (query ? "?" + query : ""));
      routeSeen.current = hashPath(location.hash);
      setPlace(target);
      setVisit((n) => n + 1);
    };
    if (hit.kind === "project") {
      setPlace("projects");
      if (hit.id !== activeId) openEntry(hit.id, step);
      else if (step) setStage(activeId, step);
    } else if (hit.kind === "frameset") {
      openFrameSet({ project_path: hit.project, set: hit.id }, step || "pick");
    } else if (hit.kind === "character") {
      showCharacter(hit.id);
      catalog.setTab("characters");
      setPlace("catalog");
      setVisit((n) => n + 1); // the tab picks the character as it is drawn
    } else if (hit.kind === "asset") {
      catalog.setTab("assets");
      setPlace("catalog");
    } else if (hit.kind === "library") {
      // Narrowed by what was typed, so the entry is among what the library shows, and opened.
      visitPlace("assets", { q: hit.q, item: hit.id, state: "all" });
    } else if (hit.kind === "prompt") {
      setPref("prompts_place.query", hit.q || "", { scope: "global" });
      visitPlace("prompts", { item: hit.id });
    }
  }

  function removeEntry(id) {
    api.projects
      .remove(id)
      .then(() => {
        if (id === activeId) { setStudio(null); setHasFolder(false); }
        refreshProjects();
      })
      .catch((e) => showBanner.error(e));
  }

  // A tab keeps the place shown: every place is the open project's.
  function selectTab(id) {
    if (id !== activeId) openEntry(id, undefined, true);
  }

  // `intent` is "frames" when the footage door (or the menu's frames item) was used.
  function addProject(intent) {
    setOpenAsk(intent === "frames" ? "frames" : "idea");
  }

  // A project closed from its tab, opened again with the label and output folder it had.
  function reopen(entry) {
    api.projects
      .openPath(entry.path, { label: entry.label, output_root: entry.output_root || undefined })
      .then(([data, id]) => landOn(data, id, null))
      .catch((e) => showBanner.error(e));
  }

  const openItems = [
    { id: "open", label: t("open a folder…"), desc: t("a folder becomes a project, or opens as one") },
    { id: "frames", label: t("start from frames or video…"), desc: t("skip the make steps") },
    ...(closedProjects.length ? ["divider"] : []),
    ...closedProjects.map((c) => ({ id: "closed:" + c.path, label: c.label, desc: c.path })),
  ];
  const pickOpen = (id) => {
    if (id === "open" || id === "frames") addProject(id === "frames" ? "frames" : "idea");
    else {
      const entry = closedProjects.find((c) => "closed:" + c.path === id);
      if (entry) reopen(entry);
    }
  };

  // A drive-root project has no folder name, so fall back to its path like the
  // CLI tab does -- the label should never render blank.
  const tabs = entries.map((e) => ({ id: e.id, label: e.label || folderName(e.path), path: e.path }));
  if (hasFolder === true && listedActive === null && studio) {
    tabs.unshift({ id: CLI_ID, label: folderName(studio.folder), path: studio.folder });
  }

  const showProject = hasFolder === true;
  const showEmpty = hasFolder === false;
  // The landing page lists the projects itself, so tabs above it would only repeat it.
  // With no game open there is no rail: every place belongs to one, so the landing shows whatever
  // place the address named.
  const onLanding = showEmpty;
  const activeTab = activeId;
  // Which of the rail's places is lit: generate or compose by the step shown, none on the landing.
  const half = halfOf(stage);
  const railPlace = inProjects ? (showProject && half ? PLACE_OF[half] : null) : place;

  const s = studio ? studio.stages : {};
  const activeSet = studio?.build?.active ?? null;
  const builtDone = BUILD_STEPS.filter((step) =>
    events.some((e) => e.kind === step.event && e.set === activeSet && activeSet !== null)
  ).map((step) => step.id);
  const done = new Set(
    [
      activePipeline && "pipeline",
      (s.prompts?.count || 0) > 0 && "prompts",
      (s.generate?.count || 0) > 0 && "generate",
      ...builtDone,
    ].filter(Boolean)
  );

  // One line under each step saying what it holds, so the band reads as a summary.
  const failedImages = s.generate?.failed || 0;
  const activeFrames = studio?.build?.sets?.find((x) => x.name === studio.build.active);
  const notes = {
    pipeline: activePipeline
      ? html`<span class="step-kind">${pipelineKind && html`<span class=${"k-icon k-" + kindOf(pipelineKind)} title=${t("{kind} pipeline", { kind: kindOf(pipelineKind) })}>
          <${PipelineIcon} type=${pipelineKind} size="xs" /></span>`}${String(activePipeline).split(":").pop().replace(/\.json$/, "")}</span>`
      : t("choose one"),
    prompts: (s.prompts?.count || 0) > 0 ? tn(s.prompts.count, "{n} prompt", "{n} prompts") : t("none yet"),
    generate: failedImages > 0 ? t("{n} failed, retry", { n: failedImages })
      : (s.generate?.count || 0) > 0 ? tn(s.generate.count, "{n} image", "{n} images") : "",
    pick: activeFrames ? tn(activeFrames.count, "{n} frame", "{n} frames") : t("needs frames"),
  };
  for (const name of ["edit", "pack", "compose"]) if (done.has(name)) notes[name] = t("saved");
  // A step that needs a look: the last render left images that failed.
  const attention = new Set(failedImages > 0 ? ["generate"] : []);

  // What waits in compose: frame sets the server says wait for a pick (not made from another
  // set, no picks saved and nothing cut out yet; Studio._waits_for_pick). It once scanned the
  // latest 50 events for a "picked" one, which counted sets made from another and sets picked
  // before the window.
  const sets = studio?.build?.sets || [];
  const waiting = sets.filter((x) => x.waits_for_pick);
  const badges = {
    ...(waiting.length ? { compose: { count: waiting.length, title: tn(waiting.length, "{n} frame set not picked yet", "{n} frame sets not picked yet") } } : {}),
    ...(toReview > 0 ? { assets: { count: toReview, title: tn(toReview, "{n} render to review", "{n} renders to review") } } : {}),
  };
  // Generate ends where its renders are reviewed: the assets, on what waits there.
  const handoff = {
    label: toReview > 0 ? tn(toReview, "review {n} in assets", "review {n} in assets") : t("on to assets"),
    title: t("review the renders: keep the good ones"),
    note: toReview > 0 ? t("keep the good ones") : t("nothing waits for review"),
    onClick: () => visitAssets({ state: "to_review" }),
  };

  // The guided chain: a step the project is not ready for is not clickable.
  // Generate needs a pipeline and saved prompts; the build steps need a frame set, which the
  // assets' "build sprites" makes.
  const blocked = new Set();
  const why = {};
  if (!(activePipeline && (s.prompts?.count || 0) > 0)) blocked.add("generate");
  // The build steps are never locked: with no frame set they open a start page
  // (import a folder or a video, or build from renders), so the build half works alone.

  // The project tabs span the window under the title bar, in every place (as an editor's file
  // tabs do); the rail and the page sit below them. No tab is lit outside projects.
  // The title bar's actions are grouped by scope, left to right, with a rule between groups: the
  // project's activity, the ComfyUI server, then the app (theme and settings).
  // What the palette can do from anywhere: the places, the open project's steps, the app's own
  // switches and every settings tab.
  useCommands("places", navItems().map((p) => ({
    id: p.id, label: tw(p.label), detail: tw(p.title), experimental: p.experimental, run: () => goPlace(p.id),
  })).concat(TABS.map(([id, name]) => ({
    id: "catalog:" + id, feature: "catalog", label: t("catalog › {tab}", { tab: tw(name).toLowerCase() }), detail: t("catalog"),
    run: () => { catalog.setTab(id); setPlace("catalog"); },
  }))));
  useCommands(studio ? t("in {folder}", { folder: folderName(studio.folder) }) : t("project"), showProject ? STEPS.map((step) => ({
    id: step.id, feature: PLACE_OF[step.half], label: t("go to {step}", { step: tw(step.name) }), detail: t("{place} step", { place: tw(PLACE_OF[step.half]) }),
    disabled: blocked.has(step.id),
    run: () => { setPlace("projects"); setStage(activeId, step.id); },
  })).concat([{ id: "activity", label: shown ? t("close activity") : t("show activity"), detail: t("title bar"), run: toggleActivity }]) : []);
  useCommands(t("app"), [
    { id: "open", label: t("open a folder…"), detail: t("a folder becomes a project"), run: () => addProject("idea") },
    { id: "frames", label: t("start from frames or video…"), detail: t("skip the make steps"), run: () => addProject("frames") },
    { id: "dark", label: dark ? t("dark mode off") : t("dark mode on"), detail: t("title bar"), run: toggleDark },
    ...(showLog ? [{ id: "log", label: logOpen ? t("close the log") : t("open the log"), detail: t("title bar"), run: () => setLogOpen(!logOpen) }] : []),
  ]);
  useCommands(t("settings"), SETTINGS_TABS.map((id) => ({
    id, label: t("settings › {tab}", { tab: sectionName(id) }), detail: tw(SETTINGS_NAMES[id] || id),
    run: () => { setSettingsTab(id); setShowSettings(true); },
  })));

  // What each make step draws; every build step is one BuildStage, named by its step.
  const makeViews = {
    pipeline: () => html`<${PipelineStage} key=${"tab:" + genTabs?.active} selected=${activePipeline} onSelect=${setPipeline}
      comfyHost=${settings?.comfy_host} onManage=${() => visitGame("pipelines")}
      onContinue=${() => setStage(activeId, "prompts")} />`,
    prompts: () => html`<${PromptsStage} key=${"tab:" + genTabs?.active} pipeline=${activePipeline} onChanged=${bump}
      tabs=${genTabs} workflows=${workflows} onTabsChanged=${(d, step) => (step ? takeTabs(d, step) : setGenTabs(d))}
      onContinue=${() => setStage(activeId, "generate")}
      onGallery=${() => visitAssets({ state: "all", q: "tab:" + (genTabs?.active ?? "1") })} />`,
    generate: () => html`<${GenerateStage} key=${"tab:" + genTabs?.active} tab=${genTabs?.active ?? "1"}
      tabs=${genTabs} workflows=${workflows} onTab=${openGenTab} pipeline=${activePipeline} onChanged=${bump}
      goGallery=${() => visitAssets({ state: "to_review", q: "tab:" + (genTabs?.active ?? "1") })}
      goPipeline=${() => setStage(activeId, "pipeline")} />`,
  };
  // The open game's name, as its tab shows it.
  const gameLabel = (tabs.find((t) => t.id === activeId) || {}).label;
  const buildView = () => html`<${BuildStage} name=${stage} version=${version} onSaved=${bump}
    animationsAsk=${animationsAsk}
    onContinue=${() => {
      const next = BUILD_NAMES[BUILD_NAMES.indexOf(stage) + 1];
      if (next) setStage(activeId, next);
    }}
    onManage=${() => setPlace("framesets")}
    onFootage=${activeId ? () => setSourcesAsk({ adding: true }) : null}
    game=${(tabs.find((t) => t.id === activeId) || {}).label}
    onNewSet=${() => setLibraryOpen(true)}
    onStart=${(step) => setStage(activeId, step)} />`;
  // A character, an asset or a background in the catalog, open there (its form, or its drawer).
  const openInCatalog = (kind, id) => {
    if (kind === "character") showCharacter(id);
    else showItem({ kind, id });
    catalog.setTab(kind === "character" ? "characters" : `${kind}s`);
    setPlace("catalog");
    setVisit((n) => n + 1);
  };
  // What was added to the catalog from pictures (the gallery's renders, the library's pictures).
  const madeInCatalog = (made) => {
    showBanner.done(t("made {name}", { name: made.name }));
    bump();
    openInCatalog(made.kind, made.id);
  };
  // A frame set built from pictures (the gallery's build, rotate): the project's `then` step opens on it.
  const built = (result, then) => {
    const count = result.frames.length;
    showBanner.done(t("built {name}: {frames}", { name: result.name, frames: tn(count, "{n} frame", "{n} frames") }) +
      (result.notes.length ? ` · ${result.notes.join("; ")}` : ""));
    bump();
    setPlace("projects");
    setStage(activeId, then);
  };
  // What each place of the rail (panels/places.js) draws.
  const placeViews = {
    board: () => html`<${BoardPlace} key=${"board:" + activeId} onGenerate=${() => goPlace("generate")}
      handoffNote=${(s.prompts?.count || 0) > 0 ? tn(s.prompts.count, "{n} prompt waits there", "{n} prompts wait there")
        : activePipeline ? t("write prompts there") : t("choose a pipeline there")}
      tabs=${genTabs} workflows=${workflows} onTabs=${(d) => takeTabs(d)}
      onOpenTab=${(id) => api.generate.openTab(id).then((d) => { setPlace("projects"); takeTabs(d, "prompts"); }).catch(tabError)}
      onCatalog=${isPlace("catalog") ? openInCatalog : null} />`,
    assets: () => html`<${AssetsView} key=${"assets:" + visit + ":" + activeId} game=${gameLabel} folder=${studio && studio.folder}
      tabNames=${genTabNames} workflows=${workflows} onChanged=${() => setAssetsTick((n) => n + 1)} onBuilt=${built} onCatalog=${isPlace("catalog") ? madeInCatalog : null}
      onToPrompts=${() => { setPlace("projects"); setStage(activeId, "prompts"); }} />`,
    prompts: () => html`<${PromptsPlace} key=${"prompts:" + visit + ":" + activeId} game=${gameLabel} />`,
    framesets: () => html`<${FrameSetsPlace} game=${gameLabel} version=${version} onChanged=${bump} onOpenSet=${openFrameSet}
      onBack=${() => setPlace("projects")} />`,
    game: () => html`<${GamePlace} key=${"game:" + visit} game=${gameLabel} folder=${studio && studio.folder} version=${version}
      onChanged=${bump} pipeline=${activePipeline} onPipelineCleared=${() => setPipelineById((m) => ({ ...m, [activeId]: null }))} />`,
    levels: () => html`<${LevelsPlace} version=${version} onChanged=${bump} />`,
    story: () => html`<${StoryPlace} version=${version} onChanged=${bump} />`,
    catalog: () => html`<div class="project"><${CatalogView} key=${"catalog:" + visit} catalog=${catalog} onOpenSet=${openFrameSet} onUseProject=${useProjectAt}
      onOpenBoard=${(boardId, ids) => { showOnBoard(boardId, ids); goPlace("board"); }} /></div>`,
    projects: () => (showProject
      ? html`<div class="project" key=${prefsKey}>
          ${stage === null || prefsFor !== prefsKey
            ? html`<${Loading}>${t("opening the game…")}<//>`
            : (makeViews[stage] || buildView)()}
        </div>`
      : showEmpty
      ? html`<${Landing} entries=${entries} onOpen=${openEntry} onNew=${addProject} />`
      : html`<${Loading}>${t("reading your games…")}<//>`),
  };

  return html`
    <div class="shell">
      <header class="title-bar">
        <img class="app-mark" src="./logo.svg" alt="" />
        <span class="title">smidja studio</span>
        ${showProject && studio &&
        html`<span class="subtitle" title=${studio.folder}>${folderName(studio.folder)}</span>`}
        <span class="grow"></span>
        <${JobsPill} />
        ${showProject &&
        html`<button class=${"activity-btn" + (shown ? " on" : "")} aria-pressed=${shown}
          title=${pinned ? t("unpin the activity bar") : t("recent activity")}
          aria-label=${t("activity") + (unseen ? t(", {n} new", { n: unseen }) : "") + (liveJob ? t(", a job is running") : "")}
          onClick=${toggleActivity}>
          <${IconClock} size="md" />
          <span class="activity-label">${t("activity")}</span>
          ${liveJob && html`<span class="jdot live"></span>`}
          ${unseen > 0 && html`<span class="activity-badge mono">${unseen > 9 ? "9+" : unseen}</span>`}
        </button>
        <span class="bar-rule" aria-hidden="true"></span>`}
        ${showLog &&
        html`<button class=${"activity-btn log-btn" + (logOpen ? " on" : "")} aria-pressed=${logOpen}
          title=${logOpen ? t("close the log") : t("the log: what changed, and what was sent to ComfyUI and the LLM")}
          aria-label=${t("log") + (logErrors ? tn(logErrors, ", {n} new error", ", {n} new errors") : "")}
          onClick=${() => setLogOpen(!logOpen)}>
          <${IconTerminal} size="md" />
          <span class="activity-label">${t("log")}</span>
          ${logErrors > 0 && html`<span class="activity-badge mono error">${logErrors > 9 ? "9+" : logErrors}</span>`}
        </button>
        <span class="bar-rule" aria-hidden="true"></span>`}
        <${ComfyStatus} onSettings=${() => { setSettingsTab("comfyui"); setShowSettings(true); }} />
        <span class="bar-rule" aria-hidden="true"></span>
        <span class="bar-group">
          <button class="icon-btn bar-icon" aria-pressed=${dark} onClick=${toggleDark}
            aria-label=${t("dark mode")} title=${dark ? t("dark mode on — turn off for your theme (settings › appearance)") : t("dark mode")}>
            <${IconMoon} size="md" />
          </button>
          <button class="icon-btn bar-icon" title=${updateDot ? t("settings · {version} is out", { version: newer.version }) : t("settings")}
            aria-label=${updateDot ? t("settings · {version} is out", { version: newer.version }) : t("settings")}
            onClick=${() => (updateDot ? openUpdates() : setShowSettings(true))}>
            <${IconGear} size="md" />
            ${updateDot && html`<span class="bar-dot" aria-hidden="true"></span>`}
          </button>
        </span>
      </header>

      ${openAsk &&
      html`<${OpenDialog} intent=${openAsk} closed=${closedProjects} onClose=${() => setOpenAsk(null)}
        onReopen=${reopen}
        onOpened=${(data, id) => {
          landOn(data, id, null);
          // A game started by idea with nothing made yet begins on its board, the first stage.
          const st = data.stages || {};
          if (openAsk === "idea" && !(st.prompts?.count || st.generate?.count || data.build?.sets?.length)) setPlace("board");
        }}
        onOpenedForFrames=${(data, id) => landOn(data, id, "pick")} />`}

      ${paletteOpen &&
      html`<${CommandPalette} onClose=${() => setPaletteOpen(false)} onOpen=${openHit} />`}

      ${sourcesAsk && activeId &&
      html`<${SourcesDialog} game=${(tabs.find((tab) => tab.id === activeId) || {}).label || t("this game")} adding=${sourcesAsk.adding}
        onChanged=${bump} onClose=${() => setSourcesAsk(null)} />`}

      ${merge &&
      html`<${MergeDialog} proposal=${merge} onLater=${() => setMerge(null)}
        onDone=${() => location.reload()} />`}

      ${showSettings && settings &&
      html`<${Settings} settings=${settings} tab=${settingsTab}
        onChanged=${(saved) => { setSettings(saved); recheckComfy(); }}
        onClose=${() => setShowSettings(false)} />`}

      ${!onLanding && html`<div class="tabs-bar">
        <div class="tabs">
          ${tabs.map(
            (tab) => html`<span class=${"tab" + (tab.id === activeTab ? " on" : "")}
              key=${tab.id} title=${tab.path || tab.label} onClick=${() => selectTab(tab.id)}>
              <span class="dot"></span>
              <span class="label">${tab.label}</span>
              ${tab.id === activeTab && html`<span class="tab-menu" onClick=${(ev) => ev.stopPropagation()}>
                <${MenuButton} title=${t("this game: its sources")} label=${t("this game")} icon=${html`<${IconChevronDown} size="sm" />`}
                  items=${[{ id: "sources", label: t("sources…"), desc: t("its folder and the footage it reads") }]}
                  onPick=${(id) => id === "sources" && setSourcesAsk({ adding: false })} /></span>`}
              <button class="close" title=${t("close")}
                onClick=${(ev) => { ev.stopPropagation(); removeEntry(tab.id); }}>
                <${IconX} size="sm" />
              </button>
            </span>`
          )}
          <${MenuButton} className="tab-open" title=${t("open a project")}
            label=${html`<${IconPlus} size="md" /> ${t("open")} <${IconChevronDown} size="sm" />`}
            items=${openItems} onPick=${pickOpen} />
        </div>
      </div>`}

      <div class="shell-body">
      ${showProject && html`<${PlacesRail} place=${railPlace} onPlace=${goPlace} badges=${badges} />`}
      <div class="shell-col">

      ${inProjects && showProject && half === "make" && genTabs &&
      html`<${GenerateTabs} tabs=${genTabs.tabs} closed=${genTabs.closed} active=${genTabs.active} workflows=${workflows}
        line=${renderLine.line} onOpen=${openGenTab} onNew=${newGenTab} onClose=${closeGenTab} onReopen=${reopenGenTab}
        onEvery=${() => setEveryAsk(true)} onRename=${renameGenTab} />`}
      ${everyAsk && html`<${PipelineDialog} current=${null} onClose=${() => setEveryAsk(false)}
        onManage=${() => { setEveryAsk(false); visitGame("pipelines"); }}
        onUse=${(ref) => { setEveryAsk(false); newGenTab("blank", { pipeline: ref }); }} />`}
      ${inProjects && showProject &&
      html`<${Stepper} half=${half || "make"} place=${PLACE_OF[half || "make"]} steps=${half === "build" ? BUILD_STEPS : MAKE_STEPS}
        active=${stage} done=${done} disabled=${blocked} why=${why} notes=${notes} attention=${attention}
        handoff=${half === "build" ? null : handoff} onStep=${(name) => setStage(activeId, name)} />`}
      ${catalogOpen && showProject && html`<nav class="cat-nav" aria-label=${t("catalog")}><${CatalogTabs} catalog=${catalog} /></nav>`}

      ${inProjects && showProject && leftOver.length > 0 &&
      html`<div class="waiting-note held" role="status">
        <${IconPause} size="md" />
        <span><b>${t("Rendering is paused:")}</b> ${heldBy === "comfy"
          ? tn(leftOver.length, "ComfyUI stopped answering, so the render after it waits. Start ComfyUI again, then resume.",
            "ComfyUI stopped answering, so the {n} renders after it wait. Start ComfyUI again, then resume.")
          : html`${cutOff
          ? t("the workbench restarted in the middle of a render. {left} of its {all} images are still to make",
            { left: cutOffLeft, all: (cutOff.items || []).length || "?" })
          : t("the workbench restarted with renders in its line")}${leftOver.length - (cutOff ? 1 : 0) > 0
          ? (cutOff ? tn(leftOver.length - 1, ", and {n} render is waiting", ", and {n} renders are waiting")
            : tn(leftOver.length, ": {n} render is waiting", ": {n} renders are waiting"))
          : ""}.`}</span>
        <span class="grow"></span>
        <button class="btn filled small" title=${t("carry on, in the order they were asked for")}
          onClick=${() => renderLine.resume().catch((e) => showBanner.error(e))}><${IconPlay} size="sm" /> ${t("resume")}</button>
        <button class="btn text small" title=${t("take them off the line")} onClick=${() => renderLine.clear().catch((e) => showBanner.error(e))}>${t("clear the line")}</button>
      </div>`}

      <main>
        <div class="work-main">
        ${((showProject && placeViews[place]) || placeViews.projects)()}
        </div>
        ${showProject && pinned && html`
          <${ActivityRail} version=${version} pinned=${pinned}
            onPin=${() => { setPin(!pinned); setActivityOpen(false); }} onClose=${closeActivity}
            onJump=${(stageName) => jumpFromActivity(stageName)} />`}
      </main>
      ${showLog && html`<${LogDock} open=${logOpen} project=${studio?.folder ?? null} onClose=${() => setLogOpen(false)} />`}
      </div>
      </div>
      ${showProject && !pinned && html`
        <div class="rail-layer">
          <${ActivityRail} version=${version} pinned=${pinned} open=${activityOpen}
            onPin=${() => { setPin(!pinned); setActivityOpen(false); }} onClose=${closeActivity}
            onJump=${(stageName) => jumpFromActivity(stageName)} />
        </div>`}
    </div>
  `;
}

await loadPrefs();
loadKeymap();
applyRememberedTheme();
applyRememberedLanguage();

render(
  html`<${FlagsProvider}><${BannerProvider}><${ServerHealthProvider}><${ComfyHealthProvider}><${UpdatesProvider}><${ProgressProvider}><${RefineProvider}><${App} /><//><//><//><//><//><//><//>`,
  document.getElementById("app")
);

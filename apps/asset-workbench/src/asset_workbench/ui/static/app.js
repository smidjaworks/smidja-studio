"use strict";

// The root: a title bar, the open projects as tabs, a five-step stepper, and
// one stage at a time. Project selection, stage navigation, the chosen pipeline
// and settings live here; each stage fetches and owns its own data.

import { render } from "./vendor/preact.module.js";
import { useEffect, useRef, useState } from "./vendor/hooks.module.js";
import { html } from "./lib/html.js";
import { useTheme } from "./lib/hooks.js";
import { formatRoute, hashPath, parseRoute } from "./lib/route.js";
import { BannerProvider, useBanner } from "./ui/banner.js";
import { ProgressProvider, useLiveJob, useViewer } from "./state/progress.js";
import { RefineProvider, useRefineLoops } from "./state/refine.js";
import { useWaitingRenders } from "./state/waiting.js";
import { PipelineIcon, kindOf } from "./shared/pipeline_kind.js";
import { Switch } from "./ui/components.js";
import { IconCheck, IconClock, IconGear, IconPlus, IconX } from "./ui/icons.js";
import * as api from "./lib/api.js";
import { ActivityRail } from "./panels/activity.js";
import { Settings } from "./panels/settings.js";
import { OpenStage, SourceStage } from "./stages/open.js";
import { Landing } from "./stages/landing.js";
import { PipelineStage } from "./stages/pipeline.js";
import { PromptsStage } from "./stages/prompts.js";
import { GenerateStage } from "./stages/generate.js";
import { GalleryStage } from "./stages/gallery.js";
import { LibraryView } from "./panels/library.js";
import { PlacesRail } from "./panels/places.js";
import { PromptsPlace } from "./panels/prompts_place.js";
import { BuildStage } from "./stages/build/build.js";
import { CatalogView } from "./stages/catalog/catalog.js";
import { CatalogTabs, ViewSwitch } from "./stages/catalog/row.js";
import { TABS, useCatalog } from "./stages/catalog/state.js";

// The chain has two halves, joined at one seam: make (prompts to renders) and
// build (frames to sheet and animation, sprite-workbench's own pages).
const MAKE_STEPS = [
  { id: "open", name: "open" },
  { id: "pipeline", name: "pipeline" },
  { id: "prompts", name: "prompts" },
  { id: "generate", name: "generate" },
  { id: "gallery", name: "gallery" },
];
const BUILD_STEPS = [
  { id: "pick", name: "pick" },
  { id: "edit", name: "edit" },
  { id: "pack", name: "pack" },
  { id: "animate", name: "animate" },
];
const STEPS = [...MAKE_STEPS, ...BUILD_STEPS];
const STEP_NAMES = STEPS.map((s) => s.id);
const BUILD_NAMES = BUILD_STEPS.map((s) => s.id);
// The activity event that says a build step has been saved for a frame set.
const BUILD_EVENTS = { pick: "picked", edit: "cutout", pack: "packed", animate: "animated" };
// A folder opened from the command line has no projects.json entry.
const CLI_ID = "cli";
const DRAFT_ID = "draft";

// Only the pin is remembered; the activity bar itself is closed on every start. What
// counts as new is "since the bar was last open", kept per project folder.
const PIN_KEY = "asset-workbench:activity-pinned";
const SEEN_KEY = "asset-workbench:activity-seen:";

function stored(key) {
  try {
    return localStorage.getItem(key);
  } catch (error) {
    return null; // storage can be blocked; everything still works for this session
  }
}

function store(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch (error) {
    /* as above */
  }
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
const INITIAL_ROUTE = parseRoute(location.hash, STEP_NAMES, TAB_NAMES);
const ASKED_STAGE = STEP_NAMES.includes(ASKED.get("stage")) ? ASKED.get("stage") : null;
// The hash's step is for the project the page was reloaded on, once; ?stage= is for every project.
const HASH_STAGE = INITIAL_ROUTE?.stage || null;

// Where a project that was set up before should open: the first step it has not finished.
export function resumeStage({ studio, pipeline, buildOnly }) {
  const stages = studio ? studio.stages : {};
  if (buildOnly) return "pick";
  if ((stages.generate?.count || 0) > 0) return "gallery";
  if (pipeline && (stages.prompts?.count || 0) > 0) return "generate";
  return pipeline ? "prompts" : "pipeline";
}

function folderName(path) {
  return String(path).split(/[\\/]/).filter(Boolean).pop() || String(path);
}

// The chain as numbered steps joined by hairlines: the current one filled, a
// step that has left evidence ticked, the rest numbers. `disabled` names steps
// that cannot be visited yet (a draft can only be on "open").
function Stepper({ active, done, disabled, onStep, why, notes = {}, attention = new Set(), lead = null }) {
  const group = (steps, first) =>
    steps.map(
      (s, i) => html`<div class="step-slot" key=${s.id}>
        <button class=${"step" + (s.id === active ? " on" : "") + (done.has(s.id) ? " done" : "") + (attention.has(s.id) ? " attention" : "")}
          aria-current=${s.id === active ? "step" : undefined}
          title=${disabled.has(s.id) ? (why && why[s.id]) || "" : ""}
          disabled=${disabled.has(s.id)} onClick=${() => onStep(s.id)}>
          <span class="step-dot">
            ${attention.has(s.id) ? "!" : done.has(s.id) && s.id !== active ? html`<${IconCheck} size=${12} />` : first + i + 1}
          </span>
          <span class="step-text">
            <span class="step-name">${s.name}</span>
            ${notes[s.id] && html`<span class="step-note">${notes[s.id]}</span>`}
          </span>
        </button>
        ${i < steps.length - 1 && html`<span class="step-link"></span>`}
      </div>`
    );
  return html`<nav class="stepper" aria-label="stages">
    ${lead && html`${lead}<span class="step-lead-sep" role="separator"></span>`}
    <span class="step-group make"><i></i>make</span>
    ${group(MAKE_STEPS, 0)}
    <span class="step-seam" role="separator"></span>
    <span class="step-group build"><i></i>build</span>
    ${group(BUILD_STEPS, MAKE_STEPS.length)}
  </nav>`;
}

function App() {
  const [theme, toggleTheme] = useTheme();
  const showBanner = useBanner();
  const [entries, setEntries] = useState([]);
  const [studio, setStudio] = useState(null);
  const [hasFolder, setHasFolder] = useState(null);
  const [settings, setSettings] = useState(null);
  const [showSettings, setShowSettings] = useState(false);
  // The rail's places. Only projects has tabs and steps; the library and the prompts
  // open with a project or without one.
  const [place, setPlace] = useState(INITIAL_ROUTE?.place ?? "projects");
  const libraryOpen = place === "library";
  const promptsOpen = place === "prompts";
  const inProjects = place === "projects";
  const setLibraryOpen = (on) => setPlace(on ? "library" : "projects");
  // Closed until asked for: `activityOpen` shows it over the stage, `pinned` docks it beside.
  const [activityOpen, setActivityOpen] = useState(false);
  const [pinned, setPinned] = useState(() => stored(PIN_KEY) === "1");
  const [hasDraft, setHasDraft] = useState(false);
  const [draftActive, setDraftActive] = useState(false);
  const [draftIntent, setDraftIntent] = useState("idea");
  const [events, setEvents] = useState([]);
  const [stageById, setStageById] = useState({});
  // Each project's other view: the make and build steps ("workflow"), or what the game needs and what is missing ("catalog").
  const [viewById, setViewById] = useState({});
  const [pipelineById, setPipelineById] = useState({});
  // Bumped after a save, so state (the step ticks) and the tabs re-fetch.
  const [version, setVersion] = useState(0);

  const [entriesLoaded, setEntriesLoaded] = useState(false);
  const refreshProjects = () =>
    api.projects.list().then((d) => { setEntries(d.entries); setEntriesLoaded(true); }).catch(() => setEntriesLoaded(true));
  const bump = () => setVersion((v) => v + 1);
  const shown = pinned || activityOpen;
  const setPin = (next) => {
    setPinned(next);
    store(PIN_KEY, next ? "1" : "0");
  };
  // Pinned, the button un-docks it; otherwise it opens and closes the drawer.
  const toggleActivity = () => {
    if (pinned) { setPin(false); setActivityOpen(false); } else setActivityOpen(!activityOpen);
  };
  const closeActivity = () => { setPin(false); setActivityOpen(false); };
  const { job: liveJob } = useLiveJob();

  useEffect(() => { api.settings.read().then(setSettings).catch(() => {}); }, []);
  useEffect(() => { refreshProjects(); }, [version]);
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
  useEffect(() => {
    if (!activityOpen || pinned) return undefined;
    const onKey = (event) => { if (event.key === "Escape") setActivityOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [activityOpen, pinned]);

  // How many events are newer than the last time the bar was open for this project.
  // A project never seen before starts at zero, not at its whole history.
  const seenKey = studio ? SEEN_KEY + studio.folder : null;
  const [seen, setSeen] = useState({ key: null, at: null });
  useEffect(() => {
    if (!seenKey) return;
    const [at, n] = String(stored(seenKey) || "").split(":").map(Number);
    setSeen(Number.isFinite(at) && Number.isFinite(n) && stored(seenKey) !== null
      ? { key: seenKey, at, n }
      : { key: seenKey, at: null, n: 0 });
  }, [seenKey]);
  useEffect(() => {
    if (!seenKey || seen.key !== seenKey || events.length === 0) return;
    if (!shown && seen.at !== null) return;
    const now = seenNow(events);
    if (now.at !== seen.at || now.n !== seen.n) {
      store(seenKey, `${now.at}:${now.n}`);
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
  const view = viewById[activeId] === "catalog" ? "catalog" : "workflow";
  const setView = (name) => setViewById((m) => ({ ...m, [activeId]: name }));
  // The catalog's data and tab, held here because the steps row shows its tabs.
  const catalog = useCatalog(activeId, inProjects && view === "catalog" && !!studio && !!activeId);
  const setStage = (id, name) => setStageById((m) => ({ ...m, [id]: name }));
  // The status strip's "view" takes you back to the stage that owns the job.
  // A refine loop's job belongs to the prompts step, where its row shows it.
  useViewer((name) => { setView("workflow"); setStage(activeId, name === "refine" ? "prompts" : name); });
  const loops = useRefineLoops();
  loops.setOpener(() => { setLibraryOpen(false); setStage(activeId, "prompts"); });
  useEffect(() => loops.reset(!!activeId), [activeId]);
  const activePipeline = activeId ? pipelineById[activeId] ?? null : null;
  const [checkedById, setCheckedById] = useState({}); // projects whose saved pipeline has been looked up
  // Renders that were waiting behind another when the page last went away. A resumed one that
  // ends changes what the open stage shows, so the stage is built again from what is saved.
  const [renewed, setRenewed] = useState(0);
  const waiting = useWaitingRenders(studio && activeId ? activeId : null, {
    onSettled: () => { bump(); setRenewed((n) => n + 1); },
    onFailed: (error) => showBanner(error, true),
  });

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

  // The address follows the page: a hash per place, project, view and step (or catalog tab), so a
  // reload, Back or a pasted link returns to it. Held back while a project named in the address is
  // being opened or a step is still being resolved, so the hash asked for is not overwritten.
  const routeWritten = useRef(false);
  const viewSeeded = useRef(false);
  const wantedProject = useRef(INITIAL_ROUTE?.projectId ?? null);
  const seedRoute = (id) => {
    if (INITIAL_ROUTE?.view === "catalog") setViewById((m) => (m[id] == null ? { ...m, [id]: "catalog" } : m));
    if (INITIAL_ROUTE?.tab) catalog.setTab(INITIAL_ROUTE.tab);
  };
  useEffect(() => {
    if (viewSeeded.current || !activeId || INITIAL_ROUTE?.projectId) return;
    viewSeeded.current = true;
    seedRoute(activeId);
  }, [activeId]);
  // A project named in the address is opened once the list is known; one that is not there is ignored.
  useEffect(() => {
    if (projectSettled || !entriesLoaded) return;
    const id = wantedProject.current;
    wantedProject.current = null;
    const settle = () => setProjectSettled(true);
    if (!id || id === listedActive || !entries.some((e) => e.id === id)) {
      // A project that is gone is ignored whole: its view and tab are not the active project's.
      if (id && id === listedActive) seedRoute(id);
      settle();
      return;
    }
    seedRoute(id);
    api.projects.open(id)
      .then((data) => landOn(data, id, null))
      .then(refreshProjects)
      .catch((e) => showBanner(e, true))
      .then(settle);
  }, [entriesLoaded, projectSettled]);
  useEffect(() => {
    if (!projectSettled || (inProjects && view === "workflow" && !stage)) return;
    const hash = formatRoute({
      place, projectId: inProjects ? listedActive : null, view, stage, tab: view === "catalog" ? catalog.tab : null,
    });
    if (hashPath(location.hash) === hash.slice(1)) { routeWritten.current = true; return; }
    history[routeWritten.current ? "pushState" : "replaceState"](null, "", hash);
    routeWritten.current = true;
  }, [place, view, stage, inProjects, listedActive, catalog.tab, projectSettled]);
  useEffect(() => {
    const onHash = () => {
      const route = parseRoute(location.hash, STEP_NAMES, TAB_NAMES);
      if (!route) return;
      const target = route.projectId && route.projectId !== activeId && entries.some((e) => e.id === route.projectId)
        ? route.projectId : activeId;
      // A change of the query alone (the lightbox, Back from it) is the page's own business.
      const same = route.place === place && (route.place !== "projects" || (
        target === activeId && route.view === view && (!route.stage || route.stage === stage) &&
        (!route.tab || route.tab === catalog.tab)));
      if (same) return;
      setPlace(route.place);
      if (route.place !== "projects" || !target) return;
      setDraftActive(false);
      setViewById((m) => ({ ...m, [target]: route.view }));
      if (route.tab) catalog.setTab(route.tab);
      // Setting the step here would be overwritten by openEntry's stale copy of it, so it goes along.
      if (target !== activeId) openEntry(target, route.stage);
      else if (route.stage) setStage(target, route.stage);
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

  const setPipeline = (ref) => {
    setPipelineById((m) => ({ ...m, [activeId]: ref }));
    api.generate.setPipeline(ref).catch((error) => showBanner(error, true));
  };

  function landOn(data, id, name) {
    setLibraryOpen(false);
    setStudio(data);
    setHasFolder(true);
    setHasDraft(false);
    setDraftActive(false);
    if (name) setStage(id, name);
    refreshProjects();
  }

  // `name` is a step asked for by the address; it wins over the one the project was last on.
  function openEntry(id, name) {
    api.projects
      .open(id)
      .then((data) => landOn(data, id, name ?? stageById[id]))
      .catch((e) => showBanner(e, true));
  }

  // From the library: back to the frame set an output was built from, or to the
  // renders behind it, in the project that made it (found, or added, by path).
  function openFrameSet(lineage) {
    api.projects
      .openPath(lineage.project_path)
      .then(([, id]) =>
        api.build.open(lineage.set).then(() => api.state()).then((data) => landOn(data, id, "pick"))
      )
      .catch((e) => showBanner(e, true));
  }

  function openRenders(lineage) {
    api.projects
      .openPath(lineage.project_path)
      .then(([data, id]) => landOn(data, id, "gallery"))
      .catch((e) => showBanner(e, true));
  }

  function removeEntry(id) {
    api.projects
      .remove(id)
      .then(() => {
        if (id === activeId) { setStudio(null); setHasFolder(false); }
        refreshProjects();
      })
      .catch((e) => showBanner(e, true));
  }

  function selectTab(id) {
    setLibraryOpen(false);
    if (id === DRAFT_ID) { setDraftActive(true); return; }
    setDraftActive(false);
    if (id !== activeId) openEntry(id);
  }

  function closeTab(id) {
    if (id === DRAFT_ID) { setHasDraft(false); setDraftActive(false); }
    else removeEntry(id);
  }

  // `intent` is "frames" when the landing page's footage door was used; the tab's "+" passes an event.
  function addProject(intent) {
    setDraftIntent(intent === "frames" ? "frames" : "idea");
    setLibraryOpen(false); setHasDraft(true); setDraftActive(true);
  }

  // A drive-root project has no folder name, so fall back to its path like the
  // CLI tab does -- the label should never render blank.
  const tabs = entries.map((e) => ({ id: e.id, label: e.label || folderName(e.path), path: e.path }));
  if (hasFolder === true && listedActive === null && studio) {
    tabs.unshift({ id: CLI_ID, label: folderName(studio.folder), path: studio.folder });
  }
  if (hasDraft) tabs.push({ id: DRAFT_ID, label: "new project", path: "" });

  const showDraft = draftActive;
  const showProject = !draftActive && hasFolder === true;
  const showEmpty = !draftActive && hasFolder === false;
  const activeTab = !inProjects ? null : draftActive ? DRAFT_ID : activeId;

  const s = studio ? studio.stages : {};
  const activeSet = studio?.build?.active ?? null;
  const builtDone = BUILD_NAMES.filter((name) =>
    events.some((e) => e.kind === BUILD_EVENTS[name] && e.set === activeSet && activeSet !== null)
  );
  const done = new Set(
    [
      studio && "open",
      activePipeline && "pipeline",
      (s.prompts?.count || 0) > 0 && "prompts",
      (s.generate?.count || 0) > 0 && "generate",
      (s.gallery?.kept || 0) > 0 && "gallery",
      ...builtDone,
    ].filter(Boolean)
  );

  // One line under each step saying what it holds, so the band reads as a summary.
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const failedImages = s.generate?.failed || 0;
  const activeFrames = studio?.build?.sets?.find((x) => x.name === studio.build.active);
  const notes = {
    open: studio ? folderName(studio.folder) : "",
    pipeline: activePipeline
      ? html`<span class="step-kind">${pipelineKind && html`<span class=${"k-icon k-" + kindOf(pipelineKind)} title=${kindOf(pipelineKind) + " pipeline"}>
          <${PipelineIcon} type=${pipelineKind} size=${11} /></span>`}${String(activePipeline).split(":").pop().replace(/\.json$/, "")}</span>`
      : "choose one",
    prompts: (s.prompts?.count || 0) > 0 ? plural(s.prompts.count, "prompt") : "none yet",
    generate: failedImages > 0 ? `${failedImages} failed, retry`
      : (s.generate?.count || 0) > 0 ? plural(s.generate.count, "image") : "",
    gallery: (s.gallery?.kept || 0) > 0 ? `${s.gallery.kept} kept`
      : (s.generate?.count || 0) > 0 ? plural(s.generate.count, "image") : "",
    pick: activeFrames ? plural(activeFrames.count, "frame") : "needs frames",
  };
  for (const name of ["edit", "pack", "animate"]) if (done.has(name)) notes[name] = "saved";
  // A step that needs a look: the last render left images that failed.
  const attention = new Set(failedImages > 0 ? ["generate"] : []);

  // The guided chain: a step the project is not ready for is not clickable.
  // Generate needs a pipeline and saved prompts; gallery needs renders; the
  // build steps need a frame set, which the gallery's "build sprites" makes.
  const blocked = new Set();
  const why = {};
  if (!(activePipeline && (s.prompts?.count || 0) > 0)) blocked.add("generate");
  if (!((s.generate?.count || 0) > 0)) blocked.add("gallery");
  // The build steps are never locked: with no frame set they open a start page
  // (import a folder or a video, or build from renders), so the build half works alone.

  // The steps span the full width above the stage and the rail, so one rule runs under both.
  return html`
    <div class="shell">
      <header class="title-bar">
        <img class="app-mark" src="./logo.svg" alt="" />
        <span class="title">asset-workbench</span>
        ${showProject && studio &&
        html`<span class="subtitle" title=${studio.folder}>${folderName(studio.folder)}</span>`}
        <span class="grow"></span>
        ${showProject && inProjects && view === "workflow" &&
        html`<button class=${"activity-btn" + (shown ? " on" : "")} aria-pressed=${shown}
          title=${pinned ? "unpin the activity bar" : "recent activity"}
          aria-label=${"activity" + (unseen ? `, ${unseen} new` : "") + (liveJob ? ", a job is running" : "")}
          onClick=${toggleActivity}>
          <${IconClock} size=${15} />
          <span class="activity-label">activity</span>
          ${unseen > 0 && html`<span class="activity-badge mono">${unseen > 9 ? "9+" : unseen}</span>`}
          ${liveJob && html`<span class="jdot live"></span>`}
        </button>`}
        <button class="icon-btn" title="settings" onClick=${() => setShowSettings(true)}>
          <${IconGear} size=${16} />
        </button>
        <${Switch} label="dark" title="switch between dark and light"
          checked=${theme === "dark"} onChange=${toggleTheme} />
      </header>

      ${showSettings &&
      html`<${Settings} settings=${settings}
        onSaved=${(saved) => { setSettings(saved); setShowSettings(false); }}
        onClose=${() => setShowSettings(false)} />`}

      <div class="shell-body">
      <${PlacesRail} place=${place} onPlace=${setPlace} />
      <div class="shell-col">
      ${inProjects && html`<div class="tabs-bar">
        <div class="tabs">
          ${tabs.map(
            (t) => html`<span class=${"tab" + (t.id === activeTab ? " on" : "")}
              key=${t.id} title=${t.path || t.label} onClick=${() => selectTab(t.id)}>
              <span class="dot"></span>
              <span class="label">${t.label}</span>
              <button class="close" title="close"
                onClick=${(ev) => { ev.stopPropagation(); closeTab(t.id); }}>
                <${IconX} size=${13} />
              </button>
            </span>`
          )}
          <button class="tab-add" title="open a new project" onClick=${addProject}>
            <${IconPlus} size=${14} /> new
          </button>
        </div>
      </div>
      `}

      ${inProjects && showDraft &&
      html`<${Stepper} active="open" done=${new Set()}
        disabled=${new Set(STEP_NAMES.filter((n) => n !== "open"))} onStep=${() => {}} />`}
      ${inProjects && !showDraft && showProject && (view === "workflow"
        ? html`<${Stepper} active=${stage} done=${done} disabled=${blocked} why=${why} notes=${notes} attention=${attention}
            lead=${html`<${ViewSwitch} view=${view} onView=${setView} />`} onStep=${(name) => setStage(activeId, name)} />`
        : html`<nav class="stepper cat-nav" aria-label="catalog">
            <${ViewSwitch} view=${view} onView=${setView} /><span class="step-lead-sep" role="separator"></span>
            <${CatalogTabs} catalog=${catalog} />
          </nav>`)}

      ${inProjects && !showDraft && showProject && view === "workflow" && waiting.left.length > 0 &&
      html`<div class="waiting-note" role="status">
        <span><b>${waiting.left.length} ${waiting.left.length === 1 ? "render was" : "renders were"}</b> waiting
          when this page closed.</span>
        <span class="grow"></span>
        <button class="btn tonal small" title="run them now, in the order they were asked for"
          onClick=${waiting.resume}>resume</button>
        <button class="btn text small" title="forget them" onClick=${waiting.discard}>discard</button>
      </div>`}

      <main>
        <div class="work-main">
        ${libraryOpen
          ? html`<${LibraryView} onOpenSet=${openFrameSet} onOpenRenders=${openRenders} />`
          : promptsOpen
          ? html`<${PromptsPlace} />`
          : showDraft
          ? html`<div class="project">
              <${OpenStage} intent=${draftIntent} onOpened=${(data, id) => landOn(data, id, null)}
                onOpenedForFrames=${(data, id) => landOn(data, id, "pick")} />
            </div>`
          : showProject && view === "catalog"
          ? html`<div class="project"><${CatalogView} catalog=${catalog} /></div>`
          : showProject
          ? html`<div class="project" key=${renewed}>
              ${stage === null
                ? html`<div class="empty">loading…</div>`
                : BUILD_NAMES.includes(stage)
                ? html`<${BuildStage} name=${stage} version=${version} onSaved=${bump}
                    onContinue=${() => {
                      const next = BUILD_NAMES[BUILD_NAMES.indexOf(stage) + 1];
                      if (next) setStage(activeId, next);
                    }}
                    onNewSet=${() => setStage(activeId, "gallery")}
                    onStart=${(step) => setStage(activeId, step)} />`
                : stage === "open"
                ? html`<${SourceStage} state=${studio} onNewProject=${addProject} />`
                : stage === "pipeline"
                ? html`<${PipelineStage} selected=${activePipeline} onSelect=${setPipeline}
                    comfyHost=${settings?.comfy_host} onChanged=${bump}
                    onContinue=${() => setStage(activeId, "prompts")} />`
                : stage === "prompts"
                ? html`<${PromptsStage} pipeline=${activePipeline} onChanged=${bump}
                    onContinue=${() => setStage(activeId, "generate")}
                    onGallery=${() => setStage(activeId, "gallery")} />`
                : stage === "generate"
                ? html`<${GenerateStage} pipeline=${activePipeline} onChanged=${bump}
                    goGallery=${() => setStage(activeId, "gallery")} />`
                : html`<${GalleryStage} onChanged=${bump} onOpenLibrary=${() => setLibraryOpen(true)}
                    onBuilt=${(result, then) => {
                      const count = result.frames.length;
                      showBanner(`built ${result.name}: ${count} frame${count === 1 ? "" : "s"}` +
                        (result.notes.length ? ` · ${result.notes.join("; ")}` : ""));
                      bump();
                      setStage(activeId, then);
                    }} />`}
            </div>`
          : showEmpty
          ? html`<${Landing} entries=${entries} onOpen=${openEntry} onNew=${addProject} />`
          : html`<div class="empty">loading…</div>`}
        </div>
        ${showProject && inProjects && view === "workflow" && shown && html`
          ${!pinned && html`<div class="rail-scrim" onClick=${closeActivity}></div>`}
          <${ActivityRail} version=${version} pinned=${pinned}
            onPin=${() => { setPin(!pinned); setActivityOpen(false); }} onClose=${closeActivity}
            onJump=${(stageName) => {
              if (!pinned) setActivityOpen(false);
              if (stageName === "library") setLibraryOpen(true);
              else { setView("workflow"); setStage(activeId, stageName); }
            }} />`}
      </main>
      </div>
      </div>
    </div>
  `;
}

render(
  html`<${BannerProvider}><${ProgressProvider}><${RefineProvider}><${App} /><//><//><//>`,
  document.getElementById("app")
);

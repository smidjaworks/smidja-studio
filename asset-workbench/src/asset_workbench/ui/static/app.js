"use strict";

// The root: a title bar, the open projects as tabs, a five-step stepper, and
// one stage at a time. Project selection, stage navigation, the chosen pipeline
// and settings live here; each stage fetches and owns its own data.

import { render } from "./vendor/preact.module.js";
import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./lib/html.js";
import { useTheme } from "./lib/hooks.js";
import { BannerProvider, useBanner } from "./ui/banner.js";
import { ProgressProvider, useViewer } from "./state/progress.js";
import { Switch } from "./ui/components.js";
import { IconCheck, IconClock, IconGear, IconLibrary, IconPlus, IconX } from "./ui/icons.js";
import * as api from "./lib/api.js";
import { ActivityRail } from "./panels/activity.js";
import { Settings } from "./panels/settings.js";
import { OpenStage, SourceStage } from "./stages/open.js";
import { PipelineStage } from "./stages/pipeline.js";
import { PromptsStage } from "./stages/prompts.js";
import { GenerateStage } from "./stages/generate.js";
import { GalleryStage } from "./stages/gallery.js";
import { LibraryView } from "./panels/library.js";
import { BuildStage } from "./stages/build/build.js";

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

const ASKED = new URLSearchParams(location.search);
const DEFAULT_STAGE = STEP_NAMES.includes(ASKED.get("stage")) ? ASKED.get("stage") : "pipeline";

function folderName(path) {
  return String(path).split(/[\\/]/).filter(Boolean).pop() || String(path);
}

// The chain as numbered steps joined by hairlines: the current one filled, a
// step that has left evidence ticked, the rest numbers. `disabled` names steps
// that cannot be visited yet (a draft can only be on "open").
function Stepper({ active, done, disabled, onStep, why, notes = {}, attention = new Set() }) {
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
  // The library is not a step: it opens over the project (or with none open).
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [histCollapsed, setHistCollapsed] = useState(() => {
    try {
      const saved = localStorage.getItem("asset-workbench:activity");
      // Never chosen: open on a wide window, closed where it would cover the stage.
      return saved ? saved === "collapsed" : window.innerWidth <= 760;
    } catch (error) {
      return window.innerWidth <= 760;
    }
  });
  const [hasDraft, setHasDraft] = useState(false);
  const [draftActive, setDraftActive] = useState(false);
  const [events, setEvents] = useState([]);
  const [stageById, setStageById] = useState({});
  const [pipelineById, setPipelineById] = useState({});
  // Bumped after a save, so state (the step ticks) and the tabs re-fetch.
  const [version, setVersion] = useState(0);

  const refreshProjects = () =>
    api.projects.list().then((d) => setEntries(d.entries)).catch(() => {});
  const bump = () => setVersion((v) => v + 1);
  const toggleHist = () =>
    setHistCollapsed((collapsed) => {
      const next = !collapsed;
      try {
        localStorage.setItem("asset-workbench:activity", next ? "collapsed" : "open");
      } catch (error) {
        /* storage can be blocked; the rail still toggles for this session */
      }
      return next;
    });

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

  const listedActive = entries.find((e) => e.is_active)?.id ?? null;
  const activeId = listedActive ?? (hasFolder === true ? CLI_ID : null);
  // A project that has frame sets but never had prompts (one that began as a
  // folder of frames) opens on pick, not on the make steps it has no use for.
  const buildSets = studio?.build?.sets?.length || 0;
  const buildOnly = buildSets > 0 && !((studio?.stages?.prompts?.count || 0) > 0);
  const stage = stageById[activeId] ?? (buildOnly && !STEP_NAMES.includes(ASKED.get("stage")) ? "pick" : DEFAULT_STAGE);
  const setStage = (id, name) => setStageById((m) => ({ ...m, [id]: name }));
  // The status strip's "view" takes you back to the stage that owns the job.
  useViewer((name) => setStage(activeId, name));
  const activePipeline = activeId ? pipelineById[activeId] ?? null : null;

  // Each project remembers its chosen preset in its own folder (pipeline.json),
  // so the choice outlives the session; sessionStorage only covers an older
  // project whose choice was made before that file existed.
  useEffect(() => {
    if (!studio || !activeId || pipelineById[activeId] != null) return;
    const id = activeId;
    api.generate.pipeline().then(({ pipeline }) => {
      let saved = pipeline;
      try {
        saved = saved || sessionStorage.getItem("pipeline:" + studio.folder);
      } catch (error) {
        /* storage can be blocked; the saved file is still honoured */
      }
      if (saved) setPipelineById((m) => (m[id] != null ? m : { ...m, [id]: saved }));
    }).catch(() => {});
  }, [studio, activeId]);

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
    setStage(id, name);
    refreshProjects();
  }

  function openEntry(id) {
    api.projects
      .open(id)
      .then((data) => landOn(data, id, stageById[id] ?? DEFAULT_STAGE))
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

  function addProject() { setLibraryOpen(false); setHasDraft(true); setDraftActive(true); }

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
  const activeTab = libraryOpen ? null : draftActive ? DRAFT_ID : activeId;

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
    pipeline: activePipeline ? String(activePipeline).split(":").pop().replace(/\.json$/, "") : "choose one",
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
        ${showProject && !libraryOpen &&
        html`<button class=${"icon-btn clock-narrow" + (histCollapsed ? "" : " on")}
          title="recent activity" aria-label="toggle recent activity" onClick=${toggleHist}>
          <${IconClock} size=${16} />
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

      <div class="tabs-bar">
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
        <span class="grow"></span>
        <span class="tabs-rule"></span>
        <button class=${"tab library-tab" + (libraryOpen ? " on" : "")} aria-pressed=${libraryOpen}
          title="every image, sheet and animation saved from any project"
          onClick=${() => setLibraryOpen(true)}>
          <${IconLibrary} size=${14} /> <span class="label">library</span>
        </button>
      </div>

      ${!libraryOpen && showDraft &&
      html`<${Stepper} active="open" done=${new Set()}
        disabled=${new Set(STEP_NAMES.filter((n) => n !== "open"))} onStep=${() => {}} />`}
      ${!libraryOpen && !showDraft && showProject &&
      html`<${Stepper} active=${stage} done=${done} disabled=${blocked} why=${why} notes=${notes} attention=${attention}
        onStep=${(name) => setStage(activeId, name)} />`}

      <main>
        <div class="work-main">
        ${libraryOpen
          ? html`<${LibraryView} onOpenSet=${openFrameSet} onOpenRenders=${openRenders} />`
          : showDraft
          ? html`<div class="project">
              <${OpenStage} onOpened=${(data, id) => landOn(data, id, "pipeline")}
                onOpenedForFrames=${(data, id) => landOn(data, id, "pick")} />
            </div>`
          : showProject
          ? html`<div class="project">
              ${BUILD_NAMES.includes(stage)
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
                    comfyHost=${settings?.comfy_host}
                    onContinue=${() => setStage(activeId, "prompts")} />`
                : stage === "prompts"
                ? html`<${PromptsStage} onChanged=${bump}
                    onContinue=${() => setStage(activeId, "generate")} />`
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
          ? html`<div class="empty-state">
              <div>no project open</div>
              <button class="btn filled" onClick=${addProject}>open project</button>
            </div>`
          : html`<div class="empty">loading…</div>`}
        </div>
        ${showProject && !libraryOpen &&
        html`<${ActivityRail} version=${version} collapsed=${histCollapsed}
          onToggle=${toggleHist}
          onJump=${(stageName) => (stageName === "library" ? setLibraryOpen(true) : setStage(activeId, stageName))} />`}
      </main>
    </div>
  `;
}

render(
  html`<${BannerProvider}><${ProgressProvider}><${App} /><//><//>`,
  document.getElementById("app")
);

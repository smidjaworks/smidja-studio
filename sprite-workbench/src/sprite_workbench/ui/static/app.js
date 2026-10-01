"use strict";

// The workbench page: projects as tabs across the top, the chain as a
// horizontal stepper under them, one stage at a time below that, and the
// library as a view of its own beside the tabs. This module owns what is
// open and which step is current; everything it draws is a component from
// chrome.js, library.js or stages/.

import { render } from "./vendor/preact.module.js";
import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import { folderName } from "./format.js";
import * as api from "./api.js";
import { BannerProvider, useBanner } from "./banner.js";
import { ProgressProvider, useProgress } from "./progress.js";
import { useTheme } from "./hooks.js";
import { ProjectTabs, STEP_NAMES, Stepper, TitleBar, doneSteps } from "./chrome.js";
import { LibraryPage } from "./library.js";
import { ExtractStage, SourceStage } from "./stages/extract.js";
import { PickStage } from "./stages/pick.js";
import { EditStage } from "./stages/edit/index.js";
import { PackStage } from "./stages/pack.js";
import { AnimateStage } from "./stages/animate.js";

const PAGES = {
  pick: PickStage,
  edit: EditStage,
  pack: PackStage,
  animate: AnimateStage,
};
// A folder opened straight from the command line has no projects.json
// entry; the registry knows it under this id.
const CLI_ID = "cli";
const DRAFT_ID = "draft";

// What the URL asked for, read once: ?stage= picks the opening step,
// ?view=library opens the library, ?view=new a "new project" tab.
const ASKED = new URLSearchParams(location.search);
const ASKED_VIEW = ASKED.get("view");
const DEFAULT_STAGE = STEP_NAMES.includes(ASKED.get("stage")) ? ASKED.get("stage") : "pick";

function App() {
  const [state, setState] = useState(null);
  // Distinct from `state` so "no folder open yet" never gets mistaken for
  // "still loading" -- the server can legitimately have nothing active.
  const [hasFolder, setHasFolder] = useState(null);
  const [entries, setEntries] = useState([]);
  const [theme, toggleTheme] = useTheme();
  const showBanner = useBanner();
  const track = useProgress();
  const [view, setView] = useState(() => (ASKED_VIEW === "library" ? "library" : "project"));
  // The "new project" tab: it exists once + is pressed (or ?view=new asked
  // for it), and it is the tab being looked at until a project tab is
  // clicked or it is closed.
  const [hasDraft, setHasDraft] = useState(ASKED_VIEW === "new");
  const [draftActive, setDraftActive] = useState(ASKED_VIEW === "new");
  // Each project keeps its own place in the chain, like the mockup.
  const [stageByProject, setStageByProject] = useState({});
  // Bumped after a save, so the whole chain -- including which folder each
  // later stage now reads -- is re-fetched from the server.
  const [version, setVersion] = useState(0);

  const refreshProjects = () =>
    api.projects.list().then((data) => setEntries(data.entries)).catch(() => {});

  useEffect(() => {
    refreshProjects();
  }, [version]);

  useEffect(() => {
    api
      .state()
      .then((data) => {
        setState(data);
        setHasFolder(true);
      })
      .catch(() => {
        setState(null);
        setHasFolder(false);
      });
  }, [version]);

  useEffect(() => {
    document.title = state
      ? "sprite-workbench - " + folderName(state.input)
      : "sprite-workbench";
  }, [state]);

  const listedActive = entries.find((entry) => entry.is_active)?.id ?? null;
  const activeId = listedActive ?? (hasFolder === true ? CLI_ID : null);

  const stage = stageByProject[activeId] ?? DEFAULT_STAGE;
  const setStage = (id, name) =>
    setStageByProject((map) => ({ ...map, [id]: name }));

  function landOn(data, id, name) {
    setState(data);
    setHasFolder(true);
    setHasDraft(false);
    setDraftActive(false);
    setView("project");
    setStage(id, name);
    refreshProjects();
  }

  // Opening measures every frame the first time, so the bar watches it.
  function openEntry(id) {
    const label = entries.find((entry) => entry.id === id)?.label ?? "project";
    track(`opening ${label}`, (pid) => api.projects.open(id, pid))
      .then((data) => landOn(data, id, stageByProject[id] ?? DEFAULT_STAGE))
      .catch((error) => showBanner(error, true));
  }

  function removeEntry(id) {
    api.projects
      .remove(id)
      .then(() => {
        if (id === activeId) {
          setState(null);
          setHasFolder(false);
        }
        refreshProjects();
      })
      .catch((error) => showBanner(error, true));
  }

  function selectTab(id) {
    setView("project");
    if (id === DRAFT_ID) {
      setDraftActive(true);
      return;
    }
    setDraftActive(false);
    if (id !== activeId) openEntry(id);
  }

  function closeTab(id) {
    if (id === DRAFT_ID) {
      setHasDraft(false);
      setDraftActive(false);
    } else {
      removeEntry(id);
    }
  }

  function addProject() {
    setHasDraft(true);
    setDraftActive(true);
    setView("project");
  }

  // A library entry lands on the step that made it; one whose project is
  // no longer listed is added back first.
  function openProjectFromGallery(entry) {
    const first = entry.kind === "sheet" ? "pack" : "animate";
    const open = track(`opening ${entry.project_label}`, (pid) =>
      entry.project_id
        ? api.projects.open(entry.project_id, pid).then((data) => [data, entry.project_id])
        : api.projects.openPath(entry.project_path, entry.project_output_root, pid)
    );
    return open
      .then(([data, id]) => landOn(data, id, first))
      .catch((error) => {
        showBanner(error, true);
        throw error;
      });
  }

  const tabs = entries.map((entry) => ({
    id: entry.id,
    label: entry.label,
    path: entry.path,
    closeTitle: "remove from projects",
  }));
  if (hasFolder === true && listedActive === null) {
    tabs.unshift({
      id: CLI_ID,
      label: folderName(state.input),
      path: state.input,
      closeTitle: "close",
    });
  }
  if (hasDraft) tabs.push({ id: DRAFT_ID, label: "new project", path: "" });

  const showLibrary = view === "library";
  const showDraft = !showLibrary && draftActive;
  const showProject = !showLibrary && !draftActive && hasFolder === true;
  const showEmpty = !showLibrary && !draftActive && hasFolder === false;
  const activeTab = showLibrary ? null : draftActive ? DRAFT_ID : activeId;

  const Page = PAGES[stage];
  const current = state ? state.stages[stage] : null;
  const any = current && (state.stages.pick.count || state.stages.pack.count);

  return html`<div class="shell">
    <${TitleBar}
      subtitle=${showLibrary ? "library" : showProject ? state.input : ""}
      theme=${theme}
      onToggleTheme=${toggleTheme}
    />
    <${ProjectTabs}
      tabs=${tabs}
      activeId=${activeTab}
      onSelect=${selectTab}
      onClose=${closeTab}
      onAdd=${addProject}
      libraryOn=${showLibrary}
      onLibrary=${() => setView("library")}
    />
    <main>
      ${showLibrary
        ? html`<${LibraryPage} onOpenProject=${openProjectFromGallery} />`
        : showDraft
        ? html`<div class="project">
            <${Stepper}
              active="extract"
              done=${new Set()}
              disabled=${new Set(STEP_NAMES.filter((name) => name !== "extract"))}
              onStep=${() => {}}
              trailing="new project"
            />
            <${ExtractStage} onExtracted=${(data, id) => landOn(data, id, "pick")} />
          </div>`
        : showProject
        ? html`<div class="project">
            <${Stepper}
              active=${stage}
              done=${doneSteps(state)}
              disabled=${new Set()}
              onStep=${(name) => setStage(activeId, name)}
              trailing=${folderName(state.input)}
            />
            ${stage === "extract"
              ? html`<${SourceStage} state=${state} onNewProject=${addProject} />`
              : any
              ? html`<${Page}
                  key=${stage + ":" + current.input}
                  stage=${current}
                  onSaved=${() => setVersion((v) => v + 1)}
                  onContinue=${() => {
                    const next = STEP_NAMES[STEP_NAMES.indexOf(stage) + 1];
                    if (next) setStage(activeId, next);
                  }}
                />`
              : html`<div class="empty">no frames found in ${state.input}</div>`}
          </div>`
        : showEmpty
        ? html`<div class="empty-state">
            <div>no project open</div>
            <button class="btn filled" onClick=${addProject}>open project</button>
          </div>`
        : html`<div class="empty">loading…</div>`}
    </main>
  </div>`;
}

render(
  html`<${BannerProvider}><${ProgressProvider}><${App} /><//><//>`,
  document.getElementById("app")
);

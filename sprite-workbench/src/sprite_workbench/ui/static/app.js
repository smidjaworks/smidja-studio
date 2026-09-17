"use strict";

// The workbench page: projects as tabs across the top, the chain as a
// horizontal stepper under them, one stage at a time below that, and the
// library as a view of its own beside the tabs.

import { render } from "./vendor/preact.module.js";
import { useEffect, useState } from "./vendor/hooks.module.js";
import { folderName, html } from "./html.js";
import { getJson, postJson } from "./api.js";
import { useBanner } from "./components.js";
import { ProjectTabs, STEPS, Stepper, TitleBar } from "./chrome.js";
import { LibraryPage } from "./library.js";
import { ExtractStage, SourceStage } from "./stages/extract.js";
import { PickStage } from "./stages/pick.js";
import { EditStage } from "./stages/edit.js";
import { PackStage } from "./stages/pack.js";
import { AnimateStage } from "./stages/animate.js";

const PAGES = {
  pick: PickStage,
  edit: EditStage,
  pack: PackStage,
  animate: AnimateStage,
};
const STEP_NAMES = STEPS.map((step) => step.name);
const THEME_KEY = "sprite-workbench:theme";
// A folder opened straight from the command line has no projects.json
// entry; the registry knows it under this id.
const CLI_ID = "cli";
const DRAFT_ID = "draft";

// index.html sets data-theme on <html> before the page paints, so the
// initial read here just picks up what's already there.
function useTheme() {
  const [theme, setTheme] = useState(
    () => (document.documentElement.dataset.theme === "light" ? "light" : "dark")
  );
  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch (error) {
      /* storage can be blocked; the switch still applies for this load */
    }
    setTheme(next);
  };
  return [theme, toggle];
}

// Which steps have left something on disk, read off the chain: edit reads
// the picked folder once picks are saved, pack reads the cutouts once
// those are. Extract is done for any project that is open at all.
function doneSteps(state) {
  const done = new Set(["extract"]);
  if (!state) return done;
  if (state.stages.edit.input !== state.input) done.add("pick");
  if (state.stages.pack.input !== state.stages.edit.input) done.add("edit");
  return done;
}

function App() {
  const [state, setState] = useState(null);
  // Distinct from `state` so "no folder open yet" never gets mistaken for
  // "still loading" -- the server can legitimately have nothing active.
  const [hasFolder, setHasFolder] = useState(null);
  const [entries, setEntries] = useState([]);
  const [theme, toggleTheme] = useTheme();
  const [showBanner, banner] = useBanner();
  const askedView = new URLSearchParams(location.search).get("view");
  const [view, setView] = useState(() => (askedView === "library" ? "library" : "project"));
  // The "new project" tab: it exists once + is pressed (or ?view=new asked
  // for it), and it is the tab being looked at until a project tab is
  // clicked or it is closed.
  const [hasDraft, setHasDraft] = useState(askedView === "new");
  const [draftActive, setDraftActive] = useState(askedView === "new");
  // Each project keeps its own place in the chain, like the mockup.
  const [stageByProject, setStageByProject] = useState({});
  // Bumped after a save, so the whole chain -- including which folder each
  // later stage now reads -- is re-fetched from the server.
  const [version, setVersion] = useState(0);

  const refreshProjects = () =>
    getJson("/projects.json").then((data) => setEntries(data.entries)).catch(() => {});

  useEffect(() => {
    refreshProjects();
  }, [version]);

  useEffect(() => {
    getJson("/state.json")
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

  const defaultStage = (() => {
    const asked = new URLSearchParams(location.search).get("stage");
    return STEP_NAMES.includes(asked) ? asked : "pick";
  })();
  const stage = stageByProject[activeId] ?? defaultStage;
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

  function openEntry(id) {
    postJson("/projects/open", { id })
      .then((data) => landOn(data, id, stageByProject[id] ?? defaultStage))
      .catch((error) => showBanner(error.message, true));
  }

  function removeEntry(id) {
    postJson("/projects/remove", { id })
      .then(() => {
        if (id === activeId) {
          setState(null);
          setHasFolder(false);
        }
        refreshProjects();
      })
      .catch((error) => showBanner(error.message, true));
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

  function openProjectFromGallery(entry) {
    const first = entry.kind === "sheet" ? "pack" : "animate";
    const open = entry.project_id
      ? postJson("/projects/open", { id: entry.project_id }).then((data) => [data, entry.project_id])
      : postJson("/projects/add", {
          path: entry.project_path,
          output_root: entry.project_output_root,
        }).then((added) =>
          postJson("/projects/open", { id: added.id }).then((data) => [data, added.id])
        );
    open
      .then(([data, id]) => landOn(data, id, first))
      .catch((error) => showBanner(error.message, true));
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
    ${banner}
  </div>`;
}

render(html`<${App} />`, document.getElementById("app"));

"use strict";

// The workbench page: the chain state from the server, one stage at a time.

import { render } from "./vendor/preact.module.js";
import { useEffect, useState } from "./vendor/hooks.module.js";
import { folderName, html } from "./html.js";
import { getJson, postJson } from "./api.js";
import { Switch, useBanner } from "./components.js";
import { IconLayers, IconMoon, IconSun } from "./icons.js";
import { LibraryPage } from "./library.js";
import { Sidebar } from "./sidebar.js";
import { ExtractStage } from "./stages/extract.js";
import { PickStage } from "./stages/pick.js";
import { ProcessStage } from "./stages/process.js";
import { PackStage } from "./stages/pack.js";
import { AnimateStage } from "./stages/animate.js";

const PAGES = {
  extract: ExtractStage,
  pick: PickStage,
  process: ProcessStage,
  pack: PackStage,
  animate: AnimateStage,
};
const VIEWS = ["workflow", "library"];
const THEME_KEY = "sprite-workbench:theme";
const SIDEBAR_KEY = "sprite-workbench:sidebar";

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

function useSidebarCollapsed() {
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem(SIDEBAR_KEY) === "1";
    } catch (error) {
      return false;
    }
  });
  const toggle = () => {
    setCollapsed((was) => {
      const next = !was;
      try {
        localStorage.setItem(SIDEBAR_KEY, next ? "1" : "0");
      } catch (error) {
        /* storage can be blocked; the toggle still applies for this load */
      }
      return next;
    });
  };
  return [collapsed, toggle];
}

function App() {
  const [state, setState] = useState(null);
  // Distinct from `state` so "no folder open yet" never gets mistaken for
  // "still loading" -- the server can now legitimately have nothing active.
  const [hasFolder, setHasFolder] = useState(null);
  const [entries, setEntries] = useState([]);
  const [theme, toggleTheme] = useTheme();
  const [sidebarCollapsed, toggleSidebar] = useSidebarCollapsed();
  const [showBanner, banner] = useBanner();
  const [view, setView] = useState(() => {
    const asked = new URLSearchParams(location.search).get("view");
    return VIEWS.includes(asked) ? asked : "workflow";
  });
  const [stage, setStage] = useState(() => {
    const asked = new URLSearchParams(location.search).get("stage");
    return asked in PAGES ? asked : "extract";
  });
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
    if (state) document.title = "sprite-workbench - " + folderName(state.input);
  }, [state]);

  function openEntry(id) {
    postJson("/projects/open", { id })
      .then((data) => {
        setState(data);
        setHasFolder(true);
        setView("workflow");
        setStage("pick");
        refreshProjects();
      })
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

  function onExtracted(data) {
    setState(data);
    setHasFolder(true);
    setStage("pick");
    refreshProjects();
  }

  function openProjectFromGallery(entry) {
    const afterOpen = (data) => {
      setState(data);
      setHasFolder(true);
      setStage(entry.kind === "sheet" ? "pack" : "animate");
      setView("workflow");
      refreshProjects();
    };
    const open = entry.project_id
      ? postJson("/projects/open", { id: entry.project_id })
      : postJson("/projects/add", {
          path: entry.project_path,
          output_root: entry.project_output_root,
        }).then((added) => postJson("/projects/open", { id: added.id }));
    open.then(afterOpen).catch((error) => showBanner(error.message, true));
  }

  const activeId = entries.find((entry) => entry.is_active)?.id ?? null;
  const Page = PAGES[stage] || ExtractStage;
  const current = state ? state.stages[stage] : null;
  const any = current && (state.stages.pick.count || state.stages.pack.count);

  return html`
    <div class="shell">
      <${Sidebar}
        collapsed=${sidebarCollapsed}
        onToggleCollapse=${toggleSidebar}
        view=${view}
        onView=${setView}
        entries=${entries}
        activeId=${activeId}
        hasFolder=${hasFolder === true}
        stage=${stage}
        onStage=${setStage}
        onOpenEntry=${openEntry}
        onRemoveEntry=${removeEntry}
        onAddProject=${() => {
          setView("workflow");
          setStage("extract");
        }}
      />
      <div class="content">
        <header class="app-bar">
          <div class="row">
            <span class="title"><${IconLayers} size=${18} />sprite-workbench</span>
            ${view === "library"
              ? html`<span class="subtitle">library</span>`
              : hasFolder === true &&
                html`<span class="subtitle" title=${state.input}>${state.input}</span>`}
            <span class="grow"></span>
            <${theme === "dark" ? IconMoon : IconSun} size=${16} />
            <${Switch} label="dark" title="switch between dark and light"
              checked=${theme === "dark"} onChange=${toggleTheme} />
          </div>
        </header>
        <main>
          ${view === "library"
            ? html`<${LibraryPage} onOpenProject=${openProjectFromGallery} />`
            : stage === "extract"
            ? html`<${ExtractStage} onExtracted=${onExtracted} />`
            : hasFolder === null
            ? html`<div class="empty">loading…</div>`
            : hasFolder === false
            ? html`<div class="empty">nothing open — start from the extract tab</div>`
            : any
            ? html`<${Page}
                key=${stage + ":" + current.input}
                stage=${current}
                onSaved=${() => setVersion((v) => v + 1)}
              />`
            : html`<div class="empty">no frames found in ${state.input}</div>`}
        </main>
      </div>
      ${banner}
    </div>
  `;
}

render(html`<${App} />`, document.getElementById("app"));

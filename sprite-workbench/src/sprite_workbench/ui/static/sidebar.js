"use strict";

// The left sidebar: a nav list of collapsible groups. "Workflow" folds out
// the four stage rows, "Projects" folds out the known project folders, and
// "Library" is a plain row that switches the view. Group headers only fold
// and unfold; their children navigate. Expanded, children are indented text
// under the header's label (no icon of their own); collapsed to the 56px
// rail, headers disappear and every child shows its icon instead. Extract
// stage browsing used to live here as a modal; it's now a stage page of its
// own in stages/extract.js, so this file only draws the rail.

import { useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import {
  IconChevronDown,
  IconChevronsLeft,
  IconChevronsRight,
  IconEraser,
  IconFilm,
  IconFolder,
  IconFolderPlus,
  IconImages,
  IconLayers,
  IconLayoutGrid,
  IconLibrary,
  IconPlayCircle,
  IconX,
} from "./icons.js";

const STAGE_TABS = [
  { name: "extract", label: "extract", Icon: IconFilm },
  { name: "pick", label: "pick", Icon: IconImages },
  { name: "process", label: "process", Icon: IconEraser },
  { name: "pack", label: "pack", Icon: IconLayoutGrid },
  { name: "animate", label: "animate", Icon: IconPlayCircle },
];

const GROUP_KEY = "sprite-workbench:nav:";

// Whether a group is unfolded, remembered per group across loads. Same
// shape as app.js's useSidebarCollapsed: storage can be blocked, in which
// case the fold still works for this load.
function useOpenGroup(name) {
  const [open, setOpen] = useState(() => {
    try {
      return localStorage.getItem(GROUP_KEY + name) !== "0";
    } catch (error) {
      return true;
    }
  });
  const toggle = () => {
    setOpen((was) => {
      const next = !was;
      try {
        localStorage.setItem(GROUP_KEY + name, next ? "1" : "0");
      } catch (error) {
        /* storage can be blocked; the fold still applies for this load */
      }
      return next;
    });
  };
  return [open, toggle];
}

// A header row with a chevron, and its children beneath it while open. In
// the collapsed rail the header is gone and the children always show, as
// icons -- the fold state is simply ignored until the rail widens again.
function NavGroup({ Icon, label, open, onToggle, active, collapsed, trailing, children }) {
  return html`<div class="nav-group">
    ${!collapsed &&
    html`<div class=${"nav-row nav-group-head" + (active ? " active" : "")}>
      <button class="nav-group-toggle" title=${(open ? "fold " : "unfold ") + label} onClick=${onToggle}>
        <${Icon} size=${16} />
        <span>${label}</span>
      </button>
      ${trailing}
      <button
        class=${"nav-group-toggle chev" + (open ? " open" : "")}
        title=${(open ? "fold " : "unfold ") + label}
        onClick=${onToggle}
      >
        <${IconChevronDown} size=${16} />
      </button>
    </div>`}
    ${(open || collapsed) && html`<div class="nav-children">${children}</div>`}
  </div>`;
}

export function Sidebar({
  collapsed,
  onToggleCollapse,
  view,
  onView,
  entries,
  activeId,
  hasFolder,
  stage,
  onStage,
  onOpenEntry,
  onRemoveEntry,
  onAddProject,
}) {
  const [workflowOpen, toggleWorkflow] = useOpenGroup("workflow");
  const [projectsOpen, toggleProjects] = useOpenGroup("projects");

  return html`<aside class=${"sidebar" + (collapsed ? " collapsed" : "")}>
    <button
      class="icon-btn collapse-toggle"
      title=${collapsed ? "expand sidebar" : "collapse sidebar"}
      onClick=${onToggleCollapse}
    >
      <${collapsed ? IconChevronsRight : IconChevronsLeft} size=${16} />
    </button>

    <nav class="nav">
      <${NavGroup}
        Icon=${IconLayers}
        label="workflow"
        open=${workflowOpen}
        onToggle=${toggleWorkflow}
        active=${view === "workflow"}
        collapsed=${collapsed}
      >
        ${STAGE_TABS.map(
          ({ name, label, Icon }) => html`<button
            key=${name}
            class=${"nav-row child" + (view === "workflow" && name === stage ? " on" : "")}
            title=${label}
            disabled=${name !== "extract" && !hasFolder}
            onClick=${() => {
              onView("workflow");
              onStage(name);
            }}
          >
            ${collapsed ? html`<${Icon} size=${16} />` : label}
          </button>`
        )}
      <//>

      <${NavGroup}
        Icon=${IconFolder}
        label="projects"
        open=${projectsOpen}
        onToggle=${toggleProjects}
        active=${false}
        collapsed=${collapsed}
        trailing=${html`<button class="icon-btn" title="start a new project" onClick=${onAddProject}>
          <${IconFolderPlus} size=${16} />
        </button>`}
      >
        ${entries.length === 0 && !collapsed &&
        html`<div class="nav-row child nav-empty">no projects yet</div>`}
        ${entries.map(
          (entry) => html`<div
            key=${entry.id}
            class=${"nav-row child project-item" + (entry.id === activeId ? " on" : "")}
          >
            <button
              class="project-open"
              title=${entry.path}
              onClick=${() => onOpenEntry(entry.id)}
            >
              ${collapsed
                ? html`<${IconFolder} size=${16} />`
                : html`<span class="project-label">${entry.label}</span>`}
            </button>
            ${!collapsed &&
            html`<button
              class="icon-btn project-remove"
              title="remove from projects"
              onClick=${() => onRemoveEntry(entry.id)}
            >
              <${IconX} size=${13} />
            </button>`}
          </div>`
        )}
      <//>

      <button
        class=${"nav-row top" + (view === "library" ? " on" : "")}
        title="library"
        onClick=${() => onView("library")}
      >
        <${IconLibrary} size=${16} />
        ${!collapsed && html`<span>library</span>`}
      </button>
    </nav>
  </aside>`;
}

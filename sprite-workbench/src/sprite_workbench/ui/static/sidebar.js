"use strict";

// The left sidebar: one consistent list, top to bottom -- workflow/library
// (which view), then, in workflow, the projects list and the stage tabs.
// Every row shares the same .btn.tab look; there is no separate "switch"
// widget. Extract stage browsing used to live here as a modal; it's now a
// stage page of its own in stages/extract.js, so this file only draws the
// rail.

import { html } from "./html.js";
import {
  IconChevronsLeft,
  IconChevronsRight,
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

const VIEW_TABS = [
  { name: "workflow", label: "workflow", Icon: IconLayers },
  { name: "library", label: "library", Icon: IconLibrary },
];

const STAGE_TABS = [
  { name: "extract", label: "extract", Icon: IconFilm },
  { name: "pick", label: "pick", Icon: IconImages },
  { name: "pack", label: "pack", Icon: IconLayoutGrid },
  { name: "animate", label: "animate", Icon: IconPlayCircle },
];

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
  return html`<aside class=${"sidebar" + (collapsed ? " collapsed" : "")}>
    <button
      class="icon-btn collapse-toggle"
      title=${collapsed ? "expand sidebar" : "collapse sidebar"}
      onClick=${onToggleCollapse}
    >
      <${collapsed ? IconChevronsRight : IconChevronsLeft} size=${16} />
    </button>

    <div class="sidebar-section">
      ${VIEW_TABS.map(
        ({ name, label, Icon }) => html`<button
          key=${name}
          class=${"btn tab " + (name === view ? "tonal on" : "text")}
          title=${label}
          onClick=${() => onView(name)}
        >
          <${Icon} size=${16} />
          ${!collapsed && label}
        </button>`
      )}
    </div>

    ${view === "workflow" &&
    html`<div class="sidebar-section">
        <div class="sidebar-heading tag-label">
          <${IconFolder} size=${14} />
          ${!collapsed && html`<span>projects</span>`}
          <span class="grow"></span>
          <button class="icon-btn" title="start a new project" onClick=${onAddProject}>
            <${IconFolderPlus} size=${16} />
          </button>
        </div>
        <ul class="project-list">
          ${entries.map(
            (entry) => html`<li
              key=${entry.id}
              class=${"project-item" + (entry.id === activeId ? " on" : "")}
            >
              <button
                class="project-open"
                title=${entry.path}
                onClick=${() => onOpenEntry(entry.id)}
              >
                <${IconFolder} size=${16} />
                ${!collapsed && html`<span class="project-label">${entry.label}</span>`}
              </button>
              ${!collapsed &&
              html`<button
                class="icon-btn project-remove"
                title="remove from projects"
                onClick=${() => onRemoveEntry(entry.id)}
              >
                <${IconX} size=${13} />
              </button>`}
            </li>`
          )}
        </ul>
      </div>`}

    ${view === "workflow" &&
    html`<div class="sidebar-section">
        ${STAGE_TABS.map(
          ({ name, label, Icon }) => html`<button
            key=${name}
            class=${"btn tab " + (name === stage ? "tonal on" : "text")}
            title=${label}
            disabled=${name !== "extract" && !hasFolder}
            onClick=${() => onStage(name)}
          >
            <${Icon} size=${16} />
            ${!collapsed && label}
          </button>`
        )}
      </div>`}
  </aside>`;
}

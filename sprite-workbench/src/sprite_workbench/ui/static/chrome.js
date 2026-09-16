"use strict";

// The page's chrome, from spec/new_partial_design.html: a title bar, a
// strip of project tabs with the library beside it, and the horizontal
// stepper that walks a project through the chain. Every piece here is
// presentational -- app.js owns what is open and which step is current.

import { html } from "./html.js";
import { Switch } from "./components.js";
import { IconLibrary, IconPlus, IconX } from "./icons.js";

export const STEPS = [
  { name: "extract", label: "extract" },
  { name: "pick", label: "pick" },
  { name: "process", label: "process" },
  { name: "pack", label: "pack" },
  { name: "animate", label: "animate" },
];

export function TitleBar({ subtitle, theme, onToggleTheme }) {
  return html`<header class="title-bar">
    <span class="app-mark"></span>
    <span class="title">sprite-workbench</span>
    ${subtitle && html`<span class="subtitle" title=${subtitle}>${subtitle}</span>`}
    <span class="grow"></span>
    <${Switch} label="dark" title="switch between dark and light"
      checked=${theme === "dark"} onChange=${onToggleTheme} />
  </header>`;
}

// One tab per project. The tab is a div rather than a button because the
// close control inside it is a button of its own, and buttons don't nest.
function Tab({ tab, on, onSelect, onClose }) {
  return html`<div
    class=${"tab" + (on ? " on" : "")}
    role="tab"
    tabIndex="0"
    title=${tab.path || tab.label}
    onClick=${onSelect}
    onKeyDown=${(event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        onSelect();
      }
    }}
  >
    <span class="dot"></span>
    <span class="label">${tab.label}</span>
    <button
      class="close"
      title=${tab.closeTitle || "close"}
      onClick=${(event) => {
        event.stopPropagation();
        onClose();
      }}
    >
      <${IconX} size=${13} />
    </button>
  </div>`;
}

export function ProjectTabs({ tabs, activeId, onSelect, onClose, onAdd, libraryOn, onLibrary }) {
  return html`<div class="tabs-bar">
    <div class="tabs" role="tablist">
      ${tabs.map(
        (tab) => html`<${Tab}
          key=${tab.id}
          tab=${tab}
          on=${tab.id === activeId}
          onSelect=${() => onSelect(tab.id)}
          onClose=${() => onClose(tab.id)}
        />`
      )}
      <button class="tab-add" title="start a new project" onClick=${onAdd}>
        <${IconPlus} size=${18} />
      </button>
    </div>
    <button class=${"library-btn" + (libraryOn ? " on" : "")} onClick=${onLibrary}>
      <${IconLibrary} size=${15} /> library
    </button>
  </div>`;
}

// The chain as a row of numbered steps. A step that has left evidence on
// disk (frames extracted, picks saved, cutouts saved) shows a check; the
// current one is filled; the rest are numbers. `disabled` is a set of
// step names that cannot be visited yet.
export function Stepper({ active, done, disabled, onStep, trailing }) {
  return html`<div class="stepper">
    ${STEPS.map(
      ({ name, label }, i) => html`<div key=${name} class="step-slot">
        <button
          class=${"step" + (name === active ? " on" : "") + (done.has(name) ? " done" : "")}
          disabled=${disabled.has(name)}
          onClick=${() => onStep(name)}
        >
          <span class="step-dot">${done.has(name) && name !== active ? "✓" : i + 1}</span>
          <span>${label}</span>
        </button>
        ${i < STEPS.length - 1 && html`<span class="step-link"></span>`}
      </div>`
    )}
    <span class="grow"></span>
    ${trailing && html`<span class="step-trailing" title=${trailing}>${trailing}</span>`}
  </div>`;
}

"use strict";

// The rail of places down the window's left edge: projects (with its tabs and steps),
// the library of saved images, and the prompts saved from any project. Only projects
// has tabs, so the places stay apart from them.

import { html } from "../lib/html.js";
import { IconBookmark, IconFolder, IconLibrary } from "../ui/icons.js";

const PLACES = [
  { id: "projects", label: "projects", Icon: IconFolder, title: "your projects, with their steps" },
  { id: "library", label: "library", Icon: IconLibrary, title: "every image, sheet and animation saved from any project" },
  { id: "prompts", label: "prompts", Icon: IconBookmark, title: "prompts and styles saved from any project" },
];

export function PlacesRail({ place, onPlace }) {
  return html`<nav class="places" aria-label="places">
    ${PLACES.map(({ id, label, Icon, title }) => html`<button type="button" key=${id}
      class=${"place place-" + id + (place === id ? " on" : "")} aria-current=${place === id ? "page" : undefined}
      title=${title} onClick=${() => onPlace(id)}>
      <${Icon} size=${20} /><span class="place-label">${label}</span>
    </button>`)}
  </nav>`;
}

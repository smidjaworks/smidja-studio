"use strict";

// The rail of places down the window's left edge, under the project tabs: projects (with
// its steps), the frame sets of every project, the disk they take, the library of saved images, the prompts saved
// from any project, the catalog of what the game needs, and the levels its areas are drawn as. The tabs stay up in every place; choosing one goes back
// to projects.

import { html } from "../lib/html.js";
import { IconBookmark, IconChecklist, IconDisk, IconFilm, IconFolder, IconLevel, IconLibrary } from "../ui/icons.js";

export const PLACES = [
  { id: "projects", label: "projects", Icon: IconFolder, title: "your projects, with their steps" },
  { id: "framesets", label: "frame sets", Icon: IconFilm, title: "the frame sets of every project: sizes, what uses them, remove" },
  { id: "disk", label: "disk", Icon: IconDisk, title: "what each project takes on disk, and what can be made again" },
  { id: "library", label: "library", Icon: IconLibrary, title: "every image, sheet and animation saved from any project" },
  { id: "prompts", label: "prompts", Icon: IconBookmark, title: "prompts and styles saved from any project" },
  { id: "catalog", label: "catalog", Icon: IconChecklist, title: "what the game needs and which of it exists, across every project" },
  { id: "levels", label: "levels", Icon: IconLevel, title: "each area of the catalog as a level: its parallax, who stands where, its markers" },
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

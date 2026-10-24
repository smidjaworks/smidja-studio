"use strict";

// The rail of places down the window's left edge, under the project tabs: generate and compose
// (the open project's steps, one half each), the frame sets of every project, the library of
// saved images, the prompts saved from any project, the catalog of what the game needs, and the
// levels its areas are drawn as; and at its foot, apart from the making places, the game itself:
// its disk, pipelines and footage (canvas 2026-10-24, 2A). The tabs stay up and lit in every
// place; choosing one keeps the place. `badges` puts a count on a place (what waits in compose).

import { html } from "../lib/html.js";
import { IconBookmark, IconChecklist, IconFilm, IconLayers, IconLevel, IconLibrary, IconSliders, IconSparkles } from "../ui/icons.js";

export const PLACES = [
  { id: "generate", label: "generate", Icon: IconSparkles, title: "the open project's prompts, renders and gallery" },
  { id: "compose", label: "compose", Icon: IconLayers, title: "the open project's frame sets: pick, edit, sheet and scene" },
  { id: "framesets", label: "frame sets", Icon: IconFilm, title: "the frame sets of every project: sizes, what uses them, remove" },
  { id: "library", label: "library", Icon: IconLibrary, title: "every image, sheet and animation saved from any project" },
  { id: "prompts", label: "prompts", Icon: IconBookmark, title: "prompts and styles saved from any project" },
  { id: "catalog", label: "catalog", Icon: IconChecklist, title: "what the game needs and which of it exists, across every project" },
  { id: "levels", label: "levels", Icon: IconLevel, title: "each area of the catalog as a level: its parallax, who stands where, its markers" },
  { id: "game", label: "game", Icon: IconSliders, foot: true, title: "the open game: what it takes on disk, its pipelines, the footage it reads" },
];

export function PlacesRail({ place, onPlace, badges = {}, hidden = [] }) {
  return html`<nav class="places" aria-label="places">
    ${PLACES.filter(({ id }) => !hidden.includes(id)).map(({ id, label, Icon, title, foot }) => html`<button type="button" key=${id}
      class=${"place place-" + id + (foot ? " foot" : "") + (place === id ? " on" : "")} aria-current=${place === id ? "page" : undefined}
      title=${badges[id] ? `${title} · ${badges[id].title}` : title} onClick=${() => onPlace(id)}>
      <${Icon} size=${20} /><span class="place-label">${label}</span>
      ${badges[id] && html`<span class="place-badge mono">${badges[id].count > 9 ? "9+" : badges[id].count}</span>`}
    </button>`)}
  </nav>`;
}

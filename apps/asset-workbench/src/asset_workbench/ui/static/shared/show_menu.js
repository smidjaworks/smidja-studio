// @ts-check
"use strict";

// The *show…* menu of a place's tiles (assets canvas 2026-10-31, 7A): an eye and a tick row per
// part (title, seed, kind, date, size, file size, pipeline, tab, kept and star). A change is
// this place's and remembered; *reset to defaults* hands it back to settings › gallery, which
// the last line opens.

import { html } from "../lib/html.js";
import { t, tw } from "../lib/i18n.js";
import { MenuButton } from "../ui/menus.js";
import { IconEye } from "../ui/icons.js";
import { ROWS, useShown } from "../lib/show_parts.js";

export const OPEN_SETTINGS_EVENT = "open-settings";

/** @param {{ place: string }} props */
export function ShowMenu({ place }) {
  const shown = useShown("tiles", place);
  const items = [
    ...ROWS.tiles.map(([id, name]) => ({ id, label: tw(name), check: true, on: shown.on.has(id) })),
    "divider",
    { id: "reset", label: t("reset to defaults"), disabled: !shown.own },
    { id: "settings", label: t("defaults for every place in settings › tiles and viewer…") },
  ];
  const pick = (/** @type {string} */ id) => {
    if (id === "reset") shown.reset();
    else if (id === "settings") window.dispatchEvent(new CustomEvent(OPEN_SETTINGS_EVENT, { detail: "gallery" }));
    else shown.toggle(id);
  };
  return html`<${MenuButton} className="show-menu" label=${html`<${IconEye} size="sm" /> ${t("show…")}`}
    title=${t("what the tiles show here")} items=${/** @type {any} */ (items)} onPick=${pick} />`;
}

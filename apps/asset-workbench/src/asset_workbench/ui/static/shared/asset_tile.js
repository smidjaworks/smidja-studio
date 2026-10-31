// @ts-check
"use strict";

// The tile of one asset: a render in the gallery, an entry in the library. Both are ImageTile's
// card with the same caption, badges and tool row (gallery tiles canvas 2026-10-22: A3 + B1), so
// the two grids look alike at any width; what differs is passed in. The gallery shows the seed
// and the keep toggle; the library hides the seed (a kept picture's seed tells nothing there) and
// shows the day it was kept. Each page keeps its own clicks: the gallery selects on a click, the
// library opens its drawer and selects with the tick.

import { html } from "../lib/html.js";
import { t, tn } from "../lib/i18n.js";
import { dayText, sizeText } from "../lib/format.js";
import { ImageTile } from "./imagetile.js";
import { ItemMenu } from "./item_menu.js";
import { OpenIn } from "./open_in.js";

/**
 * @typedef {{ id: string, seed?: number | null, width?: number, height?: number, count?: number,
 *   label?: string, kind?: string, exists?: boolean, created?: string | number, project?: string,
 *   starred?: boolean, tags?: string[], prompt?: string, file?: string }} Asset
 * @typedef {{ id: string, label: string, onPick: () => void }} MenuItem
 */

// Sheets and animations come out of the build steps and say so in words; a clip or a track
// wears the media badge, as in the gallery.
const BUILT = new Set(["sheet", "animation"]);

/**
 * What a tile says an asset is: its seed (unless `seed` is false), else its size, its frames,
 * its label, its kind.
 * @param {Asset} item
 * @param {{ seed?: boolean }} [options]
 * @returns {string}
 */
export function assetWhat(item, { seed = true } = {}) {
  if (seed && item.seed != null) return t("seed {seed}", { seed: item.seed });
  if (item.width) return sizeText(item.width, item.height);
  if (item.count) return tn(item.count, "{n} frames", "{n} frames");
  return item.label || item.kind || t("from disk");
}

/**
 * Props, beyond ImageTile's card (`at`, `cursor`, `selected`, `kept`, `playSrc`, `onClick`,
 * `onOpen`, `dblOpen`, `onSelect`, `onStar`, `onKeep`):
 *   item, src     the render or library entry and its thumbnail
 *   showSeed      the caption names the seed when there is one (the gallery); false names what it is
 *   showDate      the day it was made, at the caption's end (the library)
 *   focus         its drawer is open
 *   target        what OpenIn opens ({kind, id}), offering the programs that open the item's file;
 *                 not drawn while the file is missing
 *   menu, onRemove  the ⋯ menu's own lines, and its remove…
 *   overlay       the page's own marks on the picture (the gallery's pipeline and busy badges)
 * @param {Record<string, any> & { item: Asset, src: string, showSeed?: boolean, showDate?: boolean,
 *   focus?: boolean, target?: { kind: string, id: string } | null, menu?: MenuItem[],
 *   onRemove?: (() => void) | null, overlay?: any }} props
 */
export function AssetTile({
  item, src, showSeed = true, showDate = false, focus = false, target = null, menu = [], onRemove = null,
  overlay = null, className = "", ...card
}) {
  const missing = item.exists === false;
  const what = assetWhat(item, { seed: showSeed });
  const badge = item.kind && BUILT.has(item.kind)
    ? html`<span class=${"kind-badge kind-" + item.kind}>${item.kind}</span>`
    : undefined;
  return html`<${ImageTile} ...${card} item=${item} src=${src}
    className=${[className, missing && "missing", focus && "focus"].filter(Boolean).join(" ")}
    badge=${badge}
    overlay=${html`${overlay}${missing && html`<span class="missing-tag">${t("file missing")}</span>`}`}
    caption=${html`<span class="name" title=${item.project || undefined}>${what}</span>
      ${showDate && item.created != null && html`<span class="mono tile-date">${dayText(item.created)}</span>`}`}
    tools=${html`${target && !missing && html`<${OpenIn} target=${target} file=${item.file} />`}
      <${ItemMenu} label=${t("more for {name}", { name: what })} items=${menu} onRemove=${onRemove} />`} />`;
}

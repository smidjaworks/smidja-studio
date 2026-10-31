// @ts-check
"use strict";

// The tile of one asset: a render waiting for review, a kept picture, a sheet. ImageTile's card
// with the caption, badges and tool row (gallery tiles canvas 2026-10-22: A3 + B1). Which parts
// it says is the place's choice (assets canvas 2026-10-31, 7A: `parts`, from lib/show_parts.js):
// title, seed, kind, date, size, file size and tab are the caption's words, one after another;
// kept and star are the keep toggle and the star. With every word off it is the bare picture.

import { html } from "../lib/html.js";
import { t, tn } from "../lib/i18n.js";
import { bytesText, dayText, sizeText } from "../lib/format.js";
import { ImageTile } from "./imagetile.js";
import { ItemMenu } from "./item_menu.js";
import { OpenIn } from "./open_in.js";

/**
 * @typedef {{ id: string, seed?: number | null, width?: number, height?: number, count?: number,
 *   label?: string, kind?: string, exists?: boolean, created?: string | number, project?: string,
 *   starred?: boolean, tags?: string[], prompt?: string, file?: string, file_size?: number | null,
 *   tab?: string | null, params?: Record<string, any> | null }} Asset
 * @typedef {{ id: string, label: string, onPick: () => void }} MenuItem
 */

// Sheets and animations come out of the build steps and say so in words; a clip or a track
// wears the media badge.
const BUILT = new Set(["sheet", "animation"]);
// The caption's words, in the order they are said.
const WORDS = ["title", "seed", "kind", "date", "size", "file_size", "tab"];

/**
 * What a tile says an asset is: its seed (unless `seed` is false), else its size, its frames,
 * its label, its kind. Menus and labels name an asset by it.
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
 * One part of the caption, or null when the asset has nothing to say for it.
 * @param {Asset} item
 * @param {string} part
 * @param {(tab: string) => string} tabName
 * @returns {string | null}
 */
function said(item, part, tabName) {
  const p = item.params || {};
  if (part === "title") return item.label || item.prompt || null;
  if (part === "seed") return item.seed != null ? t("seed {seed}", { seed: item.seed }) : null;
  if (part === "kind") return item.kind || t("still");
  if (part === "date") return item.created != null ? dayText(item.created) : null;
  if (part === "size") return sizeText(item.width || p.width, item.height || p.height) || null;
  if (part === "file_size") return item.file_size != null ? bytesText(item.file_size) : null;
  if (part === "tab") return item.tab ? tabName(item.tab) : null;
  return null;
}

/**
 * Props, beyond ImageTile's card (`at`, `cursor`, `selected`, `kept`, `playSrc`, `onClick`,
 * `onOpen`, `dblOpen`, `onSelect`, `onStar`, `onKeep`):
 *   item, src     the asset and its thumbnail
 *   parts         what the place shows (lib/show_parts.js); `marks` draws keep and star
 *   tabName       a generate tab's name by its id, for the `tab` part
 *   focus         its drawer is open
 *   target        what OpenIn opens ({kind, id}); not drawn while the file is missing
 *   menu, onRemove  the ⋯ menu's own lines, and its remove…
 *   overlay       the page's own marks on the picture (the pipeline and busy badges)
 * @param {Record<string, any> & { item: Asset, src: string, parts: Set<string>,
 *   tabName?: (tab: string) => string, focus?: boolean, target?: { kind: string, id: string } | null,
 *   menu?: MenuItem[], onRemove?: (() => void) | null, overlay?: any }} props
 */
export function AssetTile({
  item, src, parts, tabName = (tab) => tab, focus = false, target = null, menu = [], onRemove = null,
  overlay = null, className = "", onStar, onKeep, ...card
}) {
  const missing = item.exists === false;
  const asked = WORDS.filter((part) => parts.has(part));
  const words = /** @type {[string, string][]} */ (asked.map((part) => [part, said(item, part, tabName)])
    .filter(([, text]) => text));
  // Words asked for and none to say (a sheet has no seed): what it is, so the tile is never blank
  // unless every word is off.
  if (asked.length && !words.length) words.push(["what", assetWhat(item, { seed: false })]);
  const marks = parts.has("marks");
  const badge = item.kind && BUILT.has(item.kind)
    ? html`<span class=${"kind-badge kind-" + item.kind}>${item.kind}</span>`
    : undefined;
  return html`<${ImageTile} ...${card} item=${item} src=${src}
    onStar=${marks ? onStar : undefined} onKeep=${marks ? onKeep : undefined}
    className=${[className, missing && "missing", focus && "focus", !words.length && "bare"].filter(Boolean).join(" ")}
    badge=${badge}
    overlay=${html`${overlay}${missing && html`<span class="missing-tag">${t("file missing")}</span>`}`}
    caption=${html`${words.map(([part, text], i) => html`<span key=${part}
      class=${(i === 0 ? "name" : "tile-part") + " tile-" + part + (["seed", "size", "file_size", "date"].includes(part) ? " mono" : "")}
      title=${part === "title" ? text : item.project || undefined}>${text}</span>`)}`}
    tools=${html`${target && !missing && html`<${OpenIn} target=${target} file=${item.file} />`}
      <${ItemMenu} label=${t("more for {name}", { name: assetWhat(item) })} items=${menu} onRemove=${onRemove} />`} />`;
}

"use strict";

// lib/nav.json, the places rail's items, as a module a `.ts` one can import: esbuild's compile
// drops an import's `with { type: "json" }`, which the browser needs to load JSON, so the JSON
// is imported here, in a `.js` module the compile never touches (lib/route.ts reads it).

import NAV from "./nav.json" with { type: "json" };

/**
 * @typedef {object} NavItem
 * @property {string} id
 * @property {string} label
 * @property {string} path
 * @property {string} [icon]
 * @property {string} [heading]
 * @property {string} [half]
 * @property {string} [group]
 * @property {string} [title]
 * @property {string[]} [aliases]
 * @property {string} [feature] the feature it belongs to (settings › features, lib/flags.ts)
 */

/** @type {NavItem[]} */
export const NAV_ITEMS = /** @type {NavItem[]} */ (NAV);

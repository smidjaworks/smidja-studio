// @ts-check
"use strict";

// A section that folds to one line saying what it is set to (`.fold`). The head is the button that
// opens it; its summary turns `--accent-info` when what the section holds is not at its default, so
// a folded section that changes a render is seen without opening it. A pin keeps it open: while
// pinned, the head does not fold it. `useFolds` keeps which are open and pinned as a pref, the
// person's own (global, like edit's docks), so a page comes back laid out as it was left.

import { html } from "../lib/html.js";
import { usePref } from "../lib/prefs.js";
import { t } from "../lib/i18n.js";
import { IconChevronRight, IconPin } from "./icons.js";

/** @typedef {{ open?: boolean, pinned?: boolean }} FoldState */
/** @typedef {Record<string, FoldState>} Folds */

/**
 * @param {{
 *   title: string, summary: string, changed?: boolean, open: boolean, pinned?: boolean,
 *   onOpen: (open: boolean) => void, onPin?: (pinned: boolean) => void,
 *   className?: string, children?: any,
 * }} props
 */
export function FoldSection({ title, summary, changed = false, open, pinned = false, onOpen, onPin, className = "", children }) {
  const shown = open || pinned;
  const cls = "fold" + (shown ? " open" : "") + (pinned ? " pinned" : "") + (className ? " " + className : "");
  return html`<section class=${cls} aria-label=${title}>
    <div class="fold-bar">
      <button type="button" class="fold-head" aria-expanded=${shown}
        title=${pinned ? t("pinned open; unpin it to fold it") : undefined}
        onClick=${() => { if (!pinned) onOpen(!open); }}>
        <span class="fold-chev" aria-hidden="true"><${IconChevronRight} size="sm" /></span>
        <span class="fold-title">${title}</span>${" "}
        <span class=${"fold-sum" + (changed ? " changed" : "")} title=${summary}>${summary}</span>
      </button>
      ${onPin && html`<button type="button" class=${"fold-pin" + (pinned ? " on" : "")} aria-pressed=${pinned}
        aria-label=${pinned ? t("unpin {what}", { what: title }) : t("pin {what} open", { what: title })}
        title=${pinned ? t("unpin {what}", { what: title }) : t("pin {what} open", { what: title })}
        onClick=${() => onPin(!pinned)}><${IconPin} size="sm" filled=${pinned} /></button>`}
    </div>
    ${shown && html`<div class="fold-body">${children}</div>`}
  </section>`;
}

/** @param {unknown} v */
const validFolds = (v) => !!v && typeof v === "object" && !Array.isArray(v);

/**
 * Which folds of a page are open and pinned, remembered under `key` for every project.
 * `fold(id)` answers the props a FoldSection takes for it; `openFold(id)` opens one (a blocker
 * pointing into it).
 * @param {string} key
 */
export function useFolds(key) {
  const [folds, setFolds] = usePref(key, /** @type {Folds} */ ({}), { valid: validFolds, scope: "global" });
  /** @param {string} id @param {FoldState} change */
  const patch = (id, change) => setFolds((/** @type {Folds} */ all) => ({ ...all, [id]: { ...(all[id] || {}), ...change } }));
  /** @param {string} id */
  const fold = (id) => {
    const at = folds[id] || {};
    return {
      open: !!at.open || !!at.pinned,
      pinned: !!at.pinned,
      /** @param {boolean} open */
      onOpen: (open) => patch(id, { open }),
      // A pin opens what it pins; unpinning leaves it open, to fold by hand.
      /** @param {boolean} pinned */
      onPin: (pinned) => patch(id, pinned ? { pinned, open: true } : { pinned }),
    };
  };
  /** @param {string} id */
  const openFold = (id) => patch(id, { open: true });
  return { fold, openFold };
}

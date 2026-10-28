"use strict";

// A side drawer: a panel over the right edge of its page (the catalog's item and cell editors,
// the library's and the frame sets' item drawers, the prompt library on the prompts step), with
// a head (an optional `lead` such as an avatar or a thumbnail, the title, a hint or `meta` lines,
// and close), a scrolling body and a foot of actions. Unlike a Dialog it leaves the page usable
// beside it; Escape closes it, also from a field inside it.
//
// `side="bottom"` makes it a sheet over the foot of its page instead, rising from below (a
// board page, a swatch's colours). A sheet is for the one thing it opened on, so a press on the
// page around it closes it (and still reaches the page); a side drawer follows the tile picked.
//
// `scrim` dims the page under it lightly, as the activity rail does. The dimming takes no clicks:
// a tile under it can still be picked, and the drawer follows. With a scrim it also slides away
// again when closed from itself (Escape, ×), as it came; closed from outside it just goes.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useKeys } from "../lib/keys.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

// label   the accessible name (defaults to the title, when that is text)
// meta    lines under the title, each a hint (or a node)
// titleTip  a tooltip on the title (the full name or path)
// size    "wide" for an editor that needs the room (a board page): min(760px, 100%) instead of 440
// actions controls drawn in the head before close (a board page's view switch)
// side    "right" (the default) or "bottom"
export function Drawer({ title, titleTip, hint, meta = [], lead = null, actions = null, label, onClose, foot, scrim = false, size = "", side = "right", className = "", children }) {
  const [leaving, setLeaving] = useState(false);
  const latest = useRef(onClose);
  latest.current = onClose;
  // As long as style.css's rail-out and sheet-out run.
  const close = () => {
    if (!scrim) { onClose(); return; }
    if (leaving) return;
    setLeaving(true);
    setTimeout(() => latest.current(), 180);
  };
  useKeys((event, key) => key === "escape" && (close(), true), { typing: "escape" });
  // A sheet: a press on its page, outside it, closes it. Its menus and pickers are drawn inside it.
  const aside = useRef(/** @type {HTMLElement | null} */ (null));
  const closer = useRef(close);
  closer.current = close;
  useEffect(() => {
    const page = side === "bottom" ? aside.current?.parentElement : null;
    if (!page) return undefined;
    const away = (/** @type {PointerEvent} */ e) => {
      if (e.button === 0 && !aside.current?.contains(/** @type {Node} */ (e.target))) closer.current();
    };
    page.addEventListener("pointerdown", away, true);
    return () => page.removeEventListener("pointerdown", away, true);
  }, [side]);
  const panel = html`<aside ref=${aside} class=${"cat-drawer" + (size === "wide" ? " wide" : "") + (side === "bottom" ? " bottom" : "") + (leaving ? " leaving" : "") + (className ? " " + className : "")} role="dialog" aria-label=${label || title}>
    <div class="cat-drawer-head">
      ${lead}
      <div class="grow drawer-title"><h2 title=${titleTip}>${title}</h2>${hint && html`<div class="hint">${hint}</div>`}
        ${meta.filter(Boolean).map((line, i) => html`<div class="hint" key=${i}>${line}</div>`)}</div>
      ${actions}
      <button type="button" class="icon-btn" title=${t("close")} aria-label=${t("close")} onClick=${close}><${IconX} size="md" /></button>
    </div>
    <div class="cat-drawer-body">${children}</div>
    ${foot && html`<div class="cat-drawer-foot">${foot}</div>`}
  </aside>`;
  return scrim ? html`<div class=${"drawer-scrim" + (leaving ? " leaving" : "")} aria-hidden="true"></div>${panel}` : panel;
}

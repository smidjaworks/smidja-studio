"use strict";

// A page on the board (board page canvas 2026-10-27, P1 + E1): a long note that reads as a
// document. On the board it is a card (`PageCard`): a head with its title (its first heading), the
// rendered text fading out, a foot of counts; below 45% zoom only its title. It is written in a
// wide drawer over the board's right (`PageEditor`): a title field that rewrites the first heading,
// the text as write, preview or both (remembered), the markdown it takes as hints at the foot. The
// board stays beside the drawer and takes clicks, so a [[link]] in the preview shows the thing it
// names. Escape closes it; the text is written into the board as typed.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Markdown, countsOf, titleOf, withTitle } from "../lib/markdown.js";
import { usePref } from "../lib/prefs.js";
import { Segmented, TextField } from "../ui/components.js";
import { Drawer } from "../ui/drawer.js";
import { EmptySlot } from "../ui/empty.js";
import { IconPage } from "../ui/icons.js";
import { t, tn } from "../lib/i18n.js";

const VIEWS = ["write", "preview", "split"];

// What is drawn in a page's frame on the board. `mdOpts` ticks to-dos and follows [[links]].
export function PageCard({ item, zoom, mdOpts }) {
  const title = titleOf(item.text) || t("untitled page");
  if (zoom < 0.45) return html`<div class="bd-page-small"><span>${title}</span></div>`;
  const n = countsOf(item.text);
  return html`<div class="bd-page">
    <div class="bd-page-head">
      <${IconPage} size="sm" /><span class="bd-page-title">${title}</span><span class="hint">${t("page")}</span>
      <span class="grow"></span><span class="hint mono">${tn(n.words, "{n} word", "{n} words")}</span>
    </div>
    ${item.text.trim()
      ? html`<div class="bd-page-excerpt"><${Markdown} text=${item.text} opts=${mdOpts} /></div>`
      : html`<${EmptySlot} className="bd-page-empty" icon=${IconPage}>${t("nothing written yet")}
          <small>${t("double-click to write; the first # heading names it")}</small><//>`}
    <div class="bd-page-foot">
      ${n.todos > 0 && html`<span class="mono">${t("{done} / {all} to-dos", { done: n.done, all: n.todos })}</span>`}
      ${n.links > 0 && html`<span class="mono">${tn(n.links, "{n} link", "{n} links")}</span>`}
      <span class="grow"></span><span>${t("double-click to open")}</span>
    </div>
  </div>`;
}

// The drawer a page is written in. `onText(text)` hears every keystroke; `onClose()` Escape and close.
export function PageEditor({ item, mdOpts, onText, onClose }) {
  const [view, setView] = usePref("board.page.view", "split", { valid: (v) => VIEWS.includes(v), scope: "global" });
  const area = useRef(null);
  useEffect(() => { area.current?.focus(); }, []);
  const title = titleOf(item.text);
  const n = countsOf(item.text);
  const titleField = html`<${TextField} bare className="bd-page-name" ariaLabel=${t("the page's title")} value=${title}
    placeholder=${t("untitled page")} maxLength=${80} onInput=${(e) => onText(withTitle(item.text, e.currentTarget.value))}
    onEnter=${() => area.current?.focus()} />`;
  const foot = html`<span class="bd-page-keys hint">
      <kbd>**bold**</kbd><kbd># title</kbd><kbd>- [ ] to-do</kbd><span><kbd>[[thing]]</kbd> ${t("a thing on the board")}</span>
      <span><kbd>\`#f08a4b\`</kbd> ${t("a colour")}</span></span>
    <span class="grow"></span>
    <button type="button" class="btn text" onClick=${onClose}>${t("close")}</button>`;
  return html`<${Drawer} size="wide" scrim className="bd-page-drawer" label=${title || t("untitled page")}
    lead=${html`<${IconPage} size="lg" />`} title=${titleField}
    hint=${`${t("page")} · ${tn(n.words, "{n} word", "{n} words")}`} onClose=${onClose} foot=${foot}>
    <div class="bd-page-views">
      <${Segmented} label=${t("how the page is shown")} value=${view}
        options=${[["write", t("write")], ["preview", t("preview")], ["split", t("side by side")]]} onChange=${setView} />
      <span class="grow"></span>
      <span class="hint"><kbd>esc</kbd> ${t("closes; written as you type")}</span>
    </div>
    <div class=${"bd-page-edit " + view}>
      ${view !== "preview" && html`<textarea ref=${area} class="bd-page-text" value=${item.text} spellcheck="false"
        aria-label=${t("the page, in markdown")} placeholder=${t("Write the page in markdown. The first # heading names it.")}
        onInput=${(e) => onText(e.currentTarget.value)}></textarea>`}
      ${view !== "write" && html`<div class="bd-page-preview">
        ${item.text.trim() ? html`<${Markdown} text=${item.text} opts=${mdOpts} />` : html`<span class="hint">${t("nothing written yet")}</span>`}
      </div>`}
    </div>
  <//>`;
}

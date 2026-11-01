// @ts-check
"use strict";

// Review (assets canvas 2026-10-31, U2): what waits for review, one picture at a time. The
// picture fills the stage with its details beside it and a strip of the whole queue at its foot
// (kept, dropped, the one now, what is still to do). Keep, drop, star and skip are a key each
// (the `review` scope, rebound in settings › keys); Esc goes back to the assets. *side by side*
// shows the next one beside the one decided on, for telling two takes apart.
//
// The queue is read once as the stage opens (the search shown, on what waits for review), so a
// decision never moves the picture under the pointer; the assets read again on the way out.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { usePref } from "../lib/prefs.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { isTyping } from "../lib/keys.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Segmented } from "../ui/toggles.js";
import { KeyHints } from "../ui/key_hints.js";
import { Facts } from "../ui/facts.js";
import { Loading, EmptyState } from "../ui/empty.js";
import { IconCheck, IconGrid } from "../ui/icons.js";
import { Media } from "../shared/media.js";
import { Thumb } from "../shared/thumb.js";
import { runLabel } from "../shared/gallery_scope.js";
import { StarButton } from "../shared/star_button.js";

defineKeys("review", {
  keep: { keys: ["k"], label: w("keep") },
  drop: { keys: ["x"], label: w("drop") },
  star: { keys: ["s"], label: w("star") },
  skip: { keys: ["arrowright"], label: w("skip") },
  back: { keys: ["arrowleft"], label: w("back") },
  close: { keys: ["escape"], label: w("back to the assets"), fixed: true },
});

const MODES = [["one", w("one")], ["two", w("side by side")]];
// What the strip says of each cell.
const SAID = { kept: w("kept"), dropped: w("dropped"), skipped: w("skipped") };
const LIMIT = 1000;

/** @param {{ id: string, kept?: boolean } & Record<string, any>} item */
const factsOf = (item) => [
  [t("seed"), item.seed ?? null, { mono: true }],
  [t("size"), item.width && item.height ? `${item.width} × ${item.height}` : null, { mono: true }],
  [t("pipeline"), (item.params && item.params.workflow) || null, { wide: true }],
  [t("run"), item.run ? runLabel(item.run) : null],
  [t("project"), item.project || null],
  [t("tags"), (item.tags || []).length ? item.tags.join(", ") : null, { wide: true }],
];

/**
 * @param {{
 *   query: string,
 *   sort: string,
 *   srcOf: (item: any) => string,
 *   onState: (item: any, next: string) => Promise<boolean>,
 *   onStar: (item: any) => Promise<any> | void,
 *   onClose: () => void,
 *   onError: (e: any) => void,
 * }} props
 */
export function ReviewStage({ query, sort, srcOf, onState, onStar, onClose, onError }) {
  const [queue, setQueue] = useState(/** @type {any[] | null} */ (null));
  const [at, setAt] = useState(0);
  // What was decided here, by id: "kept", "dropped" or "skipped".
  const [said, setSaid] = useState(/** @type {Record<string, string>} */ ({}));
  // The decisions still on their way to the server: leaving waits for them, so the assets read
  // again afterwards show them.
  const pending = useRef(/** @type {Set<Promise<any>>} */ (new Set()));
  const leave = () => { Promise.allSettled([...pending.current]).then(() => onClose()); };
  const [mode, setMode] = usePref("review.mode", "one", { valid: (m) => MODES.some(([id]) => id === m) });

  useEffect(() => {
    api.assets.search(query, { sort, limit: LIMIT })
      .then((d) => setQueue(d.entries))
      .catch((e) => { onError(e); setQueue([]); });
  }, []);

  const items = queue || [];
  const item = items[at] || null;
  const next = items[at + 1] || null;
  const done = queue !== null && at >= items.length;
  // The next one with nothing said about it, after `from`; the end when there is none.
  const ahead = (from, saidNow) => {
    for (let i = from + 1; i < items.length; i++) if (!saidNow[items[i].id]) return i;
    return items.length;
  };
  const decide = (state) => {
    if (!item) return;
    const target = item;
    const now = { ...said, [target.id]: state };
    setSaid(now);
    setAt(ahead(at, now));
    if (state === "skipped") return;
    const sent = onState(target, state === "kept" ? "kept" : "dropped").then((ok) => {
      if (!ok) setSaid((s) => { const rest = { ...s }; delete rest[target.id]; return rest; });
    });
    pending.current.add(sent);
    sent.finally(() => pending.current.delete(sent));
  };
  const star = () => {
    if (!item) return;
    const target = item;
    setQueue((q) => (q || []).map((i) => (i.id === target.id ? { ...i, starred: !i.starred } : i)));
    const sent = Promise.resolve(onStar(target));
    pending.current.add(sent);
    sent.finally(() => pending.current.delete(sent));
  };
  const back = () => setAt((i) => Math.max(0, i - 1));

  const own = handle("review", {
    keep: () => decide("kept"),
    drop: () => decide("dropped"),
    star: () => star(),
    skip: () => decide("skipped"),
    back: () => back(),
  });
  const onKey = (event, key) => {
    if (key === "escape" || isTyping(event)) return false;
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    return own(event, key);
  };

  const counts = Object.values(said).reduce((c, s) => ({ ...c, [s]: (c[s] || 0) + 1 }), /** @type {Record<string, number>} */ ({}));
  const title = queue === null ? t("review")
    : done ? t("review · done") : t("review · {n} of {total}", { n: at + 1, total: items.length });
  const picture = (shown, lead) => html`<figure class=${"review-pic" + (lead ? " lead" : " next")} key=${shown.id}>
    <${Media} item=${shown} src=${srcOf(shown)} className="review-img" />
    ${!lead && html`<figcaption class="hint">${t("next")}</figcaption>`}
  </figure>`;

  return html`<${Dialog} label=${t("review")} className="review-shell" scrimClass="review-scrim" onClose=${leave} onKey=${onKey}>
    <${DialogHeader} title=${title} onClose=${leave}>
      <span class="grow"></span>
      <${Segmented} label=${t("show")} value=${mode} onChange=${setMode} options=${MODES.map(([id, label]) => [id, tw(label)])} />
    <//>
    ${queue === null
      ? html`<${Loading}>${t("reading what waits for review…")}<//>`
      : items.length === 0
      ? html`<${EmptyState} icon=${IconGrid} title=${t("nothing waits for review")}>${t("What generate renders waits here until it is kept or dropped.")}<//>`
      : html`<div class="review-body">
          <div class=${"review-stage" + (mode === "two" && next && !done ? " two" : "")}>
            ${done
              ? html`<div class="review-done">
                  <p>${t("kept {kept} · dropped {dropped} · skipped {skipped}", { kept: counts.kept || 0, dropped: counts.dropped || 0, skipped: counts.skipped || 0 })}</p>
                  <div class="review-done-actions">
                    <button type="button" class="btn tonal" onClick=${back}>${t("← back")}</button>
                    <button type="button" class="btn filled" onClick=${leave}>${t("back to the assets")}</button>
                  </div>
                </div>`
              : html`${picture(item, true)}${mode === "two" && next && picture(next, false)}`}
          </div>
          ${item && html`<aside class="review-side" aria-label=${t("details")}>
            <p class="review-prompt">${item.prompt || item.label || t("no prompt")}</p>
            <${Facts} columns=${2} items=${factsOf(item)} label=${t("details")} />
            <div class="review-actions">
              <button type="button" class="btn tonal" onClick=${() => decide("dropped")}>${t("drop")}</button>
              <${StarButton} on=${!!item.starred} label=${t("this render")} onClick=${star} />
              <button type="button" class="btn text" onClick=${() => decide("skipped")}>${t("skip")}</button>
              <button type="button" class="btn filled" onClick=${() => decide("kept")}>
                <${IconCheck} size="sm" /> ${t("keep")}</button>
            </div>
          </aside>`}
        </div>
        <ol class="review-strip" aria-label=${t("the queue")}>
          ${items.map((one, i) => html`<li key=${one.id}
              class=${"review-cell " + (i === at ? "now" : said[one.id] || "todo")}
              title=${said[one.id] ? tw(SAID[said[one.id]]) : i === at ? t("now") : t("to do")}>
            <button type="button" class="icon-btn" aria-label=${t("go to {n}", { n: i + 1 })} aria-current=${i === at ? "true" : undefined}
              onClick=${() => setAt(i)}><${Thumb} src=${api.library.thumbUrl(one.id, 96)} /></button>
          </li>`)}
        </ol>
        <p class="review-tally hint">${tn(items.length - Object.keys(said).length, "{n} still to do", "{n} still to do")}</p>`}
    <${KeyHints} className="review-keys" scope="review" />
  <//>`;
}

"use strict";

// Choosing a folder or a file on disk, everywhere one is asked for (UI consistency canvas
// 2026-10-26, board 2 A): the path to type or paste (Enter goes there), browse… to open the list
// under it, whose first row goes up one folder. The open dialog and the sources pick a folder,
// the pipelines a workflow, the frame import a folder of images or a video, the exports a folder
// to write into; `pick` says which, and the server lists only what fits (/browse). What is done
// with the choice is the caller's own button, in its dialog's foot.

import { useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowUp, IconFolder } from "../ui/icons.js";
import { TextField } from "../ui/fields.js";

// The folder being shown and how to move. Only the newest listing counts: an older one landing
// late would put the path back, and typing counts as newer, so a listing in flight never wipes
// what was typed. `browse()` with no path starts where the server says (the project, or home).
// `bound` ({ value, onChange }) keeps the path in the caller's own state instead (an export's
// remembered folder), so typing, browsing and going up all land there.
/**
 * @param {string} pick
 * @param {{ value: string, onChange: (path: string) => void } | null} [bound]
 */
export function useFolder(pick, bound = null) {
  const showBanner = useBanner();
  const [own, setOwn] = useState("");
  const path = bound ? bound.value : own;
  const setPathState = bound ? bound.onChange : setOwn;
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);
  const latest = useRef(0);
  const listed = useRef(false);
  const browse = (target) => {
    const mine = ++latest.current;
    return api
      .browse(target || undefined, pick)
      .then((payload) => {
        if (mine !== latest.current) return;
        listed.current = true;
        setPathState(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((error) => showBanner.error(error));
  };
  const setPath = (text) => {
    latest.current += 1;
    setPathState(text);
  };
  return { path, setPath, parent, entries, browse, started: () => latest.current > 0, listed: () => listed.current };
}

// `folder` is useFolder's. `label` names the field, `hint` says what the folder is for, `className`
// goes on the list; `name` names the path's input where the caller draws the caption (a settings
// row). The list
// starts shut (`open` starts it open, where choosing is the dialog's whole job) and is read the
// first time it opens. A folder row goes in; a file row calls `onFile(path)`, and the one
// `chosen` is marked. `fileIcon` draws beside a file, `badge(entry)` after its name, `empty` is
// said when there is nothing to list.
/**
 * @param {{
 *   folder: ReturnType<typeof useFolder>,
 *   label?: string | null,
 *   name?: string | null,
 *   hint?: Children,
 *   open?: boolean,
 *   onFile?: ((path: string) => void) | null,
 *   chosen?: string | null,
 *   fileIcon?: any,
 *   badge?: ((entry: any) => Children) | null,
 *   empty?: Children,
 *   className?: string,
 * }} props
 */
export function FolderField({
  folder, label = null, name = null, hint = null, open: startOpen = false, onFile = null, chosen = null,
  fileIcon: FileIcon = null, badge = null, empty = t("no subfolders here"), className = "",
}) {
  const { path, setPath, parent, entries, browse } = folder;
  const [open, setOpen] = useState(startOpen);
  const toggle = () => {
    if (!open && !folder.listed()) browse(path || undefined);
    setOpen(!open);
  };
  const go = (target) => { browse(target); setOpen(true); };

  const bar = html`<div class="browse-bar">
    <${TextField} bare label=${label || name || t("path")} title=${t("type or paste a path, then press Enter")}
      value=${path} placeholder=${t("paste a path, or browse")}
      onInput=${(e) => setPath(e.currentTarget.value)} onEnter=${(e) => go(e.currentTarget.value)} />
    <button type="button" class="btn tonal" aria-expanded=${open} onClick=${toggle}>${t("browse…")}</button>
  </div>`;

  return html`<div class="folder-field">
    ${label ? html`<label class="field"><span>${label}</span>${bar}</label>` : bar}
    ${open && html`<ul class=${"browse-list" + (className ? " " + className : "")}>
      <li class="browse-up"><button type="button" class="browse-row" title=${t("up one folder")} disabled=${parent == null} onClick=${() => browse(parent)}>
        <${IconArrowUp} size="md" /> ${t("up")}</button></li>
      ${entries.map((entry) => {
        const dir = entry.kind !== "file";
        return html`<li key=${entry.path} class=${!dir && chosen === entry.path ? "on" : ""}>
          <button type="button" class="browse-row" onClick=${() => (dir ? browse(entry.path) : onFile && onFile(entry.path))}>
            ${dir ? html`<${IconFolder} size="md" />` : FileIcon && html`<${FileIcon} size="md" />`} ${entry.name}
            ${badge && badge(entry)}
          </button>
        </li>`;
      })}
      ${entries.length === 0 && folder.listed() && html`<li class="browse-none hint">${empty}</li>`}
    </ul>`}
    ${hint && html`<span class="hint">${hint}</span>`}
  </div>`;
}

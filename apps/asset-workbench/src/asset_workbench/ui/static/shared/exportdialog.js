"use strict";

// "Export": where a chosen set of images goes. A zip to download, a copy into a
// folder on this computer, a contact sheet (when the caller can make one), or on to
// the build half. It
// chooses and reports; the caller does the work and says what happened.

import { OptionCards } from "../ui/options.js";
import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowUp, IconFolder } from "../ui/icons.js";
import { NumberField, Segmented, TextField } from "../ui/components.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { useAction } from "../ui/action.js";
import { plural } from "../lib/format.js";

const WAYS = [
  { id: "zip", title: "Download a zip", body: "The images and a manifest.json with prompt, seed, star and tags." },
  { id: "folder", title: "Copy to a folder", body: "The same files and manifest, written to a folder on this computer." },
  { id: "contact", title: "Contact sheet (PNG)", body: "One image with them in a grid, each with its prompt and seed under it." },
  { id: "build", title: "Send to the build half", body: "Makes a frame set and opens pick, like “build sprites”." },
];

const CAPTIONS = [["prompt", "prompt + seed"], ["seed", "seed only"], ["none", "nothing"]];

// The contact sheet's settings: how many across, how big a tile, what goes underneath.
function ContactFields({ knobs, onChange }) {
  return html`<div class="exp-contact">
    <${NumberField} label="columns" min="1" max="12" value=${knobs.columns}
      onInput=${(e) => onChange({ ...knobs, columns: e.currentTarget.value })} />
    <${NumberField} label="tile" unit="px" min="64" max="1024" step="32" value=${knobs.tile}
      onInput=${(e) => onChange({ ...knobs, tile: e.currentTarget.value })} />
    <div class="exp-caption"><span class="hint">under each</span>
      <${Segmented} label="under each" value=${knobs.caption} options=${CAPTIONS}
        onChange=${(id) => onChange({ ...knobs, caption: id })} /></div>
    <span class="hint">Drawn by the contact-sheet tool. Clips and tracks are left out; the manifest
      (prompt, seed, star, tags of each) rides inside the PNG.</span>
  </div>`;
}

// What to do with a file changed in a game's folder since the workbench wrote it, for a Segmented:
// `whose` names the copy kept ("Godot's", "the game's"). The level and the game export ask the same.
export const conflictChoices = (whose) => [["keep", `keep ${whose}`], ["replace", "replace"]];

// A folder chooser inside the dialog: the path to type, and a list to walk.
// `label` and `hint` say what the folder is for; the defaults are the image export's.
export function FolderField({
  value, onChange, label = "folder",
  hint = "A folder that does not exist is made. A file already there keeps its name and the new one gets a number, so exporting twice loses nothing.",
}) {
  const showBanner = useBanner();
  const [open, setOpen] = useState(false);
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);

  const browse = (target) =>
    api.browse(target || undefined, "folder")
      .then((payload) => {
        onChange(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((e) => showBanner(e, true));

  return html`<div class="exp-folder">
    <label class="field"><span>${label}</span>
      <div class="browse-bar">
        <${TextField} bare value=${value} placeholder="paste a path, or browse"
          onInput=${(e) => onChange(e.currentTarget.value)} />
        <button type="button" class="btn tonal" aria-expanded=${open}
          onClick=${() => { if (!open) browse(value || undefined); setOpen(!open); }}>browse…</button>
      </div></label>
    ${open && html`<div class="exp-browse">
      <button type="button" class="btn text small" disabled=${parent == null} onClick=${() => browse(parent)}>
        <${IconArrowUp} size=${13} /> up</button>
      <ul class="browse-list">
        ${entries.map((entry) => html`<li key=${entry.path}><button type="button" onClick=${() => browse(entry.path)}>
          <${IconFolder} size=${14} /> ${entry.name}</button></li>`)}
      </ul>
      ${entries.length === 0 && html`<p class="hint">no subfolders here</p>`}
    </div>`}
    <span class="hint">${hint}</span>
  </div>`;
}

export function ExportDialog({ count, onClose, onZip, onFolder, onBuild, onContact }) {
  const [chosenWay, setWay] = usePref("export.way", "zip", { valid: (w) => WAYS.some(({ id }) => id === w) });
  const [folder, setFolder] = useState("");
  const { busy, run } = useAction();
  const [contact, setContact] = usePref("export.contact", { columns: 4, tile: 256, caption: "prompt" },
    { valid: (c) => c && typeof c === "object" && "columns" in c && "tile" in c && "caption" in c });
  const ways = WAYS.filter((w) => (w.id !== "build" || onBuild) && (w.id !== "contact" || onContact));
  // A way remembered from where it was offered may not be offered here.
  const way = ways.some((w) => w.id === chosenWay) ? chosenWay : "zip";
  const contactOk = Number(contact.columns) >= 1 && Number(contact.columns) <= 12
    && Number(contact.tile) >= 64 && Number(contact.tile) <= 1024;

  // Each way closes the dialog itself on success (or the caller does, for build);
  // on failure it stays open with the banner, so the folder typed is not lost.
  const go = () =>
    run(() => (way === "zip" ? onZip() : way === "folder" ? onFolder(folder)
      : way === "contact" ? onContact({ ...contact, columns: Number(contact.columns), tile: Number(contact.tile) })
      : onBuild()), { onDone: (ok) => ok !== false && onClose() });

  return html`<${Dialog} size="medium" label=${`export ${count} images`} locked=${busy} onClose=${onClose}>
      <${DialogHeader} title=${`export ${plural(count, "image")}`} disabled=${busy} onClose=${onClose} />
      <div class="dialog-body exp-body">
        <${OptionCards} label="how to export" options=${ways} value=${way} onChange=${setWay} />
        ${way === "folder" && html`<${FolderField} value=${folder} onChange=${setFolder} />`}
        ${way === "contact" && html`<${ContactFields} knobs=${contact} onChange=${setContact} />`}
      </div>
      <div class="dialog-footer">
        <button class="btn text" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${busy || (way === "folder" && !folder.trim()) || (way === "contact" && !contactOk)}
          onClick=${go}>
          ${way === "zip" ? "download zip" : way === "folder" ? "copy to folder"
            : way === "contact" ? "download contact sheet" : "build sprites →"}</button>
      </div>
  </${Dialog}>`;
}

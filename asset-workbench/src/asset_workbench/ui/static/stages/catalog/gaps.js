"use strict";

// What is still to do, the ones that block you first: every slot, background and asset that is not
// approved, must before nice, missing before planned. Slots of one animation that share a status
// fold into one line ("left, right"). The same list is what the hand-off for an artist is made from.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { SelectBox } from "../../ui/components.js";
import { IconX } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { PRIORITIES, STATUSES, StatusTag, directionLabel } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";

// The scopes the list and the export both offer: the whole project, one character, one area, the assets.
export function scopeOptions(data) {
  return [
    { value: "project", label: "whole project" },
    ...data.characters.map((c) => ({ value: `character:${c.id}`, label: c.name, detail: "character" })),
    ...data.areas.map((a) => ({ value: `area:${a.id}`, label: a.name, detail: "area" })),
    ...(data.assets.length ? [{ value: "assets", label: "assets" }] : []),
  ];
}

// Items of one owner and animation that share a status, priority and note become one line.
export function fold(items, directionsOf) {
  const lines = new Map();
  for (const item of items) {
    const key = [item.kind, item.owner_id, item.what, item.status, item.priority, item.notes].join("|");
    const line = lines.get(key) || { ...item, directions: [] };
    if (item.direction) line.directions.push(item.direction);
    lines.set(key, line);
  }
  return [...lines.values()].map((line) => {
    const every = directionsOf.get(line.owner_id);
    line.directionText = line.directions.length === 0 ? "-"
      : every > 1 && line.directions.length === every ? `all ${every}`
      : line.directions.map(directionLabel).join(", ");
    return line;
  });
}

export function GapsTab({ data, open }) {
  const showBanner = useBanner();
  const [scope, setScope] = useState("project");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState([]);
  const [listing, setListing] = useState(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    api.catalog.gaps({ scope, priority: priority || undefined, status }).then(setListing).catch((e) => showBanner(e, true));
  }, [scope, priority, status.join(), data]);

  const toggleStatus = (id) => setStatus((now) => (now.includes(id) ? now.filter((s) => s !== id) : [...now, id]));
  const directionsOf = new Map(data.characters.map((c) => [c.id, c.directions]));
  const lines = listing ? fold(listing.items, directionsOf) : [];

  const edit = (line) => {
    if (line.kind === "slot") open({ kind: "cell", ownerId: line.owner_id, typeId: line.anim_type_id });
    else if (line.kind === "asset_animation") open({ kind: "assetAnim", ownerId: line.owner_id, typeId: line.anim_type_id });
    else if (line.kind === "background") open({ kind: "background", id: line.background_id });
    else open({ kind: "asset", id: line.asset_id });
  };

  return html`<div class="cat-page">
    <div class="cat-head">
      <h2>Gaps</h2>
      <span class="hint">everything not approved, what blocks you first</span>
      <span class="grow"></span>
      <button type="button" class="btn filled" onClick=${() => setExporting(true)}>export hand-off</button>
    </div>
    <div class="cat-filters">
      <div class="cat-scope"><${SelectBox} label="scope" value=${scope} options=${scopeOptions(data)}
        onChange=${(e) => setScope(e.currentTarget.value)} /></div>
      <div class="fseg" role="group" aria-label="priority">
        <button type="button" class=${priority === "" ? "on" : ""} aria-pressed=${priority === ""} onClick=${() => setPriority("")}>all</button>
        ${PRIORITIES.map((p) => html`<button type="button" key=${p.id} class=${priority === p.id ? "on" : ""}
          aria-pressed=${priority === p.id} onClick=${() => setPriority(p.id)}>${p.label}</button>`)}
      </div>
      ${STATUSES.filter((s) => s.id !== "approved").map((s) => html`<button type="button" key=${s.id}
        class=${"fchip" + (status.includes(s.id) ? " on" : "")} aria-pressed=${status.includes(s.id)}
        onClick=${() => toggleStatus(s.id)}>${s.label}</button>`)}
      <span class="grow"></span>
      ${listing && html`<span class="hint">${listing.total} item${listing.total === 1 ? "" : "s"} · ${listing.must} must</span>`}
    </div>
    ${listing === null ? html`<p class="hint">reading…</p>`
      : lines.length === 0
      ? html`<div class="cat-empty"><h2>${data.characters.length + data.backgrounds.length + data.assets.length === 0 ? "Nothing to track yet" : "Nothing is missing"}</h2>
          <p class="hint">${data.characters.length + data.backgrounds.length + data.assets.length === 0
            ? "Add characters, backgrounds or assets and what they need shows up here."
            : "Everything in this scope is approved."}</p></div>`
      : html`<div class="cat-matrix-wrap"><table class="cat-table">
          <thead><tr><th>character, area or asset</th><th>what</th><th>direction</th><th>status</th><th>priority</th><th>notes</th></tr></thead>
          <tbody>${lines.map((line, i) => html`<tr key=${i} class="cat-click" tabindex="0" onClick=${() => edit(line)}
            onKeyDown=${(e) => { if (e.key === "Enter") edit(line); }}>
            <td><b>${line.owner}</b> <span class="hint">${line.detail}</span></td>
            <td>${line.what}</td><td>${line.directionText}</td>
            <td><${StatusTag} status=${line.status} /></td>
            <td><span class=${"pri " + line.priority}>${line.priority}</span></td>
            <td class="hint">${line.notes}</td>
          </tr>`)}</tbody>
        </table></div>`}
    ${exporting && html`<${ExportCatalog} data=${data} scope=${scope} onClose=${() => setExporting(false)} />`}
  </div>`;
}

function Choice({ label, value, options, onChange }) {
  return html`<div class="knob cat-field"><span class="knob-label">${label}</span>
    <div class="fseg" role="group" aria-label=${label}>
      ${options.map(([id, text]) => html`<button type="button" key=${id} class=${value === id ? "on" : ""}
        aria-pressed=${value === id} onClick=${() => onChange(id)}>${text}</button>`)}
    </div></div>`;
}

// The hand-off for an artist, with a preview of the file before it is downloaded.
export function ExportCatalog({ data, scope: start = "project", onClose }) {
  const showBanner = useBanner();
  const [format, setFormat] = useState("md");
  const [group, setGroup] = useState("character");
  const [include, setInclude] = useState("gaps");
  const [scope, setScope] = useState(start);
  const [preview, setPreview] = useState(null);
  const params = { format, group, include, scope };

  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  useEffect(() => {
    let current = true;
    setPreview(null);
    api.catalog.exportFile(params).then((blob) => blob.text()).then((text) => current && setPreview(text))
      .catch((e) => { if (current) { setPreview(""); showBanner(e, true); } });
    return () => { current = false; };
  }, [format, group, include, scope]);

  const download = () =>
    api.catalog.exportFile(params).then((blob) => { saveBlob(blob, `hand-off.${format}`); onClose(); })
      .catch((e) => showBanner(e, true));
  const copy = () =>
    navigator.clipboard.writeText(preview || "").then(() => showBanner("copied")).catch(() => showBanner("could not copy", true));

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog wide" role="dialog" aria-label="export hand-off">
      <div class="dialog-header"><span>export hand-off for the artist</span>
        <button type="button" class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button></div>
      <div class="dialog-body cat-export">
        <div class="cat-grid2">
          <${Choice} label="format" value=${format} options=${[["md", "Markdown"], ["csv", "CSV"]]} onChange=${setFormat} />
          <${Choice} label="group by" value=${group} options=${[["character", "character"], ["area", "area"], ["none", "none"]]} onChange=${setGroup} />
          <${Choice} label="include" value=${include} options=${[["gaps", "gaps only"], ["all", "everything"]]} onChange=${setInclude} />
          <div class="knob cat-field"><span class="knob-label">scope</span>
            <${SelectBox} label="export scope" value=${scope} options=${scopeOptions(data)} onChange=${(e) => setScope(e.currentTarget.value)} /></div>
        </div>
        <div class="knob cat-field"><span class="knob-label">preview</span>
          <pre class="cat-preview" aria-label="preview">${preview === null ? "reading…" : preview}</pre></div>
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn tonal" disabled=${!preview} onClick=${copy}>copy</button>
        <button type="button" class="btn filled" onClick=${download}>download .${format}</button>
      </div>
    </div>
  </div>`;
}

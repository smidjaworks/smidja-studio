"use strict";

// What is still to do, the ones that block you first: every slot, background and asset that is not
// approved, grouped by who it is for. A group's header says how much is left and carries a ring; its
// lines keep the same columns in every group, with directions in compass order. Slots of one animation
// that share a status fold into one line ("left, right", or "all 8"). The same list is what the hand-off
// for an artist is made from.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { SelectBox } from "../../ui/components.js";
import { IconChevronDown, IconX } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { Avatar, PRIORITIES, Ring, STATUSES, StatusTag, directionLabel } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";

// The scopes the list and the export both offer: the whole catalog, one character, one area, the assets.
export function scopeOptions(data) {
  return [
    { value: "project", label: "whole catalog" },
    ...data.characters.map((c) => ({ value: `character:${c.id}`, label: c.name, detail: "character" })),
    ...data.areas.map((a) => ({ value: `area:${a.id}`, label: a.name, detail: "area" })),
    ...(data.assets.length ? [{ value: "assets", label: "assets" }] : []),
  ];
}

// Items of one owner and animation that share a status, priority and note become one line. The server
// sends them in compass order, and this keeps it.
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

// Lines of one owner together, in the order the server listed the owners.
function grouped(lines) {
  const groups = new Map();
  for (const line of lines) {
    const key = line.kind === "background" ? "area:" + line.owner_id : line.kind.startsWith("asset") ? "assets" : "character:" + line.owner_id;
    if (!groups.has(key)) {
      groups.set(key, { key, owner_id: line.owner_id, name: line.kind.startsWith("asset") ? "Assets" : line.owner, detail: line.kind.startsWith("asset") ? "" : line.detail, kind: line.kind, lines: [] });
    }
    groups.get(key).lines.push(line);
  }
  return [...groups.values()];
}

// How much of an owner is approved, for the ring on its header.
function percentOf(group, data, matrix) {
  if (group.key.startsWith("character:")) return matrix.rows.find((r) => r.character_id === group.owner_id)?.percent ?? 0;
  const mine = group.key === "assets" ? data.assets : data.backgrounds.filter((b) => b.area_id === group.owner_id);
  return mine.length ? Math.round(100 * mine.filter((b) => b.status === "approved").length / mine.length) : 0;
}

export function GapsTab({ data, matrix, open }) {
  const showBanner = useBanner();
  const [scope, setScope] = useState("project");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState([]);
  const [listing, setListing] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [folded, setFolded] = useState(() => new Set());

  useEffect(() => {
    api.catalog.gaps({ scope, priority: priority || undefined, status }).then(setListing).catch((e) => showBanner(e, true));
  }, [scope, priority, status.join(), data]);

  const toggleStatus = (id) => setStatus((now) => (now.includes(id) ? now.filter((s) => s !== id) : [...now, id]));
  const directionsOf = new Map(data.characters.map((c) => [c.id, c.directions]));
  const groups = listing ? grouped(fold(listing.items, directionsOf)) : [];
  const toggleGroup = (key) => setFolded((now) => { const next = new Set(now); if (next.has(key)) next.delete(key); else next.add(key); return next; });
  const allFolded = groups.length > 0 && groups.every((g) => folded.has(g.key));
  const counts = (name) => (listing ? listing.items.filter((i) => i.status === name).length : 0);

  const edit = (line) => {
    if (line.kind === "slot") open({ kind: "cell", ownerId: line.owner_id, typeId: line.anim_type_id });
    else if (line.kind === "asset_animation") open({ kind: "assetAnim", ownerId: line.owner_id, typeId: line.anim_type_id });
    else if (line.kind === "background") open({ kind: "background", id: line.background_id });
    else open({ kind: "asset", id: line.asset_id });
  };

  const nothing = data.characters.length + data.backgrounds.length + data.assets.length === 0;

  return html`<div class="cat-page">
    <div class="cat-toolbar">
      <h2>Gaps</h2><span class="hint">everything not approved, what blocks you first</span>
      <span class="grow"></span>
      <button type="button" class="btn tonal" disabled=${groups.length === 0}
        onClick=${() => setFolded(allFolded ? new Set() : new Set(groups.map((g) => g.key)))}>${allFolded ? "expand all" : "collapse all"}</button>
      <button type="button" class="btn filled" onClick=${() => setExporting(true)}>export hand-off</button>
    </div>
    <div class="cat-toolbar">
      <div class="cat-scope"><${SelectBox} label="scope" value=${scope} options=${scopeOptions(data)}
        onChange=${(e) => setScope(e.currentTarget.value)} /></div>
      <div class="fseg" role="group" aria-label="priority">
        <button type="button" class=${priority === "" ? "on" : ""} aria-pressed=${priority === ""} onClick=${() => setPriority("")}>all</button>
        ${PRIORITIES.map((p) => html`<button type="button" key=${p.id} class=${priority === p.id ? "on" : ""}
          aria-pressed=${priority === p.id} onClick=${() => setPriority(p.id)}>${p.label}</button>`)}
      </div>
      ${STATUSES.filter((s) => s.id !== "approved").map((s) => html`<button type="button" key=${s.id}
        class=${"fchip" + (status.includes(s.id) ? " on" : "")} aria-pressed=${status.includes(s.id)}
        onClick=${() => toggleStatus(s.id)}>${s.label} <span class="mono">${counts(s.id)}</span></button>`)}
      <span class="grow"></span>
      ${listing && html`<span class="hint">${listing.total} item${listing.total === 1 ? "" : "s"} · ${listing.must} must</span>`}
    </div>
    ${listing === null ? html`<p class="hint">reading…</p>`
      : groups.length === 0
      ? html`<div class="cat-empty"><div class="cat-glyph">ok</div><h2>${nothing ? "Nothing to track yet" : "Nothing is missing"}</h2>
          <p class="hint">${nothing ? "Add characters, backgrounds or assets and what they need shows up here."
            : "Everything in this scope is approved."}</p></div>`
      : html`<div class="cat-list-box">
          <div class="cat-gi head"><span>what</span><span>directions</span><span>status</span><span>priority</span><span>notes</span></div>
          ${groups.map((g) => {
            const must = g.lines.filter((l) => l.priority === "must").length;
            const open_ = !folded.has(g.key);
            return html`<section key=${g.key}>
              <button type="button" class="cat-gh" aria-expanded=${open_} onClick=${() => toggleGroup(g.key)}>
                <${Avatar} name=${g.name} size="s" />
                <span class="who"><b>${g.name}</b> <span class="hint">${g.detail}</span></span>
                <span class="sum"><span>${g.lines.length} to do</span>${must > 0 && html`<span class="pri must">${must} must</span>`}</span>
                <${Ring} percent=${percentOf(g, data, matrix)} />
                <span class=${"chev" + (open_ ? " open" : "")}><${IconChevronDown} size=${14} /></span>
              </button>
              ${open_ && g.lines.map((line, i) => html`<button type="button" key=${i} class="cat-gi" onClick=${() => edit(line)}>
                <b>${line.what}</b><span class="hint">${line.directionText}</span>
                <${StatusTag} status=${line.status} />
                <span><span class=${"pri " + line.priority}>${line.priority}</span></span>
                <span class="hint">${line.notes}</span>
              </button>`)}
            </section>`;
          })}
        </div>`}
    ${exporting && html`<${ExportCatalog} data=${data} scope=${scope} onClose=${() => setExporting(false)} />`}
  </div>`;
}

function Choice({ label, value, options, onChange }) {
  return html`<div class="knob cat-field"><span class="knob-label">${label}</span>
    <div class="fseg wide" role="group" aria-label=${label}>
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
      <div class="dialog-header"><span>hand-off for the artist</span>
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

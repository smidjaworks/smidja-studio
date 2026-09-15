"use strict";

// The pack stage: pack-sprites' knobs with the sheet drawn under them. The
// layout is recomputed as the knobs turn; Save runs the real writer, so the
// sheet and atlas land exactly as the command would have written them.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { folderName, html } from "../html.js";
import { postImage, postJson } from "../api.js";
import {
  NumberField,
  Select,
  Switch,
  TextField,
  useBanner,
  useDebounced,
} from "../components.js";

const DEFAULTS = {
  mode: "grid",
  columns: "",
  rows: "",
  cell: "",
  padding: 0,
  margin: 0,
  max_width: 2048,
  trim: false,
  pot: false,
  square: false,
  background: "none",
};

function payload(knobs) {
  return {
    ...knobs,
    columns: knobs.columns === "" ? null : Number(knobs.columns),
    rows: knobs.rows === "" ? null : Number(knobs.rows),
    padding: Number(knobs.padding),
    margin: Number(knobs.margin),
    max_width: Number(knobs.max_width),
  };
}

export function PackStage({ stage, onSaved }) {
  const [knobs, setKnobs] = useState(DEFAULTS);
  const [layout, setLayout] = useState(null);
  const [preview, setPreview] = useState(null);
  const [banner, showBanner] = useBanner();

  const relayout = useDebounced(async (body) => {
    try {
      const atlas = await postJson("/pack/layout", body);
      setLayout(atlas);
    } catch (error) {
      setLayout(null);
      showBanner(String(error), true);
      return;
    }
    try {
      const url = await postImage("/pack/preview", body);
      setPreview((old) => {
        if (old) URL.revokeObjectURL(old);
        return url;
      });
    } catch (error) {
      showBanner(String(error), true);
    }
  }, 250);

  useEffect(() => {
    relayout(payload(DEFAULTS));
  }, []);

  const set = (name, value) => {
    const next = { ...knobs, [name]: value };
    setKnobs(next);
    relayout(payload(next));
  };

  const save = async () => {
    try {
      const data = await postJson("/pack/save", payload(knobs));
      showBanner(`written to ${data.output} and ${data.atlas}`);
      if (onSaved) onSaved();
    } catch (error) {
      showBanner(String(error), true);
    }
  };

  const sheet = layout && layout.sheet;
  const used = layout ? Math.round(layout.occupancy * 100) : 0;

  return html`<div class="stage">
    <div class="row">
      <span class="title">${folderName(stage.input)}</span>
      <span class="count">${layout ? layout.source.count : stage.count} sprites</span>
      <span class="grow"></span>
      <button class="btn filled" disabled=${!layout} onClick=${save}>
        save sheet
      </button>
    </div>
    <div class="row knobs">
      <${Select} label="layout" title="uniform grid, or shelf-packed by size"
        value=${knobs.mode} options=${["grid", "packed"]}
        onChange=${(e) => set("mode", e.currentTarget.value)} />
      ${knobs.mode === "grid"
        ? html`<${NumberField} label="columns"
              title="grid columns; empty aims for a near-square sheet"
              min="1" value=${knobs.columns} placeholder="auto"
              onInput=${(e) => set("columns", e.currentTarget.value)} />
            <${NumberField} label="rows" title="grid rows; empty derives it"
              min="1" value=${knobs.rows} placeholder="auto"
              onInput=${(e) => set("rows", e.currentTarget.value)} />
            <${TextField} label="cell"
              title="force the cell size as WxH; empty takes the largest image"
              value=${knobs.cell} placeholder="auto"
              onInput=${(e) => set("cell", e.currentTarget.value)} />
            <${Switch} label="pot" title="round the sheet up to a power of two"
              checked=${knobs.pot}
              onChange=${(e) => set("pot", e.currentTarget.checked)} />
            <${Switch} label="square" title="make the sheet square"
              checked=${knobs.square}
              onChange=${(e) => set("square", e.currentTarget.checked)} />`
        : html`<${NumberField} label="max width"
              title="packed layout wraps at this width" min="1"
              value=${knobs.max_width}
              onInput=${(e) => set("max_width", e.currentTarget.value)} />`}
      <${NumberField} label="padding" title="pixels of gap between sprites"
        min="0" value=${knobs.padding}
        onInput=${(e) => set("padding", e.currentTarget.value)} />
      <${NumberField} label="margin" title="pixels of border around the sheet"
        min="0" value=${knobs.margin}
        onInput=${(e) => set("margin", e.currentTarget.value)} />
      <${Switch} label="trim" title="crop transparent borders before packing"
        checked=${knobs.trim}
        onChange=${(e) => set("trim", e.currentTarget.checked)} />
      <${TextField} label="background"
        title="fill colour: none, #rrggbb[aa], a colour name, or r,g,b[,a]"
        value=${knobs.background}
        onInput=${(e) => set("background", e.currentTarget.value)} />
    </div>
    ${sheet
      ? html`<div class="stats">
          ${sheet.width}x${sheet.height}
          ${sheet.layout === "grid"
            ? ` - grid, ${sheet.columns}x${sheet.rows} of ` +
              `${sheet.cell.width}x${sheet.cell.height} cells`
            : " - packed"}
          <span class="occupancy" title="fraction of the sheet covered by sprites">
            <span style=${`width: ${used}%`}></span>
          </span>
          ${used}% used
        </div>`
      : html`<div class="stats">turn the knobs to see a sheet</div>`}
    ${preview
      ? html`<div class="checker">
          <img src=${preview} alt="sheet preview" />
        </div>`
      : null}
    ${banner}
  </div>`;
}

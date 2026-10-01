"use strict";

// Generate stage: with the pipeline already chosen, set the render knobs, queue
// every prompt through ComfyUI, and watch the images arrive.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import { useProgress } from "../progress.js";
import { useBanner } from "../banner.js";
import { NumberField, Select, TextField } from "../components.js";
import { IconArrowRight, IconFilm, IconImage, IconMusic } from "../icons.js";
import * as api from "../api.js";

const PIPELINE_ICON = { image: IconImage, video: IconFilm, music: IconMusic };

export function GenerateStage({ pipeline, onChanged, goGallery }) {
  const track = useProgress();
  const showBanner = useBanner();
  const [preset, setPreset] = useState(null);
  const [size, setSize] = useState("");
  const [seed, setSeed] = useState(0);
  const [strategy, setStrategy] = useState("increment");
  const [scope, setScope] = useState("image");
  const [perPrompt, setPerPrompt] = useState(1);
  const [images, setImages] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.generate
      .workflows()
      .then((d) => setPreset(d.workflows.find((w) => w.name === pipeline) || null))
      .catch(() => {});
    api.generate.images().then((d) => setImages(d.images)).catch(() => {});
  }, [pipeline]);

  const queue = () => {
    setBusy(true);
    const body = {
      workflow: pipeline,
      size: size.trim() || null,
      seed: Number(seed),
      seed_strategy: strategy,
      seed_scope: scope,
      images_per_prompt: Number(perPrompt),
    };
    track("rendering", (id) => api.generate.queue(body, id))
      .then((data) => { setImages(data.images); onChanged && onChanged(); })
      .catch((e) => showBanner(e, true))
      .finally(() => setBusy(false));
  };

  const PipelineIcon = PIPELINE_ICON[preset?.type] || IconImage;

  return html`
    <div class="stage">
      <div class="stage-head">
        <span class="stage-title">render the prompts</span>
        <span class="grow"></span>
        <div class="actions">
          <button class="btn filled" disabled=${busy || !pipeline} onClick=${queue}>
            ${busy ? "rendering…" : "render all prompts"}</button>
        </div>
      </div>
      <div class="stage-body">
        ${!pipeline
          ? html`<div class="muted">No pipeline chosen. Pick a preset in the pipeline step first.</div>`
          : html`
            <div class="preset-list">
              <div class="preset on static">
                <span class="p-icon"><${PipelineIcon} size=${16} /></span>
                <span class="p-name">${pipeline}</span>
                <span class="p-type">${preset?.type || ""}</span>
              </div>
            </div>
            <p class="hint">change the pipeline in the pipeline step</p>
            <div class="fields">
              <${TextField} label="size (optional, WxH)" value=${size} placeholder="768x768"
                onInput=${(e) => setSize(e.currentTarget.value)} />
              <${NumberField} label="images per prompt" min="1" value=${perPrompt}
                onInput=${(e) => setPerPrompt(e.currentTarget.value)} />
              <${NumberField} label="base seed" value=${seed}
                onInput=${(e) => setSeed(e.currentTarget.value)} />
              <${Select} label="seed strategy" value=${strategy}
                options=${["increment", "fixed", "random"]}
                onChange=${(e) => setStrategy(e.currentTarget.value)} />
              <${Select} label="seed scope" value=${scope} options=${["image", "prompt", "batch"]}
                onChange=${(e) => setScope(e.currentTarget.value)} />
            </div>
          `}
      </div>

      ${images.length > 0 &&
      html`<div class="stage-head section">
          <span class="stage-title">${images.length} images</span>
          <span class="grow"></span>
          <button class="btn tonal" onClick=${goGallery}>review in gallery <${IconArrowRight} size=${14} /></button>
        </div>
        <div class="stage-body">
          <div class="gallery-grid">
            ${images.map(
              (img) => html`<div class="gallery-tile static" key=${img.id}>
                <div class="thumb">
                  <img loading="lazy" src=${api.generate.thumbUrl(img.id, 320)} alt=${img.prompt} />
                </div>
                <div class="cap"><span class="name">seed ${img.seed}</span></div>
              </div>`
            )}
          </div>
        </div>`}
    </div>
  `;
}

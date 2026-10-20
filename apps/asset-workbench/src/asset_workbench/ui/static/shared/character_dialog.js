"use strict";

// "Make character": the renders chosen in the gallery become a character in the catalog. They are
// kept in the library first (one already kept there is reused), so the character points at
// pictures that outlive the render and the server. One of them is the portrait, the rest are
// its references, and the look description can be read from the portrait by the describe
// pipeline. "Check they match" is the build hand-off's check, so an odd one can be left out.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog } from "../ui/dialog.js";
import { Segmented } from "../ui/components.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { IconX } from "../ui/icons.js";
import { CHECK_MIN, MatchSummary, useMatchCheck } from "./handoff.js";
import { DescribePipelineSelect } from "./describe_pick.js";
import * as api from "../lib/api.js";

const ROLES = ["player", "npc", "enemy", "boss", "other"].map((role) => [role, role]);
const QUESTION = "Describe this character's appearance for an image prompt: hair, eyes, skin, clothing, " +
  "accessories, colours and art style. One short paragraph. Leave out the background and the pose.";

export function MakeCharacter({ images, onClose, onMade }) {
  const showBanner = useBanner();
  const track = useProgress();
  const [chosen, setChosen] = useState(images);
  const [portrait, setPortrait] = useState(images[0].id);
  const [name, setName] = useState("");
  const [role, setRole] = useState("other");
  const [description, setDescription] = useState("");
  const [describing, setDescribing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const ids = chosen.map((image) => image.id);
  const match = useMatchCheck(ids);
  const leave = (id) => {
    const rest = chosen.filter((image) => image.id !== id);
    setChosen(rest);
    if (id === portrait) setPortrait(rest[0].id);
  };

  const describe = () => {
    setDescribing(true);
    const body = { render_id: portrait, question: QUESTION, shape: "free", workflow: match.pick.workflow || null };
    track("describing the portrait", (id) => api.describe.run(body, id), { stage: "describe-character" })
      .then((data) => {
        if (data.cancelled) return;
        const text = (data.items || []).map((item) => item.text).filter(Boolean).join(" ").trim();
        setDescription(text || String(data.raw || "").trim());
      })
      .catch((e) => { if (!e.cancelled) showBanner(e, true); })
      .finally(() => setDescribing(false));
  };

  const clean = name.trim();
  const submit = () => {
    setBusy(true);
    setProblem("");
    api.catalog.characters
      .fromImages({ name: clean, role, description: description.trim(), render_ids: ids, portrait: ids.indexOf(portrait) })
      .then((saved) => onMade({ id: saved.id, name: clean }))
      .catch((e) => { setProblem(e.message); setBusy(false); });
  };

  return html`<${Dialog} wide label="make character" onClose=${onClose} locked=${busy}>
    <div class="dialog-header">
      <span>make a character from ${chosen.length} image${chosen.length === 1 ? "" : "s"}</span>
      <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
    </div>
    <div class="dialog-body make-character">
      <div class="handoff-main">
        <div class="mc-top">
          <div class="handoff-field mc-portrait"><span class="cap">portrait</span>
            <img alt="the portrait" src=${api.generate.thumbUrl(portrait, 320)} />
          </div>
          <div class="handoff-main grow">
            <label class="handoff-field"><span class="cap">name</span>
              <input class="select text" aria-label="character name" value=${name} maxlength="64" placeholder="Fox Girl"
                onInput=${(e) => setName(e.currentTarget.value)} /></label>
            <div class="handoff-field"><span class="cap">role</span>
              <${Segmented} wide label="role" value=${role} onChange=${setRole} options=${ROLES} /></div>
          </div>
        </div>

        <div class="handoff-field"><span class="cap">look</span>
          <textarea class="cat-notes" rows="3" aria-label="look description" value=${description}
            placeholder="what it looks like, for the prompts that will draw it"
            onInput=${(e) => setDescription(e.currentTarget.value)}></textarea>
          <div class="handoff-choices">
            <button type="button" class="btn tonal small" disabled=${describing || match.pick.none}
              title=${match.pick.none ? "no describe pipeline is set up; add one in settings" : "read it from the portrait"}
              onClick=${describe}>${describing ? "describing…" : "describe from the portrait"}</button>
            <${DescribePipelineSelect} pick=${match.pick} disabled=${describing || match.running} />
          </div>
        </div>

        <div class="handoff-field"><span class="cap">references · click one to make it the portrait</span>
          <ul class="mc-refs">
            ${chosen.map((image) => {
              const odd = match.oddOf(image.id);
              return html`<li key=${image.id} class=${(image.id === portrait ? "portrait" : "") + (odd ? " odd" : "")}>
                <button type="button" class="mc-thumb" aria-pressed=${image.id === portrait} title=${odd ? odd.reason : "make it the portrait"}
                  onClick=${() => setPortrait(image.id)}>
                  <img alt=${image.prompt} src=${api.generate.thumbUrl(image.id, 160)} /></button>
                ${chosen.length > 1 && html`<button type="button" class="icon-btn mc-leave" aria-label="leave this one out"
                  title="leave it out" onClick=${() => leave(image.id)}><${IconX} size=${11} /></button>`}
                ${odd && html`<span class="lk-differs" title=${odd.reason}>differs</span>`}
              </li>`;
            })}
          </ul>
        </div>

        <div class="handoff-field lk-check" role="region" aria-label="do they match">
          <span class="cap">do they match</span>
          <div class="handoff-choices">
            <button type="button" class="btn tonal small" disabled=${match.running || !!match.why} title=${match.why}
              onClick=${match.run}>${match.result ? "check again" : "check they match"}</button>
            ${match.running && html`<span class="hint">${match.progress || "describing the images…"}</span>
              <button type="button" class="btn text small" onClick=${match.stop}>stop</button>`}
            ${!match.running && !match.result && html`<span class="hint">${chosen.length < CHECK_MIN
              ? `needs at least ${CHECK_MIN} images` : match.why || "says whether they all show the same character"}</span>`}
          </div>
          ${match.result && !match.running && html`<${MatchSummary} result=${match.result} />`}
        </div>

        <span class="hint">The images are kept in the library; the character links to them and keeps them if the render is deleted.</span>
        ${problem && html`<div class="handoff-note error" role="alert">${problem}</div>`}
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint grow"></span>
      <button class="btn text" onClick=${onClose}>cancel</button>
      <button class="btn filled" disabled=${busy || !clean} onClick=${submit}>${busy ? "making…" : "make character"}</button>
    </div>
  </${Dialog}>`;
}

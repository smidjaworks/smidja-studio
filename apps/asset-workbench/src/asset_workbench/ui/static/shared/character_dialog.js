"use strict";

// "Make character": the renders chosen in the gallery, or the pictures chosen in the library
// (`from="library"`), become a character in the catalog. Renders are kept in the library first
// (one already kept there is reused), so the character points at pictures that outlive the
// render and the server. One of them is the portrait, the rest are
// its references, and the look description can be read from the portrait by the describe
// pipeline. "Check they match" is the build hand-off's check, so an odd one can be left out; it
// reads renders, so library pictures go without it.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Segmented, TextField } from "../ui/components.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { IconX } from "../ui/icons.js";
import { CHECK_MIN, MatchSummary, useMatchCheck } from "./handoff.js";
import { DescribePipelineSelect } from "./describe_pick.js";
import * as api from "../lib/api.js";
import { Thumb, libraryRef, renderRef } from "./thumb.js";
import { ImageTile } from "./imagetile.js";
import { useAction } from "../ui/action.js";
import { plural } from "../lib/format.js";
import { ROLES } from "./catalog_status.js";

const QUESTION = "Describe this character's appearance for an image prompt: hair, eyes, skin, clothing, " +
  "accessories, colours and art style. One short paragraph. Leave out the background and the pose.";

export function MakeCharacter({ images, from = "render", onClose, onMade }) {
  const library = from === "library";
  const refOf = library ? libraryRef : renderRef;
  const showBanner = useBanner();
  const track = useProgress();
  const [chosen, setChosen] = useState(images);
  const [portrait, setPortrait] = useState(images[0].id);
  const [name, setName] = useState("");
  const [role, setRole] = useState("other");
  const [description, setDescription] = useState("");
  const [describing, setDescribing] = useState(false);
  const { busy, problem, run } = useAction({ inline: true });

  const ids = chosen.map((image) => image.id);
  const match = useMatchCheck(ids);
  const leave = (id) => {
    const rest = chosen.filter((image) => image.id !== id);
    setChosen(rest);
    if (id === portrait) setPortrait(rest[0].id);
  };

  const describe = () => {
    setDescribing(true);
    const body = { [library ? "library_id" : "render_id"]: portrait, question: QUESTION, shape: "free", workflow: match.pick.workflow || null };
    track("describing the portrait", (id) => api.describe.run(body, id), { stage: "describe-character" })
      .then((data) => {
        if (data.cancelled) return;
        const text = (data.items || []).map((item) => item.text).filter(Boolean).join(" ").trim();
        setDescription(text || String(data.raw || "").trim());
      })
      .catch((e) => { if (!e.cancelled) showBanner.error(e); })
      .finally(() => setDescribing(false));
  };

  const clean = name.trim();
  const submit = () =>
    run(() => api.catalog.characters.fromImages({ name: clean, role, description: description.trim(), [library ? "library_ids" : "render_ids"]: ids, portrait: ids.indexOf(portrait) }),
      { onDone: (saved) => onMade({ id: saved.id, name: clean }) });

  return html`<${Dialog} wide label="make character" onClose=${onClose} locked=${busy}>
    <${DialogHeader} title=${`make a character from ${plural(chosen.length, "image")}`} onClose=${onClose} />
    <div class="dialog-body make-character">
      <div class="handoff-main">
        <div class="mc-top">
          <div class="handoff-field mc-portrait"><span class="cap">portrait</span>
            <${Thumb} item=${refOf(portrait)} w=${320} alt="the portrait" lazy=${false} />
          </div>
          <div class="handoff-main grow">
            <label class="handoff-field"><span class="cap">name</span>
              <${TextField} bare label="character name" value=${name} maxLength="64" placeholder="Fox Girl"
                onInput=${(e) => setName(e.currentTarget.value)} /></label>
            <div class="handoff-field"><span class="cap">role</span>
              <${Segmented} wide label="role" value=${role} onChange=${setRole} options=${ROLES.map((r) => [r, r])} /></div>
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
                <${ImageTile} pick mini className="mc-thumb" on=${image.id === portrait} title=${odd ? odd.reason : "make it the portrait"}
                  thumb=${html`<${Thumb} item=${refOf(image.id, image.media)} alt=${image.prompt} />`} onClick=${() => setPortrait(image.id)} />
                ${chosen.length > 1 && html`<button type="button" class="icon-btn mc-leave" aria-label="leave this one out"
                  title="leave it out" onClick=${() => leave(image.id)}><${IconX} size="xs" /></button>`}
                ${odd && html`<span class="lk-differs" title=${odd.reason}>differs</span>`}
              </li>`;
            })}
          </ul>
        </div>

        ${!library && html`<div class="handoff-field lk-check" role="region" aria-label="do they match">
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
        </div>`}

        <span class="hint">${library ? "The character links to these library pictures." : "The images are kept in the library; the character links to them and keeps them if the render is deleted."}</span>
        ${problem && html`<div class="note-error" role="alert">${problem}</div>`}
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint grow"></span>
      <button class="btn text" onClick=${onClose}>cancel</button>
      <button class="btn filled" disabled=${busy || !clean} onClick=${submit}>${busy ? "making…" : "make character"}</button>
    </div>
  </${Dialog}>`;
}

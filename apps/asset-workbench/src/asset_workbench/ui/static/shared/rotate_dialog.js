"use strict";

// Rotate (rotate character canvas 2026-10-27, 2A): one picture of a character seen from the sides
// chosen on a compass around it. Each side is an `edit` render of the picture through an image
// pipeline that takes one (Qwen-Image edit), with a few seeds; you pick one view per side, and
// the picks become a frame set in turnaround order, or more of a character's references. The
// renders wait on the render line with the dialog closed; opened again, it carries on where it
// was. Opened from a render in the gallery, or from a character's portrait in the catalog.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { EmptyState, GoTo } from "../ui/empty.js";
import { Check, Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { TextField } from "../ui/fields.js";
import { Chip } from "../ui/chip.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { EditTiles, forgetEdit, startEdit, useEditRun } from "./edit_render.js";
import { Thumb } from "./thumb.js";
import { SIDES, viewOf, viewText } from "./views.js";
import { cameraOf, useGameView } from "./game_view.js";
import { usePref } from "../lib/prefs.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";

const SEEDS = [1, 2, 4, 8];
const SNAP_COLOURS = 16;
// Every seed is below this (the server's SEED_LIMIT, the range ComfyUI's random seeds come from).
const SEED_LIMIT = 2 ** 32;
// A side written by hand, after the eight.
const OTHER = "other";
// Where each side sits on the compass: the back at the top, the front at the foot.
const AT = { back: "n", back_right: "ne", right: "e", front_right: "se", front: "s", front_left: "sw", left: "w", back_left: "nw" };

const canEdit = (w) => w.type === "image" && (w.needs || []).length > 0;
const pipelineLabel = (w) => `${w.name.replace(/\.json$/, "")} · ${w.scope}`;
const setName = (name) => `${name.toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "") || "rotate"}-turnaround`;
const sideLabel = (id) => (id === OTHER ? t("other") : SIDES.find((s) => s.id === id).label);

// What the dialog had reached, by picture: it outlives the dialog, not a reload.
const sessions = new Map();

// `source`: {key, name, thumb, seed, render?, library?} — `seed` the picture's own (or null); a held render's id, or a library entry's (copied
// into the project's references when the views are asked). `character` ({id, name}) offers the
// picks as its references; `onBuilt(result)` hears a frame set made from them.
export function RotateDialog({ source, character = null, onClose, onBuilt = null, onAdded = null }) {
  const track = useProgress();
  const showBanner = useBanner();
  // How the game is seen goes into every view's words (the camera), unless one was written by hand.
  const camera = cameraOf(useGameView());
  const { busy, problem, run } = useAction({ inline: true });
  const [session, setSession] = useState(() => sessions.get(source.key) || {
    phase: "ask", faces: "front", chosen: [], focus: null, instructions: {}, other: "",
    asked: [], picks: {}, withSource: true, name: setName(source.name),
  });
  const update = (change) => setSession((now) => {
    const next = { ...now, ...(typeof change === "function" ? change(now) : change) };
    sessions.set(source.key, next);
    return next;
  });

  const [workflows, setWorkflows] = useState(null);
  const [workflow, setWorkflow] = usePref("rotate.workflow", "");
  const [seeds, setSeeds] = usePref("rotate.seeds", 4, { valid: (n) => SEEDS.includes(n) });
  const [snap, setSnap] = usePref("rotate.snap", false);
  // The picture's own seed first, the others after it: the closest a view is likely to come.
  const [sameSeed, setSameSeed] = usePref("rotate.same_seed", true);
  // A prompt enhancer (an LLM rewriting the instruction before every picture) is the slow part
  // of a Qwen edit; skipped, the instruction goes to the model as written.
  const [skipEnhancer, setSkipEnhancer] = usePref("rotate.skip_enhancer", true);
  useEffect(() => {
    if (session.phase !== "ask") return;
    api.generate.workflows()
      .then((d) => {
        const usable = d.workflows.filter(canEdit);
        setWorkflows(usable);
        if (usable.length && !usable.some((w) => w.ref === workflow)) setWorkflow(usable[0].ref);
      })
      .catch((e) => { setWorkflows([]); showBanner.error(e); });
  }, []);

  const runKey = (id) => `rotate:${source.key}:${id}`;
  const finish = () => {
    for (const side of session.asked) forgetEdit(runKey(side.id));
    sessions.delete(source.key);
    onClose();
  };
  const title = t("rotate {name}", { name: source.name });
  const shell = (body, foot, className) => html`<${Dialog} label="rotate" size="large" className=${"rot " + className}
    locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} step=${source.step || ""} onClose=${onClose} />
    <div class="dialog-body">${body}${problem && html`<p class="rot-err" role="alert">${problem}</p>`}</div>
    <div class="dialog-footer">${foot}</div>
  <//>`;

  if (session.phase === "ask") {
    const instruction = (id) => session.instructions[id] ?? viewText(viewOf(id), undefined, camera);
    const other = session.other.trim();
    const asked = [
      ...SIDES.filter((s) => session.chosen.includes(s.id)).map((s) => ({ id: s.id, instruction: instruction(s.id).trim() })),
      ...(other ? [{ id: OTHER, instruction: viewText(other, undefined, camera) }] : []),
    ];
    const total = asked.length * seeds;
    const hasSeed = source.seed != null;
    const seedFits = hasSeed && source.seed + seeds <= SEED_LIMIT;
    const fromSeed = sameSeed && seedFits;
    const enhanced = !!(workflows || []).find((w) => w.ref === workflow)?.enhancer;
    const ready = workflow && asked.length > 0 && asked.every((side) => side.instruction)
      && (workflows || []).some((w) => w.ref === workflow);
    const toggle = (id) => update((now) => {
      const on = now.chosen.includes(id);
      return { chosen: on ? now.chosen.filter((c) => c !== id) : [...now.chosen, id], focus: on ? (now.focus === id ? null : now.focus) : id };
    });
    const begin = () => run(async () => {
      // A library picture is copied into the project first, so the render line can load it.
      const image = source.render || (await api.generate.keepSource({ library_id: source.library })).id;
      for (const side of asked) {
        startEdit(track, runKey(side.id), {
          workflow, images: [image], instruction: side.instruction, seeds,
          ...(fromSeed ? { seed: source.seed } : {}),
          ...(enhanced && skipEnhancer ? { skip_enhancer: true } : {}),
          ...(snap ? { snap: SNAP_COLOURS } : {}),
          label: `${source.name} · ${sideLabel(side.id)}`,
          tags: ["rotate", sideLabel(side.id), ...(character ? [character.name] : [])],
        }, t("{name} · {side} view", { name: source.name, side: sideLabel(side.id) }), seeds);
      }
      update({ phase: "pick", asked, picks: {}, seeds, fromSeed });
    });
    const focus = session.focus && session.chosen.includes(session.focus) ? session.focus : null;

    return shell(html`<div class="rot-ask">
        <div class="rot-compass" role="group" aria-label=${t("directions")}>
          <span class="rot-ring" aria-hidden="true"></span>
          <figure class="rot-source">
            <${Thumb} src=${source.thumb} alt=${t("the picture to rotate")} lazy=${false} />
            <figcaption>${t("this picture · {side}", { side: sideLabel(session.faces) })}</figcaption>
          </figure>
          ${SIDES.map((s) => s.id === session.faces
            ? html`<${Chip} key=${s.id} className=${"rot-side rot-" + AT[s.id] + " here"} disabled=${true}
                title=${t("the picture already faces this way")}>${t("{side} (this)", { side: s.label })}<//>`
            : html`<${Chip} key=${s.id} className=${"rot-side rot-" + AT[s.id] + (focus === s.id ? " focus" : "")}
                on=${session.chosen.includes(s.id)} onClick=${() => toggle(s.id)}>${s.label}<//>`)}
        </div>
        <div class="rot-form">
          <div class="rot-field"><span class="rot-cap">${t("this picture faces")}</span>
            <${SelectBox} label=${t("this picture faces")} value=${session.faces}
              options=${SIDES.map((s) => ({ value: s.id, label: s.label }))}
              onChange=${(e) => {
                const faces = e.currentTarget.value;
                update((now) => ({ faces, chosen: now.chosen.filter((c) => c !== faces), focus: now.focus === faces ? null : now.focus }));
              }} /></div>
          ${focus
            ? html`<label class="rot-field"><span class="rot-cap">${t("{side} · what to ask for", { side: sideLabel(focus) })}</span>
                <textarea rows="4" aria-label=${t("{side} view", { side: sideLabel(focus) })} value=${instruction(focus)}
                  onInput=${(e) => { const text = e.currentTarget.value; update((now) => ({ instructions: { ...now.instructions, [focus]: text } })); }}></textarea></label>`
            : html`<p class="hint">${t("Choose the sides to render on the compass; the one chosen last shows what it asks for here.")}</p>`}
          <div class="rot-field"><span class="rot-cap">${t("other direction")}</span>
            <${TextField} bare label=${t("other direction")} value=${session.other} maxLength=${400}
              placeholder=${t("e.g. seen from above, looking down")}
              onInput=${(e) => update({ other: e.currentTarget.value })} /></div>
          <div class="rot-knobs">
            ${workflows && !workflows.length
              ? html`<${EmptyState} inline needs title=${t("needs a pipeline that takes a picture")}
                  action=${html`<${GoTo} href="#/game?tab=pipelines">${t("pipelines")}<//>`}>${t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}<//>`
              : html`<div class="rot-field"><span class="rot-cap">${t("pipeline")}</span>
                  <${SelectBox} label=${t("pipeline")} value=${workflow}
                    options=${(workflows || []).map((w) => ({ value: w.ref, label: pipelineLabel(w) }))}
                    onChange=${(e) => setWorkflow(e.currentTarget.value)} /></div>`}
            <div class="rot-knob"><span class="rot-cap">${t("seeds each")}</span>
              <${Segmented} label=${t("seeds each")} value=${seeds} onChange=${setSeeds}
                options=${SEEDS.map((n) => [n, String(n)])} /></div>
            ${hasSeed && html`<div class="rot-seed">
              <${Check} label=${t("start from this picture's seed ({seed})", { seed: source.seed })} checked=${fromSeed}
                disabled=${!seedFits} title=${seedFits ? "" : t("too high to count on from")}
                onChange=${(e) => setSameSeed(e.currentTarget.checked)} />
              ${fromSeed && seeds > 1 && html`<span class="hint">${t("the other seeds follow it")}</span>`}
              ${!seedFits && html`<span class="hint">${t("too high to count on from")}</span>`}</div>`}
            ${enhanced && html`<div class="rot-seed">
              <${Check} label=${t("skip the prompt enhancer (faster)")} checked=${skipEnhancer}
                onChange=${(e) => setSkipEnhancer(e.currentTarget.checked)} />
              ${skipEnhancer && html`<span class="hint">${t("the instruction goes to the model as written")}</span>`}</div>`}
            <${Check} label=${t("snap to this picture's colours ({n})", { n: SNAP_COLOURS })} checked=${snap}
              onChange=${(e) => setSnap(e.currentTarget.checked)} />
          </div>
        </div>
      </div>`,
      html`<span class="hint grow">${asked.length
        ? `${tn(asked.length, "{n} direction", "{n} directions")} × ${tn(seeds, "{n} seed", "{n} seeds")} = ${tn(total, "{n} render", "{n} renders")}`
        : t("no direction chosen")}</span>
        <button type="button" class="btn text" onClick=${onClose}>${t("cancel")}</button>
        <button type="button" class="btn filled" disabled=${busy || !ready} onClick=${begin}>${busy ? t("starting…")
          : tn(asked.length, "render {n} direction", "render {n} directions")}</button>`, "rot-asking");
  }

  // Picking: one view per side, the turnaround as it fills, and what to make of it.
  const picked = session.asked.filter((side) => session.picks[side.id]);
  const inSet = !!(session.withSource && source.render);
  const frames = [
    ...SIDES.filter((s) => (inSet && s.id === session.faces) || session.picks[s.id])
      .map((s) => (s.id === session.faces && inSet ? source.render : session.picks[s.id])),
    ...(session.picks[OTHER] ? [session.picks[OTHER]] : []),
  ];
  const pick = (id, image) => update((now) => ({ picks: { ...now.picks, [id]: image } }));
  const make = () => run(() => api.build.make({ render_ids: frames, name: session.name.trim(), mode: "new" }), {
    onDone: (result) => { finish(); if (onBuilt) onBuilt(result); else showBanner.done(t("built {name}", { name: result.name })); },
  });
  const addReferences = () => run(
    () => api.catalog.characters.addReferences({ id: character.id, render_ids: picked.map((side) => session.picks[side.id]) }), {
      onDone: (answer) => {
        finish();
        showBanner.done(tn(answer.added, "added {n} reference to {name}", "added {n} references to {name}", { name: character.name }));
        if (onAdded) onAdded(answer);
      },
    });
  const slots = [...SIDES.filter((s) => s.id === session.faces || session.asked.some((a) => a.id === s.id)),
    ...(session.asked.some((a) => a.id === OTHER) ? [{ id: OTHER }] : [])];

  return shell(html`<div class="rot-picking">
      <div class="rot-views">
        ${session.asked.map((side) => html`<${ViewPick} key=${side.id} side=${side} runKey=${runKey(side.id)}
          chosen=${session.picks[side.id] || null} onPick=${(image) => pick(side.id, image)} />`)}
      </div>
      <aside class="rot-turn" aria-label=${t("the turnaround")}>
        <span class="rot-head">${t("the turnaround")}</span>
        <div class="rot-slots">${slots.map((s) => {
          const image = s.id === session.faces ? null : session.picks[s.id];
          return html`<figure key=${s.id} class=${"rot-slot" + (s.id === session.faces || image ? "" : " empty")}>
            ${s.id === session.faces ? html`<${Thumb} src=${source.thumb} lazy=${false} />`
              : image ? html`<${Thumb} src=${api.generate.thumbUrl(image, 160)} lazy=${false} />` : null}
            <figcaption>${sideLabel(s.id)}</figcaption></figure>`;
        })}</div>
        <p class="hint">${t("The views not picked stay in the gallery, labelled {name} · their side. The renders go on if you close this.", { name: source.name })}</p>
        ${onBuilt && html`<${TextField} label=${t("new frame set")} value=${session.name}
          onInput=${(e) => update({ name: e.currentTarget.value })} />
          ${source.render && html`<${Check} label=${t("with this picture as {side}", { side: sideLabel(session.faces) })}
            checked=${session.withSource} onChange=${(e) => update({ withSource: e.currentTarget.checked })} />`}`}
      </aside>
    </div>`,
    html`<span class="hint grow">${t("{picked} / {asked} picked", { picked: picked.length, asked: session.asked.length })}</span>
      <button type="button" class="btn text" onClick=${onClose}>${t("close")}</button>
      ${character && html`<button type="button" class=${"btn " + (onBuilt ? "tonal" : "filled")} disabled=${busy || !picked.length}
        onClick=${addReferences}>${t("add {n} to {name}'s references", { n: picked.length, name: character.name })}</button>`}
      ${onBuilt && html`<button type="button" class="btn filled" disabled=${busy || frames.length === 0 || !session.name.trim()}
        title=${frames.length ? "" : t("pick a view first")} onClick=${make}>${busy ? t("making…") : t("make frame set →")}</button>`}
      ${!character && !onBuilt && html`<button type="button" class="btn filled" onClick=${finish}>${t("done")}</button>`}`, "rot-pick");
}

function ViewPick({ side, runKey, chosen, onPick }) {
  const run = useEditRun(runKey);
  const label = sideLabel(side.id);
  return html`<section class="rot-view" aria-label=${t("{side} view", { side: label })}>
    <h4>${label} <span class="hint">${side.instruction}</span></h4>
    ${run ? html`<${EditTiles} run=${run} chosen=${chosen} onChoose=${onPick} />
        <span class="hint">${run.failed ? t("did not run: {why}", { why: run.failed })
          : run.done ? (chosen ? t("picked") : t("click the view to use")) : t("{done} of {total}", { done: run.ids.length, total: run.total })}</span>`
      : html`<p class="hint">${t("this view was asked before a reload; its renders are in the gallery")}</p>`}
  </section>`;
}


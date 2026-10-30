"use strict";

// Rotate (rotate character canvas 2026-10-27, 2A): one picture of a character seen from the sides
// chosen on a compass around it. Each side is an `edit` render of the picture through an image
// pipeline that takes one (Qwen-Image edit), with a few seeds; you pick one view per side, and
// the picks are kept in the library, or added to a character's references. A clip of each side
// may follow (rotate pick canvas 2026-10-30, H): every side is animated on its own, so the views
// never make one frame set. The renders wait on the render line with the dialog closed; opened
// again, it carries on where it was. Opened from a render in the gallery or the library, or from
// a character's portrait in the catalog.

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
const canClip = (w) => w.type === "video" && (w.needs || []).length > 0;
const pipelineLabel = (w) => `${w.name.replace(/\.json$/, "")} · ${w.scope}`;
const sideLabel = (id) => (id === OTHER ? t("other") : SIDES.find((s) => s.id === id).label);

// What the dialog had reached, by picture: it outlives the dialog, not a reload.
const sessions = new Map();

// `source`: {key, name, thumb, seed, render?, library?} — `seed` the picture's own (or null); a held render's id, or a library entry's (copied
// into the project's references when the views are asked). `character` ({id, name}) offers the
// picks as its references; `onAdded(answer)` hears they were added.
export function RotateDialog({ source, character = null, onClose, onAdded = null }) {
  const track = useProgress();
  const showBanner = useBanner();
  // How the game is seen goes into every view's words (the camera), unless one was written by hand.
  const camera = cameraOf(useGameView());
  const { busy, problem, run } = useAction({ inline: true });
  const [session, setSession] = useState(() => sessions.get(source.key) || {
    phase: "ask", faces: "front", chosen: [], focus: null, instructions: {}, other: "",
    asked: [], picks: {}, image: null, motions: {}, clipSource: true, clipped: [],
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
  const [clipWorkflow, setClipWorkflow] = usePref("rotate.clip_workflow", "");
  const [drafting, setDrafting] = useState(null);
  useEffect(() => {
    api.generate.workflows()
      .then((d) => {
        setWorkflows(d.workflows);
        const edits = d.workflows.filter(canEdit);
        const clips = d.workflows.filter(canClip);
        if (edits.length && !edits.some((w) => w.ref === workflow)) setWorkflow(edits[0].ref);
        if (clips.length && !clips.some((w) => w.ref === clipWorkflow)) setClipWorkflow(clips[0].ref);
      })
      .catch((e) => { setWorkflows([]); showBanner.error(e); });
  }, []);

  const runKey = (id) => `rotate:${source.key}:${id}`;
  const finish = () => {
    for (const side of session.asked) forgetEdit(runKey(side.id));
    for (const id of session.clipped) forgetEdit(`${runKey(id)}:clip`);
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
    const edits = (workflows || []).filter(canEdit);
    const enhanced = !!edits.find((w) => w.ref === workflow)?.enhancer;
    const ready = workflow && asked.length > 0 && asked.every((side) => side.instruction)
      && edits.some((w) => w.ref === workflow);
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
      update({ phase: "pick", asked, picks: {}, seeds, fromSeed, image });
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
            ${workflows && !edits.length
              ? html`<${EmptyState} inline needs title=${t("needs a pipeline that takes a picture")}
                  action=${html`<${GoTo} href="#/game?tab=pipelines">${t("pipelines")}<//>`}>${t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}<//>`
              : html`<div class="rot-field"><span class="rot-cap">${t("pipeline")}</span>
                  <${SelectBox} label=${t("pipeline")} value=${workflow}
                    options=${edits.map((w) => ({ value: w.ref, label: pipelineLabel(w) }))}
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

  // Picking (rotate pick canvas 2026-10-30, B + H): a column per side, this picture first, each
  // with its renders under the one picked. The picks are kept in the library; a clip of each is
  // asked for only when wanted, since every side is animated on its own (no turnaround set).
  const picked = session.asked.filter((side) => session.picks[side.id]);
  const pick = (id, image) => update((now) => ({ picks: { ...now.picks, [id]: image } }));
  const keep = (then) => run(() => api.library.keep(picked.map((side) => session.picks[side.id])), { onDone: then });
  const kept = () => {
    finish();
    showBanner.done(tn(picked.length, "kept {n} view in the library", "kept {n} views in the library"));
  };
  const addReferences = () => run(
    () => api.catalog.characters.addReferences({ id: character.id, render_ids: picked.map((side) => session.picks[side.id]) }), {
      onDone: (answer) => {
        finish();
        showBanner.done(tn(answer.added, "added {n} reference to {name}", "added {n} references to {name}", { name: character.name }));
        if (onAdded) onAdded(answer);
      },
    });
  const sourceColumn = html`<section class="rot-col here" aria-label=${t("{side} view", { side: sideLabel(session.faces) })}>
    <div class="rot-col-head"><h4>${sideLabel(session.faces)}</h4><span class="rot-head">${t("this picture")}</span></div>
    <div class="rot-big"><${Thumb} src=${source.thumb} lazy=${false} /></div>
    <span class="hint">${t("what the others are rendered from")}</span>
  </section>`;

  if (session.phase === "pick") {
    return shell(html`<div class="rot-cols">
        ${sourceColumn}
        ${session.asked.map((side) => html`<${ViewPick} key=${side.id} side=${side} runKey=${runKey(side.id)}
          chosen=${session.picks[side.id] || null} onPick=${(image) => pick(side.id, image)} />`)}
      </div>
      <p class="hint">${t("The views not picked stay in the gallery, labelled {name} · their side. The renders go on if you close this.", { name: source.name })}</p>`,
      html`<span class="hint grow">${t("{picked} / {asked} picked", { picked: picked.length, asked: session.asked.length })}</span>
        <button type="button" class="btn text" onClick=${onClose}>${t("close")}</button>
        ${character && html`<button type="button" class="btn text" disabled=${busy || !picked.length}
          onClick=${addReferences}>${t("add {n} to {name}'s references", { n: picked.length, name: character.name })}</button>`}
        <button type="button" class="btn tonal" disabled=${busy || !picked.length}
          title=${t("keeps them, then a clip from each, each animated on its own")}
          onClick=${() => keep(() => update({ phase: "clips" }))}>${t("keep and make clips…")}</button>
        <button type="button" class="btn filled" disabled=${busy || !picked.length} title=${picked.length ? "" : t("pick a view first")}
          onClick=${() => keep(kept)}>${busy ? t("keeping…") : t("keep {n} in the library", { n: picked.length })}</button>`, "rot-pick");
  }

  // Clips: one from each picked view (and this picture, when ticked), through an image-to-video
  // pipeline, each its own render; the build steps make each its own frame set.
  const clipKey = (id) => `${runKey(id)}:clip`;
  const sides = [
    ...(session.image ? [{ id: session.faces, image: session.image, own: true }] : []),
    ...picked.map((side) => ({ id: side.id, image: session.picks[side.id], own: false })),
  ];
  const motion = (id) => session.motions[id] ?? "";
  const wanted = sides.filter((s) => !s.own || session.clipSource);
  const clipWorkflows = (workflows || []).filter(canClip);

  if (session.phase === "clips") {
    const ready = clipWorkflow && clipWorkflows.some((w) => w.ref === clipWorkflow) && wanted.length > 0
      && wanted.every((s) => motion(s.id).trim());
    const setMotion = (id, text) => update((now) => ({ motions: { ...now.motions, [id]: text } }));
    const draft = (id) => {
      setDrafting(id);
      api.prompts.motion({ still: `${source.name}, ${id === OTHER ? session.other : viewOf(id)}${camera ? ", " + camera : ""}`, note: motion(id).trim() })
        .then((made) => setMotion(id, made.prompt))
        .catch((e) => showBanner.error(e))
        .finally(() => setDrafting(null));
    };
    const clips = () => {
      for (const s of wanted) {
        startEdit(track, clipKey(s.id), {
          workflow: clipWorkflow, images: [s.image], instruction: motion(s.id).trim(), seeds: 1,
          label: `${source.name} · ${sideLabel(s.id)} · clip`,
          tags: ["rotate", sideLabel(s.id), ...(character ? [character.name] : [])],
        }, t("{name} · {side} clip", { name: source.name, side: sideLabel(s.id) }), 1);
      }
      update({ phase: "clipping", clipped: wanted.map((s) => s.id) });
    };
    return shell(html`<div class="rot-cols">
        ${sides.map((s) => html`<section key=${s.id} class=${"rot-col" + (s.own ? " here" : "")}
            aria-label=${t("{side} clip", { side: sideLabel(s.id) })}>
          <div class="rot-col-head"><h4>${sideLabel(s.id)}</h4>
            ${s.own ? html`<span class="rot-head">${t("this picture")}</span><span class="grow"></span>
                <${Check} label=${t("a clip too")} checked=${session.clipSource}
                  onChange=${(e) => update({ clipSource: e.currentTarget.checked })} />`
              : null}</div>
          <div class="rot-big"><${Thumb} src=${s.own ? source.thumb : api.generate.thumbUrl(s.image, 320)} lazy=${false} /></div>
          ${(!s.own || session.clipSource) && html`<label class="rot-field"><span class="rot-cap">${t("how it moves")}</span>
              <textarea rows="4" aria-label=${t("{side} clip", { side: sideLabel(s.id) })} value=${motion(s.id)}
                placeholder=${t("what the character does in this clip")}
                onInput=${(e) => setMotion(s.id, e.currentTarget.value)}></textarea></label>
            <button type="button" class="btn text small rot-draft" disabled=${drafting !== null}
              title=${t("ask the writer for the clip's prompt")} onClick=${() => draft(s.id)}>${drafting === s.id ? t("drafting…") : t("draft with the writer")}</button>`}
        </section>`)}
      </div>`,
      html`${clipWorkflows.length
        ? html`<div class="rot-knob"><span class="rot-cap">${t("clip pipeline")}</span>
            <${SelectBox} label=${t("clip pipeline")} value=${clipWorkflow}
              options=${clipWorkflows.map((w) => ({ value: w.ref, label: pipelineLabel(w) }))}
              onChange=${(e) => setClipWorkflow(e.currentTarget.value)} /></div>`
        : html`<${EmptyState} inline needs title=${t("needs a video pipeline that starts from a picture")}
            action=${html`<${GoTo} href="#/game?tab=pipelines">${t("pipelines")}<//>`}>${t("Import an image-to-video workflow.")}<//>`}
        <span class="hint grow">${t("kept in the library; each clip is built into its own frame set")}</span>
        <button type="button" class="btn text" onClick=${() => update({ phase: "pick" })}>${t("← pick")}</button>
        <button type="button" class="btn filled" disabled=${!ready} onClick=${clips}>
          ${tn(wanted.length, "make {n} clip →", "make {n} clips →")}</button>`, "rot-pick");
  }

  return shell(html`<div class="rot-cols">
      ${session.clipped.map((id) => html`<${ClipLanding} key=${id} label=${sideLabel(id)} runKey=${clipKey(id)} />`)}
    </div>
    <p class="hint">${t("From here it is the usual build steps: open each clip in the gallery and build sprites from it, one frame set per side. The clips go on if you close this.")}</p>`,
    html`<button type="button" class="btn filled" onClick=${finish}>${t("done")}</button>`, "rot-pick");
}

function ViewPick({ side, runKey, chosen, onPick }) {
  const run = useEditRun(runKey);
  const label = sideLabel(side.id);
  // A side with one view has nothing to choose between: it is picked as it lands.
  const only = run && run.done && run.ids.length === 1 ? run.ids[0] : null;
  useEffect(() => { if (only && !chosen) onPick(only); }, [only]);
  const seed = run && chosen ? (run.items.find((i) => i.image_id === chosen) || {}).seed : null;
  return html`<section class="rot-col" aria-label=${t("{side} view", { side: label })}>
    <div class="rot-col-head"><h4>${label}</h4>${seed != null && html`<span class="mono hint">${seed}</span>`}<span class="grow"></span>
      ${run && html`<span class=${"hint" + (chosen ? " rot-ok" : "")}>${run.failed ? t("did not run: {why}", { why: run.failed })
        : chosen ? t("picked") : run.done ? t("pick one") : t("{done} of {total}", { done: run.ids.length, total: run.total })}</span>`}</div>
    <div class=${"rot-big" + (chosen ? " on" : " empty")}>${chosen
      ? html`<${Thumb} src=${api.generate.thumbUrl(chosen, 320)} lazy=${false} />`
      : html`<span class="hint">${t("not picked yet")}</span>`}</div>
    ${run ? html`<${EditTiles} run=${run} chosen=${chosen} onChoose=${onPick} />`
      : html`<p class="hint">${t("this view was asked before a reload; its renders are in the gallery")}</p>`}
    <span class="hint rot-ask-line" title=${side.instruction}>${side.instruction}</span>
  </section>`;
}

function ClipLanding({ label, runKey }) {
  const run = useEditRun(runKey);
  return html`<section class="rot-col" aria-label=${t("{side} clip", { side: label })}>
    <div class="rot-col-head"><h4>${label}</h4></div>
    ${run && html`<${EditTiles} run=${run} />
      <span class="hint">${run.failed ? t("did not run: {why}", { why: run.failed }) : run.done ? t("in the gallery") : t("rendering…")}</span>`}
  </section>`;
}

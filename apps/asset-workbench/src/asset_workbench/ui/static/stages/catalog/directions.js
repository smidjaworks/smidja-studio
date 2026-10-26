"use strict";

// "Make N more ▸" in a cell's drawer (feature ideas canvas, 4A·3): the directions an animation
// lacks, made from one it has. Each is a mirror of its opposite (at once, linked into the slot
// for review), or "edit + clip": one frame of the set it has, seen from the new side through an
// edit pipeline (you pick one of its seeds), then a clip from that view through an image-to-video
// pipeline, which the build steps make into sprites by hand. The steps wait on the render line
// with the dialog closed; opened again, it carries on where it was.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { EmptyState, GoTo, Loading } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Check, NumberField, Segmented, SelectBox, TextField } from "../../ui/components.js";
import { useProgress } from "../../state/progress.js";
import { EditTiles, forgetEdit, startEdit, useEditRun } from "../../shared/edit_render.js";
import { directionLabel } from "../../shared/catalog_status.js";
import { usePref } from "../../lib/prefs.js";
import { folderName, plural } from "../../lib/format.js";
import * as api from "../../lib/api.js";
import { errorText } from "../../lib/i18n.js";

const OPPOSITE = { left: "right", right: "left", up_left: "up_right", up_right: "up_left", down_left: "down_right", down_right: "down_left" };
// How the character is seen from each side, and which way it moves in the clip.
const VIEW = {
  up: "seen from behind", down: "seen from the front", left: "seen from the side, facing left",
  right: "seen from the side, facing right", up_left: "in a three-quarter view from behind, facing up and left",
  up_right: "in a three-quarter view from behind, facing up and right",
  down_left: "in a three-quarter view from the front, facing down and left",
  down_right: "in a three-quarter view from the front, facing down and right",
};
const MOVES = {
  up: "away from the camera", down: "towards the camera", left: "to the left", right: "to the right",
  up_left: "away from the camera and to the left", up_right: "away from the camera and to the right",
  down_left: "towards the camera and to the left", down_right: "towards the camera and to the right",
};
const SEEDS = 4;
const SNAP_COLOURS = 16;
const viewText = (d) => `the same character ${VIEW[d]}, same pose, same outfit, colours and pixel size, plain white background`;
const moveNote = (type, d) => `${type.name}, ${MOVES[d]}, in place${type.loops ? ", a steady loop" : ""}; static camera, plain white background`;

// What the dialog had reached, by owner and anim type: it outlives the dialog, not a reload.
const sessions = new Map();

const usable = (kind) => (w) => w.type === kind && (w.needs || []).length > 0;
const pipelineOptions = (list) => list.map((w) => ({ value: w.ref, label: `${w.name.replace(/\.json$/, "")} · ${w.scope}` }));

// `owner` and `type` are the cell's; `rows` its slots by direction, `directions` all it should have.
export function DirectionsDialog({ owner, type, rows, directions, act, reload, onUseProject, onClose }) {
  const track = useProgress();
  const sessionKey = `${owner.id}:${type.id}`;
  const linked = (d) => rows[d] && rows[d].source && rows[d].source.kind === "frameset" ? rows[d].source : null;
  const have = directions.filter(linked);
  const base = linked(have.find((d) => d === "left" || d === "right") || have[0]);
  const missing = directions.filter((d) => !linked(d) && !(rows[d] && rows[d].status === "approved"));
  const [session, setSession] = useState(() => sessions.get(sessionKey) || {
    phase: "ask",
    rows: Object.fromEntries(missing.map((d) => [d, {
      choice: OPPOSITE[d] && linked(OPPOSITE[d]) ? "mirror" : "edit",
      instruction: viewText(d), motion: `${owner.description || owner.name}, ${moveNote(type, d)}`, pick: null,
    }])),
  });
  const update = (change) => setSession((now) => {
    const next = typeof change === "function" ? change(now) : { ...now, ...change };
    sessions.set(sessionKey, next);
    return next;
  });
  const setRow = (d, change) => update((now) => ({ ...now, rows: { ...now.rows, [d]: { ...now.rows[d], ...change } } }));

  const [open, setOpen] = useState(undefined);  // the open project's folder, null for none
  const [workflows, setWorkflows] = useState([]);
  const [editWf, setEditWf] = usePref("frame_edit.workflow", "");
  const [clipWf, setClipWf] = usePref("directions.clip_workflow", "");
  const [start, setStart] = useState("1");
  const [snap, setSnap] = usePref("frame_edit.snap", true);
  const [tag, setTag] = usePref("directions.tag", true);
  const [busy, setBusy] = useState(false);
  const [drafting, setDrafting] = useState(null);
  const [problem, setProblem] = useState(null);

  const look = () => api.state().then((s) => setOpen(s.folder)).catch(() => setOpen(null));
  useEffect(() => { look(); }, []);
  const here = base && open === base.project;
  useEffect(() => {
    if (!here) return;
    api.generate.workflows().then((d) => {
      setWorkflows(d.workflows);
      const edits = d.workflows.filter(usable("image"));
      const clips = d.workflows.filter(usable("video"));
      if (edits.length && !edits.some((w) => w.ref === editWf)) setEditWf(edits[0].ref);
      if (clips.length && !clips.some((w) => w.ref === clipWf)) setClipWf(clips[0].ref);
    }).catch((e) => setProblem(errorText(e)));
  }, [here]);

  const title = `${owner.name}'s ${type.name}: the missing directions`;
  const shell = (body, foot) => html`<${Dialog} label="missing directions" size="large" className="dirs" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} step=${base ? `has ${have.map(directionLabel).join(", ")} (${base.ref})` : ""} onClose=${onClose} />
    <div class="dialog-body dirs-body">${body}${problem && html`<p class="dd-err">${problem}</p>`}</div>
    <div class="dialog-footer">${foot}</div>
  <//>`;

  if (!base) {
    return shell(html`<${EmptyState} inline icon=${IconFilm} title="no direction linked">Link one direction of ${type.name} to a
      frame set in this drawer's source first; the others are made from it.<//>`, html`<button type="button" class="btn text" onClick=${onClose}>close</button>`);
  }
  if (open === undefined) return shell(html`<${Loading} inline>looking at the open project…<//>`, null);
  if (!here) {
    return shell(html`<p class="hint">${base.ref} is in ${folderName(base.project)}, and its renders go on that project's render
      line. Open it here; the catalog stays where it is.</p>`,
      html`<button type="button" class="btn text" onClick=${onClose}>cancel</button>
        <button type="button" class="btn filled" disabled=${busy}
          onClick=${() => { setBusy(true); onUseProject(base.project).then(look).catch((e) => setProblem(errorText(e))).finally(() => setBusy(false)); }}>
          open ${folderName(base.project)}</button>`);
  }

  const order = missing.filter((d) => session.rows[d]);
  const mirrors = order.filter((d) => session.rows[d].choice === "mirror");
  const edits = order.filter((d) => session.rows[d].choice === "edit");
  const viewKey = (d) => `dirs:${sessionKey}:${d}:view`;
  const clipKey = (d) => `dirs:${sessionKey}:${d}:clip`;
  const slot = (d, change) => api.catalog.animations.save({ character_id: owner.id, anim_type_id: type.id, directions: [d], ...change });

  // Step 1: the mirrors at once, and the views on the render line.
  const begin = async () => {
    setBusy(true);
    setProblem(null);
    try {
      for (const d of mirrors) {
        const from = linked(OPPOSITE[d]);
        const built = await api.build.mirror({ name: `${from.ref}-${d.replace(/_/g, "-")}`, source: from.ref });
        await slot(d, { status: "needs_review", source: { kind: "frameset", ref: built.name, project: base.project } });
      }
      for (const d of edits) {
        startEdit(track, viewKey(d), {
          workflow: editWf, set: base.ref, frames: [Math.max(0, (Number(start) || 1) - 1)],
          instruction: session.rows[d].instruction.trim(), seeds: SEEDS, ...(snap ? { snap: SNAP_COLOURS } : {}),
          label: `${owner.name} · ${type.name} · ${directionLabel(d)} · view`,
        }, `${owner.name} ${type.name} · ${directionLabel(d)} view`, SEEDS);
      }
      if (mirrors.length) reload();
      if (edits.length) update({ phase: "views" });
      else { sessions.delete(sessionKey); onClose(); }
    } catch (e) {
      setProblem(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  // Step 2: a clip from each picked view.
  const clips = () => {
    for (const d of edits) {
      const row = session.rows[d];
      if (!row.pick) continue;
      startEdit(track, clipKey(d), {
        workflow: clipWf, images: [row.pick], instruction: row.motion.trim(), seeds: 1,
        label: `${owner.name} · ${type.name} · ${directionLabel(d)}`,
        ...(tag ? { tags: [owner.name, type.name, directionLabel(d)] } : {}),
      }, `${owner.name} ${type.name} · ${directionLabel(d)} clip`, 1);
      act(slot(d, { status: "in_progress" }), null);
    }
    update({ phase: "clips" });
  };

  const draft = (d) => {
    setDrafting(d);
    api.prompts.motion({ still: `${owner.description || owner.name}, ${VIEW[d]}`, note: moveNote(type, d) })
      .then((made) => setRow(d, { motion: made.prompt }))
      .catch((e) => setProblem(errorText(e)))
      .finally(() => setDrafting(null));
  };
  const finish = () => {
    for (const d of edits) { forgetEdit(viewKey(d)); forgetEdit(clipKey(d)); }
    sessions.delete(sessionKey);
    onClose();
  };

  const editOptions = pipelineOptions(workflows.filter(usable("image")));
  const clipOptions = pipelineOptions(workflows.filter(usable("video")));
  const steps = html`<ol class="dirs-steps">${["views", "you pick", "clips", "build sprites", "review"].map((name, i) => html`
    <li key=${name} class=${(session.phase === "ask" && i === 0) || (session.phase === "views" && i === 1) || (session.phase === "clips" && i === 2) ? "on" : ""}>
      <span>${i + 1}</span>${name}</li>`)}</ol>`;

  if (session.phase === "ask") {
    const ready = order.length > 0 && (!edits.length || (editWf && clipWf && edits.every((d) => session.rows[d].instruction.trim() && session.rows[d].motion.trim())));
    return shell(html`${steps}
      <div class="dirs-pipes">
        ${editOptions.length
          ? html`<${SelectBox} label="edit pipeline" value=${editWf} options=${editOptions} onChange=${(e) => setEditWf(e.currentTarget.value)} />`
          : html`<${EmptyState} inline needs title="needs a pipeline that takes a picture"
              action=${html`<${GoTo} href="#/game?tab=pipelines">pipelines<//>`}>Import an edit workflow, one with a Load Image node.<//>`}
        ${clipOptions.length
          ? html`<${SelectBox} label="clip pipeline" value=${clipWf} options=${clipOptions} onChange=${(e) => setClipWf(e.currentTarget.value)} />`
          : html`<${EmptyState} inline needs title="needs a video pipeline that starts from a picture"
              action=${html`<${GoTo} href="#/game?tab=pipelines">pipelines<//>`}>Import an image-to-video workflow.<//>`}
      </div>
      <div class="dirs-table" role="table" aria-label="directions">
        <div class="dirs-row head" role="row"><span>direction</span><span>made by</span><span>start frame and view</span><span>the clip</span></div>
        ${directions.filter(linked).map((d) => html`<div key=${d} class="dirs-row has" role="row">
          <b>${directionLabel(d)}</b><span class="hint">has it</span><span>${linked(d).ref}</span><span class="hint">${rows[d].status.replace("_", " ")}</span></div>`)}
        ${order.map((d) => {
          const row = session.rows[d];
          const canMirror = !!(OPPOSITE[d] && linked(OPPOSITE[d]));
          return html`<div key=${d} class="dirs-row" role="row">
            <b>${directionLabel(d)}</b>
            <${Segmented} label=${`${directionLabel(d)} made by`} value=${row.choice} onChange=${(choice) => setRow(d, { choice })}
              options=${[{ value: "mirror", label: "mirror", disabled: !canMirror, title: canMirror ? `${linked(OPPOSITE[d]).ref}, flipped` : `no ${directionLabel(OPPOSITE[d] || "opposite")} to flip` },
                ["edit", "edit + clip"], ["skip", "skip"]]} />
            ${row.choice === "mirror"
              ? html`<span class="dirs-span hint">${linked(OPPOSITE[d]).ref}, flipped: the same frames, no clip; at once, for review</span>`
              : row.choice === "skip" ? html`<span class="dirs-span hint">left as it is</span>`
              : html`<${TextField} label=${`${directionLabel(d)} view`} value=${row.instruction}
                  onInput=${(e) => setRow(d, { instruction: e.currentTarget.value })} />
                <div class="dirs-clip">
                  <${TextField} label=${`${directionLabel(d)} clip`} value=${row.motion} onInput=${(e) => setRow(d, { motion: e.currentTarget.value })} />
                  <button type="button" class="btn text small" disabled=${drafting !== null}
                    title="ask the writer for the clip's prompt" onClick=${() => draft(d)}>${drafting === d ? "drafting…" : "draft with the writer"}</button>
                </div>`}
          </div>`;
        })}
        ${order.length === 0 && html`<p class="hint">Every direction is linked or approved.</p>`}
      </div>
      <div class="dirs-opts">
        <${NumberField} label="start frame" value=${start} min=${1} onInput=${(e) => setStart(e.currentTarget.value)} />
        <${Check} label=${`snap the views to ${base.ref}'s colours`} checked=${snap} onChange=${(e) => setSnap(e.currentTarget.checked)} />
        <${Check} label=${`tag the clips ${owner.name} · ${type.name} · their direction`} checked=${tag} onChange=${(e) => setTag(e.currentTarget.checked)} />
      </div>`,
      html`<span class="hint grow">${[
        mirrors.length && `now: ${mirrors.map((d) => `${linked(OPPOSITE[d]).ref}-${d.replace(/_/g, "-")}`).join(", ")}`,
        edits.length && `${plural(edits.length * SEEDS, "render")} (${plural(edits.length, "view")} × ${SEEDS} seeds); ${plural(edits.length, "clip")} after your picks`,
      ].filter(Boolean).join(" · ")}</span>
      <button type="button" class="btn text" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !ready} onClick=${begin}>${busy ? "starting…"
        : [mirrors.length && `make ${mirrors.map(directionLabel).join(", ")}`, edits.length && "render the views"].filter(Boolean).join(", ")}</button>`);
  }

  if (session.phase === "views") {
    return shell(html`${steps}${edits.map((d) => html`<${ViewPick} key=${d} d=${d} runKey=${viewKey(d)} row=${session.rows[d]}
        onPick=${(pick) => setRow(d, { pick })} />`)}
      <p class="hint">The views are on the render line; close this and they go on. The ones not picked stay in the gallery.</p>`,
      html`<span class="hint grow">${edits.filter((d) => session.rows[d].pick).length} of ${edits.length} picked</span>
        <button type="button" class="btn text" onClick=${onClose}>close</button>
        <button type="button" class="btn filled" disabled=${!edits.some((d) => session.rows[d].pick)} onClick=${clips}>
          render ${plural(edits.filter((d) => session.rows[d].pick).length, "clip")}</button>`);
  }

  return shell(html`${steps}${edits.filter((d) => session.rows[d].pick).map((d) => html`<${ClipLanding} key=${d} d=${d}
      runKey=${clipKey(d)} />`)}
    <p class="hint">From here it is the usual build steps: open the clip in the gallery, build sprites from it, pick,
      cut out and save the sheet onto ${owner.name}'s ${type.name}. The slot is set to in progress.</p>`,
    html`<button type="button" class="btn filled" onClick=${finish}>done</button>`);
}

function ViewPick({ d, runKey, row, onPick }) {
  const run = useEditRun(runKey);
  return html`<section class="dirs-pick" aria-label=${`${directionLabel(d)} view`}>
    <h4>${directionLabel(d)} · <span class="hint">${row.instruction}</span></h4>
    ${run ? html`<${EditTiles} run=${run} chosen=${row.pick} onChoose=${onPick} />
        <span class="hint">${run.failed ? `did not run: ${run.failed}` : run.done ? (row.pick ? "picked" : "click the view to use") : `${run.ids.length} of ${run.total}`}</span>`
      : html`<p class="hint">this view was asked before a reload; its renders are in the gallery</p>`}
  </section>`;
}

function ClipLanding({ d, runKey }) {
  const run = useEditRun(runKey);
  return html`<section class="dirs-pick" aria-label=${`${directionLabel(d)} clip`}>
    <h4>${directionLabel(d)} · <span class="hint">clip</span></h4>
    ${run && html`<${EditTiles} run=${run} />
      <span class="hint">${run.failed ? `did not run: ${run.failed}` : run.done ? "in the gallery" : "rendering…"}</span>`}
  </section>`;
}

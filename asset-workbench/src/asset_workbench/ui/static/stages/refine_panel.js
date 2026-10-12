"use strict";

// The refine panel, opened from a prompt row: say what you want, then go round (render,
// describe, improve) until the render matches. It only proposes. The row's prompt changes
// when you press "use ... prompt", and the stage keeps the old one for "keep old".
// The loop itself is state/refine.js; this is the drawing.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { MAX_AUTO, differing, useRefine } from "../state/refine.js";
import { clock, stripDetail } from "../state/progress.js";
import { Select } from "../ui/components.js";
import { IconCheck, IconX } from "../ui/icons.js";
import { PicturePicker } from "../shared/picturepicker.js";
import * as api from "../lib/api.js";

const COUNTS = [1, 2, 4];
const STEPS = [["render", "1 · render"], ["describe", "2 · describe"], ["improve", "3 · improve the prompt"]];
const STEP_TEXT = { render: "rendering", describe: "describing the renders", improve: "improving the prompt" };

// Which words of `proposal` are new and which of `before` were dropped, so the change reads at a glance.
export function wordDiff(before, proposal) {
  const a = before.trim().split(/\s+/).filter(Boolean);
  const b = proposal.trim().split(/\s+/).filter(Boolean);
  const table = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }
  const out = [];
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ kind: "same", text: a[i] }); i += 1; j += 1; }
    else if (j < b.length && (i === a.length || table[i][j + 1] >= table[i + 1][j])) { out.push({ kind: "add", text: b[j] }); j += 1; }
    else { out.push({ kind: "del", text: a[i] }); i += 1; }
  }
  return out;
}

// Which image of how many, the sampler's step and the time so far, so a render of minutes does not look stuck.
const progressOf = (job) => {
  if (!job || !job.running) return "";
  const { detail } = stripDetail(job, 0);
  return [detail, job.elapsed_ms ? clock(job.elapsed_ms) : ""].filter(Boolean).map((x) => " · " + x).join("");
};

// The labels the writer still judged wrong in a round, for the header.
const stillOff = (round) => round.lines.filter((l) => l.verdict === "differs").map((l) => l.label);

const verdictOf = (lines, label) => {
  const found = lines.find((l) => l.label.toLowerCase() === label.toLowerCase());
  return found ? found.verdict : null;
};

// The lines of every image in a round, one row per label: where the images say the same, the
// line is shown once; where they disagree, the row lists what each one said.
export function mergeSeen(seen) {
  const rows = [];
  seen.forEach((items, at) => items.forEach(({ label, text }) => {
    let row = rows.find((r) => r.label.toLowerCase() === label.toLowerCase());
    if (!row) rows.push(row = { label, said: [] });
    row.said.push({ at, text });
  }));
  const norm = (t) => t.toLowerCase().replace(/\s+/g, " ").trim();
  return rows.map((row) => ({
    ...row,
    agree: row.said.every((s) => norm(s.text) === norm(row.said[0].text)),
    everywhere: row.said.length === seen.length,
  }));
}

// Which images a line came from, said the short way.
const whereSaid = (row, total) => {
  if (total === 1) return "";
  if (!row.agree) return "they differ";
  if (row.everywhere) return total === 2 ? "both" : `all ${total}`;
  return row.said.length === 1 ? `image ${row.said[0].at + 1} only` : `images ${row.said.map((s) => s.at + 1).join(", ")}`;
};

function KeepButton({ line, keep, onKeep }) {
  const on = keep.includes(line);
  return html`<button type="button" class=${"btn text small" + (on ? " on" : "")} aria-pressed=${on}
    title="tell the writer this is right" onClick=${() => onKeep(line)}>${on ? "kept" : "keep"}</button>`;
}

function Seen({ round, keep, onKeep }) {
  const total = round.seen.length;
  const merged = mergeSeen(round.seen);
  return html`<div class=${"rf-seen" + (total === 1 ? " one" : "")} role="table" aria-label="what the model saw">
    <div class="rf-line rf-th" role="row">
      <span role="columnheader">line</span><span role="columnheader">what the model saw</span>
      ${total > 1 && html`<span role="columnheader">in images</span>`}<span role="columnheader">verdict</span><span></span>
    </div>
    ${merged.map((row) => {
      const verdict = verdictOf(round.lines, row.label);
      const first = row.said[0].text;
      return html`<div class="rf-group" key=${row.label} role="rowgroup">
        <div class="rf-line" role="row">
          <span class="rf-key">${row.label}</span>
          <span class="rf-text">${row.agree ? first : html`<span class="hint">each image says something else</span>`}</span>
          ${total > 1 && html`<span class=${"rf-where" + (row.agree && row.everywhere ? "" : " part")}>${whereSaid(row, total)}</span>`}
          <span class=${"rf-verdict " + (verdict || "none")}>${verdict || "no verdict"}</span>
          ${row.agree ? html`<${KeepButton} line=${`${row.label}: ${first}`} keep=${keep} onKeep=${onKeep} />` : html`<span></span>`}
        </div>
        ${!row.agree && row.said.map((s) => html`<div class="rf-line rf-sub" role="row" key=${s.at}>
          <span class="rf-key">image ${s.at + 1}</span><span class="rf-text">${s.text}</span>
          ${total > 1 && html`<span></span>`}<span></span>
          <${KeepButton} line=${`${row.label}: ${s.text}`} keep=${keep} onKeep=${onKeep} />
        </div>`)}
      </div>`;
    })}
  </div>`;
}

// The stored copy of a picture, as a choice the describe step understands.
const storedPicture = (p) => {
  const id = p.file.split("/").pop();
  return { kind: "reference", id, name: p.name, preview: api.prompts.referenceUrl(p.file, 160) };
};

// `row.refine` is what an earlier visit kept: the settings and the rounds. `onSave` hands the
// stage the same shape back to keep on the row; `onUse(text, refine)` does that and sets the prompt.
export function RefinePanel({ row, slot, rules, onUse, onSave, onClose }) {
  const initial = row.refine || null;
  const loop = useRefine({ slot, rules, initial });
  const { rounds, step, failure, auto, busy, job, waiting } = loop;
  const [target, setTarget] = useState(initial ? initial.target : "");
  const [picture, setPicture] = useState(initial && initial.picture ? storedPicture(initial.picture) : null);
  const [choosing, setChoosing] = useState(null); // the picker's pending choice while it is open
  const [keep, setKeep] = useState(initial ? initial.keep : []);
  const [typedKeep, setTypedKeep] = useState("");
  const [per, setPer] = useState(initial ? initial.per : 2);
  const [sameSeed, setSameSeed] = useState(initial ? initial.same_seed : true);
  // Fixed for the whole session, so a change between rounds comes from the words.
  const [seed] = useState(() => (initial && initial.seed != null ? initial.seed : Math.floor(Math.random() * 1_000_000_000)));
  // Rounds whose renders a restart did not keep; their thumbnails are replaced by one plain line.
  const [gone, setGone] = useState({});
  const [autoCount, setAutoCount] = useState(3);
  const [viewed, setViewed] = useState(null);
  const [edit, setEdit] = useState(null);
  const [editing, setEditing] = useState(false);
  // The describe pipelines on offer, and the one this panel uses; chosen the way the describe dialog
  // chooses: the one used before if it is still there, else the server's default.
  const [pipelines, setPipelines] = useState(null);
  const [workflow, setWorkflow] = useState(initial ? initial.workflow || "" : "");
  useEffect(() => {
    api.describe.state().then((d) => {
      setPipelines(d.workflows);
      setWorkflow((now) => (now && d.workflows.some((w) => w.ref === now) ? now : d.workflow || ""));
    }).catch(() => setPipelines([]));
  }, []);
  const noPipeline = pipelines !== null && pipelines.length === 0;

  const last = rounds[rounds.length - 1] || null;
  const shown = rounds.find((r) => r.n === viewed) || last;
  const isLast = !!shown && shown === last;
  const key = shown ? `${shown.n}:${shown.proposal}` : "";
  const proposalText = shown ? (edit && edit.key === key ? edit.text : shown.proposal) : "";
  const wanted = (target.trim() || picture) && !noPipeline;

  // What the row keeps: the settings, the picture's description, and every round so far.
  const collect = () => ({
    target: target.trim(), keep, per, same_seed: sameSeed, seed, workflow: workflow || null,
    picture: picture ? loop.stored : null,
    picture_items: picture ? loop.pictureItems() : [],
    rounds: rounds.map(({ n, per: _per, seed: _seed, ...round }) => round),
  });
  // Saved when a round finishes (or the writer is asked again), and again on the way out, so the
  // settings changed since then are not lost. An untouched panel leaves the row as it was.
  const mounted = useRef(false);
  useEffect(() => {
    if (mounted.current) onSave(collect());
    mounted.current = true;
  }, [rounds, loop.stored]);
  const close = () => {
    if (rounds.length > 0 || target.trim() || picture) onSave(collect());
    onClose();
  };
  const useText = (text) => { onUse(text, collect()); onClose(); };

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "Escape" && !busy && !choosing && !document.querySelector(".lbx-scrim")) close();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const settings = (prompt) => ({
    prompt, target: target.trim(), picture, keep, per, seed: sameSeed ? seed : undefined, workflow: workflow || null,
  });
  const nextPrompt = isLast && shown ? proposalText : row.prompt;
  const go = () => { setViewed(null); setEditing(false); return loop.runRound(settings(nextPrompt)); };
  const goAuto = () => { setViewed(null); setEditing(false); return loop.runAuto(settings(nextPrompt), autoCount); };
  const toggleKeep = (line) => setKeep((now) => (now.includes(line) ? now.filter((k) => k !== line) : [...now, line]));
  const addKeep = () => {
    const text = typedKeep.trim();
    if (text && !keep.includes(text)) setKeep([...keep, text]);
    setTypedKeep("");
  };
  const starting = rounds.length === 0;
  const diff = shown ? wordDiff(shown.prompt, proposalText) : [];

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && !busy && close()}>
    <div class="dialog wide rf" role="dialog" aria-label="refine a prompt">
      <div class="dialog-header"><span>Refine “${row.label}”<span class="dsc-step">${
        starting ? "say what you want, then start" : `round ${rounds.length + (busy ? 1 : 0)}`}${auto ? ` · auto-run, ${auto} left` : ""}</span></span>
        ${rounds.length > 0 && html`<div class="rf-rounds" role="group" aria-label="rounds">
          ${rounds.map((r) => html`<button type="button" key=${r.n} class=${"rf-hist" + (shown && shown.n === r.n ? " on" : "")}
            aria-pressed=${!!shown && shown.n === r.n} title=${`show round ${r.n}`} onClick=${() => setViewed(r.n)}>
            <span class="rf-n">${r.n}</span>${r.lines.length ? `${differing(r.lines)} of ${r.lines.length} differ` : "no verdicts"}</button>`)}
          ${last && html`<span class=${"rf-still" + (stillOff(last).length ? "" : " ok")}>${
            !last.lines.length ? "" : stillOff(last).length ? `${stillOff(last).slice(0, 2).join(", ")} still off` : "everything matches"}</span>`}
        </div>`}
        <span class="grow"></span>
        <button class="icon-btn" title="close" aria-label="close" disabled=${busy} onClick=${close}><${IconX} size=${15} /></button></div>

      <div class="dialog-body rf-body">
        <div class="rf-want">
          <div class="dsc-lbl">what you want</div>
          <label class="field"><span>target</span>
            <textarea rows="4" aria-label="what you want" value=${target} disabled=${busy}
              placeholder="a hooded deer carrying a lantern, muted forest-green palette, side view"
              onInput=${(e) => setTarget(e.currentTarget.value)}></textarea></label>
          <div class="rf-pic">
            ${picture
              ? html`<img src=${picture.preview} alt="" /><span class="hint grow"><b>${picture.name}</b><br />the picture to match</span>
                  <button type="button" class="btn text small" disabled=${busy} onClick=${() => setPicture(null)}>remove</button>`
              : html`<button type="button" class="btn tonal small" disabled=${busy} onClick=${() => setChoosing({ picked: null })}>or choose a picture to match</button>`}
          </div>
          <div class="dsc-lbl">keep these</div>
          <div class="tag-row" aria-label="lines to keep">
            ${keep.map((line) => html`<button type="button" key=${line} class="fchip on" title="stop keeping this"
              disabled=${busy} onClick=${() => toggleKeep(line)}>✓ ${line.length > 40 ? line.slice(0, 40) + "…" : line}</button>`)}
            ${keep.length === 0 && html`<span class="hint">nothing yet</span>`}
          </div>
          <input type="text" class="select text" aria-label="add a line to keep" placeholder="type one and press Enter, or press keep on a line the model saw"
            value=${typedKeep} disabled=${busy} onInput=${(e) => setTypedKeep(e.currentTarget.value)}
            onKeyDown=${(e) => { if (e.key === "Enter") { e.preventDefault(); addKeep(); } }} />
          <div class="rf-opts">
            <div class="dsc-seg-field"><div class="dsc-lbl">images per round</div>
              <div class="fseg" role="group" aria-label="images per round">
                ${COUNTS.map((n) => html`<button type="button" key=${n} class=${per === n ? "on" : ""} aria-pressed=${per === n}
                  disabled=${busy} onClick=${() => setPer(n)}>${n}</button>`)}
              </div></div>
            <div class="dsc-seg-field"><div class="dsc-lbl">seed</div>
              <div class="fseg" role="group" aria-label="seed">
                <button type="button" class=${sameSeed ? "on" : ""} aria-pressed=${sameSeed} disabled=${busy} onClick=${() => setSameSeed(true)}>same every round</button>
                <button type="button" class=${sameSeed ? "" : "on"} aria-pressed=${!sameSeed} disabled=${busy} onClick=${() => setSameSeed(false)}>new each round</button>
              </div></div>
            ${pipelines && pipelines.length > 1 && html`<${Select} label="describe pipeline" value=${workflow} disabled=${busy}
              title="the vision model that describes the renders and the picture to match"
              options=${pipelines.map((w) => [w.ref, w.name])} onChange=${(e) => setWorkflow(e.currentTarget.value)} />`}
          </div>
          <p class="hint">The same seed means a change in the picture comes from the prompt, not the dice.</p>
          ${noPipeline && html`<p class="note-warn" role="alert">No describe pipeline is set up. Import a workflow with a
            Generate Text node from the pipeline step, or use the bundled starter.</p>`}
        </div>

        <div class="rf-round">
          ${starting && !busy && step !== "failed" && html`<p class="hint rf-empty">Starting renders “${row.prompt}” ${per} time${per === 1 ? "" : "s"},
            has a vision model describe the pictures, and asks the writer for a prompt closer to what you want.
            Nothing on the row changes until you use a prompt.</p>`}

          ${busy && html`<div class="rf-steps" role="status">
            ${STEPS.map(([id, text]) => html`<div key=${id} class=${"rf-step" + (step === id ? " now" : STEPS.findIndex(([s]) => s === step) > STEPS.findIndex(([s]) => s === id) ? " done" : "")}>
              <span class="rf-bar"></span><span>${text}</span>
              ${step === id && html`<span class="hint">${waiting && id === "render" ? "waiting for the render queue" : job && job.phase ? job.phase : STEP_TEXT[id] + "…"}${progressOf(job)}</span>`}
            </div>`)}
          </div>`}

          ${failure && !busy && html`<div class="note-warn" role="alert">Stopped at <b>${failure.step}</b>: ${failure.message}.
            Nothing on the row changed. Trying again repeats the round.</div>`}

          ${shown && html`<div class="rf-card" aria-label=${"round " + shown.n}>
            <div class="dsc-lbl">round ${shown.n} · prompt used</div>
            <div class="rf-used">${shown.prompt}</div>
            <div class="rf-pair">
              <div class="rf-thumbs">${shown && gone[shown.n]
                ? html`<span class="hint">these renders are no longer held</span>`
                : shown.ids.map((id) => html`<img key=${id} src=${api.generate.thumbUrl(id, 160)} alt="a render from round ${shown.n}"
                    onError=${() => setGone((g) => ({ ...g, [shown.n]: true }))} />`)}</div>
              <div class="rf-seenwrap">
                <${Seen} round=${shown} keep=${keep} onKeep=${toggleKeep} /></div>
            </div>
            ${shown.note && html`<p class="note-warn" role="note">note: ${shown.note}.</p>`}
            <div class="dsc-lbl">proposed for round ${shown.n + 1}</div>
            ${editing && isLast
              ? html`<textarea class="rf-edit" rows="3" aria-label="the proposal" value=${proposalText}
                  onInput=${(e) => setEdit({ key, text: e.currentTarget.value })}></textarea>`
              : html`<div class="rf-prop">${diff.map((d, i) => html`<span key=${i} class=${"rf-w " + d.kind}>${d.text} </span>`)}
                  ${shown.unchanged && html`<div class="hint">the writer would not change it: nothing differs, or it could not tell</div>`}
                  ${shown.reason && html`<div class="rf-why"><b>why:</b> ${shown.reason}</div>`}</div>`}
            ${isLast && html`<div class="actions">
              <button type="button" class="btn tonal small" disabled=${busy} onClick=${() => setEditing(!editing)}>${editing ? "done editing" : "edit the proposal"}</button>
              <button type="button" class="btn tonal small" disabled=${busy}
                onClick=${() => loop.improveAgain({ target: target.trim(), keep }, shown)}>ask again</button>
              <button type="button" class="btn text small" disabled=${busy}
                onClick=${() => useText(proposalText)}>use this proposal without rendering it</button>
            </div>`}
          </div>`}

        </div>
      </div>

      <div class="dialog-footer rf-foot">
        ${busy
          ? html`<button class="btn tonal small" onClick=${loop.stop}>stop</button>
              <span class="hint grow">stopping keeps what was rendered and described so far</span>`
          : html`<button class="btn tonal small" onClick=${close} title=${rounds.length || target.trim() || picture ? "close" : "close, change nothing"}>close</button>
              <span class="hint grow">${wanted || noPipeline ? "" : "say what you want, or choose a picture, to start"}</span>
              <select class="select rf-auto" aria-label="rounds to run unasked" title="rounds to run unasked" value=${autoCount}
                onChange=${(e) => setAutoCount(Number(e.target.value))}>
                ${Array.from({ length: MAX_AUTO }, (_, k) => k + 1).map((n) => html`<option key=${n} value=${n} selected=${n === autoCount}>${n}×</option>`)}
              </select>
              <button class="btn tonal small" disabled=${!wanted} aria-label=${`auto-run ${autoCount}`}
                title=${`run ${autoCount} round${autoCount === 1 ? "" : "s"} without asking`} onClick=${goAuto}>auto-run</button>
              ${shown && html`<button class="btn tonal small"
                title=${`put round ${shown.n}'s prompt on the row`} onClick=${() => useText(shown.prompt)}>use round ${shown.n}</button>`}
              <button class="btn filled small" disabled=${!wanted || (!!shown && !isLast)} onClick=${go}
                aria-label=${failure ? "try again" : starting ? "start round 1" : `accept and run round ${rounds.length + 1}`}>
                ${failure ? "try again" : starting ? "start round 1" : `run round ${rounds.length + 1}`}</button>`}
      </div>
    </div>
    ${choosing && html`<div class="dialog-scrim rf-picker" onClick=${(e) => e.target === e.currentTarget && setChoosing(null)}>
      <div class="dialog wide" role="dialog" aria-label="choose the picture to match">
        <div class="dialog-header"><span>The picture to match</span>
          <button class="icon-btn" title="close" aria-label="close" onClick=${() => setChoosing(null)}><${IconX} size=${15} /></button></div>
        <div class="dialog-body"><${PicturePicker} picked=${choosing.picked} onPick=${(p) => setChoosing({ picked: p })}
          onUse=${(p) => { setPicture(p); setChoosing(null); }} /></div>
        <div class="dialog-footer">
          <button class="btn tonal" onClick=${() => setChoosing(null)}>cancel</button>
          <span class="grow"></span>
          <button class="btn filled" disabled=${!choosing.picked}
            onClick=${() => { setPicture(choosing.picked); setChoosing(null); }}><${IconCheck} size=${13} /> use this picture</button>
        </div>
      </div>
    </div>`}
  </div>`;
}

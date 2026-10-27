"use strict";

// The pick stage: the folder arrives measured; the selection leaves as a
// list of indices. It opens with the suggested frames picked, and while the
// person has not changed that by hand the picks follow the knobs.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import * as api from "../api.js";
import { useBanner } from "../banner.js";
import { UNDO_ACTIONS, remember, remembered, useHistory, useKnobs, useUndoKeys } from "../hooks.js";
import { actionOf, chordOf, defineKeys } from "../keymap.js";

// Pick's keys (the `pick` scope of the keymap): the grid's own arrows and picking, fixed, enlarge,
// and undo; the enlarged frame answers the same arrows, space and Escape.
defineKeys("pick", {
  move: { keys: ["arrowleft", "arrowright", "arrowup", "arrowdown"], label: "move", fixed: true },
  pick: { keys: ["space", "enter"], label: "pick the frame", fixed: true },
  enlarge: { keys: ["l"], label: "enlarge" },
  close: { keys: ["escape"], label: "close the enlarged frame", fixed: true },
  ...UNDO_ACTIONS,
});
import { StageHead } from "../chrome.js";
import { IconCheck, IconChevronDown, IconChevronUp, IconFilm, IconWarn } from "../icons.js";
import { EmptyState } from "../empty.js";
import { Lightbox, NumberField, Select, Slider, Switch } from "../components.js";
import { tileInRow } from "../gridnav.js";
import { DEFAULT_FLAG, percent, surveyOf } from "../sizes.js";
import { PicksTray } from "./pick_tray.js";

const EMPTY_KNOBS = {
  unique: true,
  threshold: 5,
  compare: "last",
  scenes: false,
  scene_threshold: 0.25,
  pick: "first",
};

function fmt(sharp) {
  return sharp >= 1000 ? (sharp / 1000).toFixed(1) + "k" : String(Math.round(sharp));
}

const KEYS =
  "arrows move · space or click picks · shift-click takes a range · l or double-click enlarges · ctrl+z undoes";

// "runs: t 5 · vs last · no cuts": the folded grouping knobs, said in one line.
function groupingSummary(knobs) {
  const cuts = knobs.scenes ? `cuts at ${knobs.scene_threshold}` : "no cuts";
  return `runs: t ${knobs.threshold} · vs ${knobs.compare} · ${cuts}`;
}

// What the advisory says about the picks that are off size, in a sentence.
function sizeAdvice(survey, offIndices, picked, standing) {
  const spread = `${survey.min}–${survey.max} px`;
  if (offIndices.length === 1) {
    const i = offIndices[0];
    const f = survey.frames[picked.indexOf(i)];
    const way = f.drift < 0 ? "shorter" : "taller";
    return html`<b>Pick ${picked.indexOf(i) + 1} is ${Math.abs(Math.round(f.drift * 100))}% ${way} than the rest.</b>
      In the animation the character would ${f.drift < 0 ? "shrink" : "grow"} for one frame. The picks as a group span ${spread}.`;
  }
  return html`<b>${offIndices.length} picks are off size.</b>
    In the animation the character would change size between frames. The picks as a group span ${spread}, against ${standing ? `${standing.name}'s ${survey.target} px` : `a median of ${survey.target} px`}.`;
}

function suggestedOf(frames) {
  return new Set(frames.filter((frame) => frame.suggested).map((frame) => frame.index));
}

function sameSet(a, b) {
  if (a.size !== b.size) return false;
  for (const item of a) if (!b.has(item)) return false;
  return true;
}

// Runs alternate two tones along the tiles' feet, so where one ends shows without a badge.
function cellClass(frame, isSelected, flagged, hidden) {
  return (
    "cell" +
    (frame.group % 2 ? " run-b" : " run-a") +
    (isSelected ? " selected" : "") +
    (frame.suggested ? " suggested" : "") +
    (flagged ? " flagged" : "") +
    (hidden ? " hidden" : "")
  );
}

// A host page that embeds this stage may add to it; none of these is set when
// this is the whole page. `marks` puts a tag on frames ({index: {text, title}}),
// `only` shows just the frames listed (an array of indices, or null for all),
// and `Toolbar` is drawn at the end of the knob row, handed the frames and the
// selection so it can change it. `CellAction` is drawn in the corner of each frame, handed
// its `index` and `frame`, for an action of the host's own on one frame. With `onContinue`,
// a save goes on to the next stage.
// `standing` ({name, height}) is the catalog height of the character this set belongs to: the picks are
// compared with it instead of with their own median.
export function PickStage({ stage, onSaved, onContinue = null, marks = null, only = null, Toolbar = null, CellAction = null, standing = null }) {
  // A selection addresses frames by position, so it belongs to these frames and not to the folder.
  const selectionKey = "pick:" + stage.input + "@" + stage.revision;
  const [frames, setFrames] = useState([]);
  const [selected, setSelected] = useState(() => new Set());
  // True until the selection is changed by hand: each regroup then picks its suggestions.
  const following = useRef(true);
  const [view, setViewNow] = useState(() => remembered("pick.view", { zoom: 120, grouping: false }, { global: true }));
  const setView = (name, value) =>
    setViewNow((now) => {
      const next = { ...now, [name]: value };
      remember("pick.view", next, { global: true });
      return next;
    });
  const zoom = view.zoom;
  // How tall the character is in each frame (size.py), measured after the grid is up; and the
  // size line's own settings: only the off-size picks shown, and normalising when picks go to edit.
  const [sizes, setSizes] = useState(null);
  const [offOnly, setOffOnly] = useState(false);
  const [normaliseOnSave, setNormaliseOnSave] = useState(() => !!remembered("pick.normalise", { on: false }).on);
  const [enlarged, setEnlarged] = useState(false);
  const [focus, setFocus] = useState(0);
  const lastClicked = useRef(null);
  const grid = useRef(null);
  const showBanner = useBanner();
  // The picks, step by step. The knobs are not in it: they regroup the frames
  // the picks are made from, and are set again by hand just as easily.
  const history = useHistory(selectionKey);

  // The knobs arrive with the frames and regroup them as they turn.
  const { knobs, set: setKnob, setKnobs, notify } = useKnobs(EMPTY_KNOBS, async (next) => {
    try {
      const data = await api.pick.group(next);
      setFrames(data.frames);
    } catch (error) {
      showBanner.error(error);
    }
  }, { key: "pick.knobs" });

  useEffect(() => {
    api.pick
      .frames()
      .then((data) => {
        setFrames(data.frames);
        // The knobs last turned (the host may remember them) win over the
        // server's, which start on the defaults for a set opened afresh.
        const held = data.knobs || EMPTY_KNOBS;
        const wanted = remembered("pick.knobs", held);
        setKnobs(wanted);
        if (JSON.stringify(wanted) !== JSON.stringify(held)) notify(wanted);
        // A selection held from the last look at this folder still counts,
        // when every index is still a frame.
        try {
          const saved = JSON.parse(
            sessionStorage.getItem(selectionKey) || "[]"
          );
          if (
            saved.length &&
            saved.length <= data.frames.length &&
            saved.every((i) => Number.isInteger(i) && i >= 0 && i < data.frames.length)
          ) {
            following.current = false;
            setSelected(new Set(saved));
          }
        } catch (error) {
          /* storage can be blocked; the picking matters more */
        }
      })
      .catch((error) => showBanner.error(error));
  }, []);

  useEffect(() => {
    if (following.current) setSelected(suggestedOf(frames));
  }, [frames]);

  // The character's height in every frame; the long part, so the grid does not wait for it.
  useEffect(() => {
    let current = true;
    api.pick
      .sizes(DEFAULT_FLAG)
      .then((data) => current && setSizes(data))
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [stage.revision]);

  // Only a selection made by hand is held; one that follows the suggestions is
  // worked out again, and the empty start before the frames arrive is no choice.
  useEffect(() => {
    if (!frames.length) return;
    try {
      if (following.current) sessionStorage.removeItem(selectionKey);
      else sessionStorage.setItem(selectionKey, JSON.stringify([...selected]));
    } catch (error) {
      /* a selection that will not persist is a disappointment, not a stop */
    }
  }, [selected, selectionKey]);

  // Every change to the picks by hand comes through here, so each is one undo
  // step. `next` is a set or, as for setSelected, a function of the one held.
  // Loading and the regroups that follow the suggestions set the picks
  // directly: they are where the steps start from, not steps.
  const live = useRef(null);
  live.current = { selected, frames };
  const choose = (next, follow = false) => {
    const now = live.current.selected;
    const set = typeof next === "function" ? next(now) : next;
    if (follow === following.current && sameSet(set, now)) return;
    history.record({ selected: now, following: following.current });
    following.current = follow;
    live.current.selected = set;
    setSelected(set);
  };

  // A step that followed the suggestions follows them as they are now: the
  // knobs may have moved since.
  const restore = (state) => {
    following.current = state.following;
    const set = state.following ? suggestedOf(live.current.frames) : state.selected;
    live.current.selected = set;
    setSelected(set);
  };
  const present = () => ({ selected: live.current.selected, following: following.current });
  useUndoKeys(
    () => {
      const state = history.undo(present());
      if (state) restore(state);
    },
    () => {
      const state = history.redo(present());
      if (state) restore(state);
    },
    "pick"
  );

  const toggle = (i) => {
    choose((set) => {
      const next = new Set(set);
      next.has(i) ? next.delete(i) : next.add(i);
      return next;
    });
  };

  const onClick = (event, i) => {
    if (event.shiftKey && lastClicked.current !== null) {
      const lo = Math.min(lastClicked.current, i);
      const hi = Math.max(lastClicked.current, i);
      choose((set) => {
        const next = new Set(set);
        for (let j = lo; j <= hi; j++) next.add(j);
        return next;
      });
    } else {
      toggle(i);
    }
    lastClicked.current = i;
    setFocus(i);
  };

  // A frame the filter hides is not drawn, so the keys step over it.
  const drawn = (i) => !shown || shown.includes(i);
  const onGridKey = (event) => {
    if (enlarged) return; // the lightbox has the keys
    const cells = grid.current.children;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      const step = event.key === "ArrowLeft" ? -1 : 1;
      setFocus((f) => {
        for (let i = f + step; i >= 0 && i < frames.length; i += step) if (drawn(i)) return i;
        return f;
      });
    } else if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      event.preventDefault();
      // The frame drawn above or below, which is not a column count away once some are hidden.
      if (!drawn(focus)) {
        // The filter hid the frame the cursor was on: start from the first one shown.
        const first = frames.findIndex((_, i) => drawn(i));
        if (first >= 0) setFocus(first);
        return;
      }
      const from = cells[focus];
      const to = from && tileInRow(cells, from, event.key === "ArrowUp" ? -1 : 1);
      if (to) setFocus(Array.prototype.indexOf.call(cells, to));
    } else if (event.key === " " || event.key === "Enter") {
      event.preventDefault();
      toggle(focus);
    } else if (actionOf("pick", chordOf(event)) === "enlarge") {
      setEnlarged(true);
    }
  };

  useEffect(() => {
    const cell = grid.current && grid.current.children[focus];
    if (cell) cell.focus({ preventScroll: false });
  }, [focus]);

  const suggested = suggestedOf(frames);
  const backToSuggestions = () => choose(suggested, true);
  const clear = () => choose(new Set());

  const save = async () => {
    try {
      const data = await api.pick.save([...selected].sort((a, b) => a - b));
      showBanner.done(`written to ${data.output} (${data.written} frames)`);
      // Edit opens on its normalise dialog once, for the picks just saved.
      remember("size.arm", { armed: normaliseOnSave && offIndices.length > 0 });
      if (onSaved) onSaved();
      if (onContinue) onContinue();
    } catch (error) {
      showBanner.error(error);
    }
  };

  const count = selected.size;
  const focused = frames[focus];
  // The size line compares the picks with each other when there are any: those are the frames
  // that become the animation. With none picked it looks at the whole folder.
  const heights = sizes ? sizes.frames.map((f) => f.height) : [];
  const scope = (selected.size ? [...selected] : frames.map((_, i) => i)).sort((a, b) => a - b);
  const sizeSurvey = sizes && scope.length ? surveyOf(scope.map((i) => heights[i]), sizes.flag, standing && standing.height) : null;
  const offIndices = sizeSurvey ? sizeSurvey.off.map((k) => scope[k]) : [];
  const driftOf = (i) => (sizeSurvey ? sizeSurvey.frames[scope.indexOf(i)] : null);
  const filterOnly = offOnly && offIndices.length ? offIndices : null;
  const shown = only && filterOnly ? only.filter((i) => filterOnly.includes(i)) : filterOnly || only;
  const setNormalise = (on) => {
    setNormaliseOnSave(on);
    remember("pick.normalise", { on });
  };
  const offSuggestions = frames.length > 0 && !sameSet(selected, suggested);
  const picks = [...selected].sort((a, b) => a - b);
  // A pick clicked in the tray: the grid scrolls to it and the cursor lands on it.
  const find = (i) => {
    const cell = grid.current && grid.current.children[i];
    if (cell) cell.scrollIntoView({ block: "center", behavior: "smooth" });
    setFocus(i);
  };
  const unpick = (i) => choose((set) => { const next = new Set(set); next.delete(i); return next; });

  return html`<div class="stage">
    <${StageHead}
      title="pick candidates"
      count=${html`<span title=${KEYS}>${count} of ${frames.length} picked</span>${sizeSurvey &&
        html` <span class=${"size-chip" + (offIndices.length ? " warn" : "")}
                    title=${standing
                      ? `the character's height in ${count ? "the picks" : "every frame"}, against ${standing.name}'s ${standing.height} px`
                      : `the character's height in ${count ? "the picks" : "every frame"}, against their median of ${sizeSurvey.target} px`}>
          height ${sizeSurvey.min === sizeSurvey.max ? sizeSurvey.min : `${sizeSurvey.min}–${sizeSurvey.max}`} px${offIndices.length ? ` · ${offIndices.length} off size` : ""}${standing ? ` · ${standing.name} ${standing.height}` : ""}
        </span>`}`}
      folder=${stage.input}
      actions=${html`${offSuggestions && html`<button class="btn text"
            title="pick the frame each run would give up, and follow the knobs again"
            onClick=${backToSuggestions}>back to suggestions</button>`}
        <button class="btn tonal" disabled=${!count} onClick=${clear}>clear</button>`}
    />
    <div class="knobs">
      <${Switch} label="near-duplicates"
        title="end a run when the picture stops looking the same"
        checked=${knobs.unique}
        onChange=${(e) => setKnob("unique", e.currentTarget.checked)} />
      <${Select} label="keep" title="which frame of a run to keep"
        value=${knobs.pick} options=${["first", "middle", "sharpest"]}
        onChange=${(e) => setKnob("pick", e.currentTarget.value)} />
      <button type="button" class="btn text grouping-toggle" aria-label="run grouping"
        aria-expanded=${view.grouping && knobs.unique} disabled=${!knobs.unique}
        title=${knobs.unique ? "what ends a run" : "frames are not grouped into runs while near-duplicates is off"}
        onClick=${() => setView("grouping", !view.grouping)}>
        ${groupingSummary(knobs)} ${view.grouping && knobs.unique ? html`<${IconChevronUp} size="sm" />` : html`<${IconChevronDown} size="sm" />`}
      </button>
      ${Toolbar && html`<${Toolbar} frames=${frames} selected=${selected} setSelected=${choose} />`}
      <span class="grow"></span>
      <${Slider} label="size" title="thumbnail size" min="80" max="320"
        value=${zoom} onInput=${(e) => setView("zoom", Number(e.currentTarget.value))} />
      ${view.grouping && knobs.unique && html`<div class="knobs-more" role="group" aria-label="run grouping knobs">
        <${Slider} label="t" title="hash distance that ends a run" min="0" max="64"
          value=${knobs.threshold}
          onInput=${(e) => setKnob("threshold", Number(e.currentTarget.value))} />
        <${Select} label="compare" title="what each frame is measured against"
          value=${knobs.compare} options=${["last", "first", "all"]}
          onChange=${(e) => setKnob("compare", e.currentTarget.value)} />
        <${Switch} label="scenes" title="end a run on a scene cut"
          checked=${knobs.scenes}
          onChange=${(e) => setKnob("scenes", e.currentTarget.checked)} />
        <${NumberField} label="cut" title="histogram distance that counts as a cut"
          min="0" max="1" step="0.01" value=${knobs.scene_threshold}
          onInput=${(e) => setKnob("scene_threshold", Number(e.currentTarget.value))} />
      </div>`}
    </div>
    ${sizeSurvey && offIndices.length > 0 &&
      html`<div class="size-note" role="note">
        <${IconWarn} size="xl" />
        <div class="grow">${sizeAdvice(sizeSurvey, offIndices, scope, standing)}</div>
        <button type="button" class=${"size-chip filter" + (offOnly ? " on" : "")} aria-pressed=${offOnly}
                title="show only the frames that are off size" onClick=${() => setOffOnly(!offOnly)}>
          off size <b>${offIndices.length}</b>
        </button>
        <${Switch} label="normalise on save"
          title="after the picks are saved, edit opens on the normalise dialog for them"
          checked=${normaliseOnSave} onChange=${(e) => setNormalise(e.currentTarget.checked)} />
      </div>`}
    ${frames.length
      ? html`<div class="grid" ref=${grid} tabIndex="0" onKeyDown=${onGridKey}
                   title=${KEYS} style=${`--cell: ${zoom}px`}>
          ${frames.map(
            (frame, i) => html`<div key=${i}
              class=${cellClass(frame, selected.has(i), !!(marks && marks[i]), !!shown && !shown.includes(i))}
              tabIndex="-1"
              title=${`${frame.name} - run ${frame.group} of ${frame.group_size} - sharpness ${frame.sharpness}`}
              onClick=${(event) => onClick(event, i)}
              onDblclick=${() => {
                setFocus(i);
                setEnlarged(true);
              }}>
              <img loading="lazy" draggable="false" alt=${frame.name}
                   src=${api.pick.thumbUrl(i, Math.min(640, Math.round(zoom * 2)), stage.revision)} />
              <span class="badge">
                run ${frame.group} ×${frame.group_size} · ${fmt(frame.sharpness)}
              </span>
              <span class="mark" title="suggested, not picked"></span>
              ${selected.has(i) && html`<span class="cell-tick" aria-hidden="true"><${IconCheck} size="xs" stroke=${3} /></span>`}
              ${driftOf(i) && driftOf(i).off &&
                html`<span class="size-chip warn size-badge" title=${`${heights[i]} px against a median of ${sizeSurvey.target} px`}>
                  ${heights[i]} px · ${percent(driftOf(i).drift)}</span>`}
              ${marks && marks[i] && html`<span class="flag" title=${marks[i].title || ""}>${marks[i].text}</span>`}
              ${CellAction && html`<span class="cell-open"><${CellAction} index=${i} frame=${frame} /></span>`}
            </div>`
          )}
        </div>`
      : html`<${EmptyState} icon=${IconFilm} title="no frames found in this folder">Pick reads the PNGs in the set's folder; this
          one has none. Import frames or a video into the set.<//>`}
    ${frames.length > 0 && html`<${PicksTray} picks=${picks} frames=${frames} revision=${stage.revision} onFind=${find} onUnpick=${unpick}
      onSave=${save} saveLabel=${`save ${count || ""} ${count === 1 ? "pick" : "picks"}${onContinue ? " →" : ""}`}
      saveTitle=${onContinue ? "save the picks and go on to edit" : "save the picks"}
      drifts=${Object.fromEntries(offIndices.filter((i) => selected.has(i)).map((i) => [i, percent(driftOf(i).drift)]))}
      next=${onContinue
        ? normaliseOnSave && sizeSurvey
          ? `all picks at ${sizeSurvey.target} px, then edit`
          : "then edit: cut them out"
        : ""} />`}
    ${enlarged && focused
      ? html`<${Lightbox} src=${api.pick.frameUrl(focus, stage.revision)}
          caption=${focused.name + " - run " + focused.group + " of " +
            focused.group_size + " - sharpness " + focused.sharpness +
            "  (arrows step, space picks, esc closes)"}
          step=${(d) =>
            setFocus((f) => Math.max(0, Math.min(frames.length - 1, f + d)))}
          onToggle=${() => toggle(focus)}
          onClose=${() => setEnlarged(false)} />`
      : null}
  </div>`;
}

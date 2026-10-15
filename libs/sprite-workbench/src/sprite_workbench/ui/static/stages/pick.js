"use strict";

// The pick stage: the folder arrives measured; the selection leaves as a
// list of indices.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import * as api from "../api.js";
import { useBanner } from "../banner.js";
import { remember, remembered, useKnobs } from "../hooks.js";
import { StageHead } from "../chrome.js";
import { Lightbox, Select, Slider, Switch } from "../components.js";
import { tileInRow } from "../gridnav.js";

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

function cellClass(frame, isSelected, flagged, hidden) {
  return (
    "cell" +
    (isSelected ? " selected" : "") +
    (frame.suggested ? " suggested" : "") +
    (flagged ? " flagged" : "") +
    (hidden ? " hidden" : "")
  );
}

// A host page that embeds this stage may add to it; none of these is set when
// this is the whole page. `marks` puts a tag on frames ({index: {text, title}}),
// `only` shows just the frames listed (an array of indices, or null for all),
// and `Toolbar` is drawn between the knobs and the grid, handed the frames and
// the selection so it can change it.
export function PickStage({ stage, onSaved, marks = null, only = null, Toolbar = null }) {
  const [frames, setFrames] = useState([]);
  const [selected, setSelected] = useState(() => new Set());
  const [zoom, setZoomNow] = useState(() => remembered("pick.view", { zoom: 120 }).zoom);
  const setZoom = (value) => { setZoomNow(value); remember("pick.view", { zoom: value }); };
  const [enlarged, setEnlarged] = useState(false);
  const [focus, setFocus] = useState(0);
  const lastClicked = useRef(null);
  const grid = useRef(null);
  const showBanner = useBanner();

  // The knobs arrive with the frames and regroup them as they turn.
  const { knobs, set: setKnob, setKnobs, notify } = useKnobs(EMPTY_KNOBS, async (next) => {
    try {
      const data = await api.pick.group(next);
      setFrames(data.frames);
    } catch (error) {
      showBanner(error, true);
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
            sessionStorage.getItem("pick:" + data.folder) || "[]"
          );
          if (
            saved.length &&
            saved.length <= data.frames.length &&
            saved.every((i) => Number.isInteger(i) && i >= 0 && i < data.frames.length)
          ) {
            setSelected(new Set(saved));
          }
        } catch (error) {
          /* storage can be blocked; the picking matters more */
        }
      })
      .catch((error) => showBanner(error, true));
  }, []);

  useEffect(() => {
    try {
      sessionStorage.setItem(
        "pick:" + stage.input,
        JSON.stringify([...selected])
      );
    } catch (error) {
      /* a selection that will not persist is a disappointment, not a stop */
    }
  }, [selected, stage.input]);

  const toggle = (i) =>
    setSelected((set) => {
      const next = new Set(set);
      next.has(i) ? next.delete(i) : next.add(i);
      return next;
    });

  const onClick = (event, i) => {
    if (event.shiftKey && lastClicked.current !== null) {
      const lo = Math.min(lastClicked.current, i);
      const hi = Math.max(lastClicked.current, i);
      setSelected((set) => {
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
  const drawn = (i) => !only || only.includes(i);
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
    } else if (event.key === "l" || event.key === "L") {
      setEnlarged(true);
    }
  };

  useEffect(() => {
    const cell = grid.current && grid.current.children[focus];
    if (cell) cell.focus({ preventScroll: false });
  }, [focus]);

  const useSuggestions = () =>
    setSelected(
      new Set(frames.filter((frame) => frame.suggested).map((frame) => frame.index))
    );

  const save = async () => {
    try {
      const data = await api.pick.save([...selected].sort((a, b) => a - b));
      showBanner(`written to ${data.output} (${data.written} frames)`);
      if (onSaved) onSaved();
    } catch (error) {
      showBanner(error, true);
    }
  };

  const count = selected.size;
  const focused = frames[focus];

  return html`<div class="stage">
    <${StageHead}
      title="pick candidates"
      count=${`${count} of ${frames.length} selected`}
      folder=${stage.input}
      actions=${html`<button class="btn tonal" title="keep the frame each run would give up"
            disabled=${!frames.length} onClick=${useSuggestions}>
          use suggestions
        </button>
        <button class="btn tonal" disabled=${!count}
                onClick=${() => setSelected(new Set())}>clear</button>
        <button class="btn filled" disabled=${!count} onClick=${save}>
          save ${count || ""} ${count === 1 ? "pick" : "picks"}
        </button>`}
    />
    <div class="knobs">
      <${Switch} label="near-duplicates"
        title="end a run when the picture stops looking the same"
        checked=${knobs.unique}
        onChange=${(e) => setKnob("unique", e.currentTarget.checked)} />
      <${Slider} label="t" title="hash distance that ends a run" min="0" max="64"
        value=${knobs.threshold}
        onInput=${(e) => setKnob("threshold", Number(e.currentTarget.value))} />
      <${Select} label="compare" title="what each frame is measured against"
        value=${knobs.compare} options=${["last", "first", "all"]}
        onChange=${(e) => setKnob("compare", e.currentTarget.value)} />
      <${Select} label="keep" title="which frame of a run to keep"
        value=${knobs.pick} options=${["first", "middle", "sharpest"]}
        onChange=${(e) => setKnob("pick", e.currentTarget.value)} />
      <${Switch} label="scenes" title="end a run on a scene cut"
        checked=${knobs.scenes}
        onChange=${(e) => setKnob("scenes", e.currentTarget.checked)} />
      <label class="knob" title="histogram distance that counts as a cut">cut
        <input type="number" class="select number" min="0" max="1" step="0.01"
               value=${knobs.scene_threshold}
               onInput=${(e) =>
                 setKnob("scene_threshold", Number(e.currentTarget.value))} />
      </label>
      <span class="grow"></span>
      <${Slider} label="size" title="thumbnail size" min="80" max="320"
        value=${zoom} onInput=${(e) => setZoom(Number(e.currentTarget.value))} />
    </div>
    ${Toolbar && html`<${Toolbar} frames=${frames} selected=${selected} setSelected=${setSelected} />`}
    <p class="hint">arrows move · space or click picks · shift-click
      takes a range · l or double-click enlarges</p>
    ${frames.length
      ? html`<div class="grid" ref=${grid} tabIndex="0" onKeyDown=${onGridKey}
                   style=${`--cell: ${zoom}px`}>
          ${frames.map(
            (frame, i) => html`<div key=${i}
              class=${cellClass(frame, selected.has(i), !!(marks && marks[i]), !!only && !only.includes(i))}
              tabIndex="-1"
              title=${frame.name + " - sharpness " + frame.sharpness}
              onClick=${(event) => onClick(event, i)}
              onDblclick=${() => {
                setFocus(i);
                setEnlarged(true);
              }}>
              <img loading="lazy" draggable="false" alt=${frame.name}
                   src=${api.pick.thumbUrl(i, Math.min(640, Math.round(zoom * 2)))} />
              <span class="badge">
                #${frame.group} x${frame.group_size} ${fmt(frame.sharpness)}
              </span>
              <span class="mark">auto</span>
              ${marks && marks[i] && html`<span class="flag" title=${marks[i].title || ""}>${marks[i].text}</span>`}
            </div>`
          )}
        </div>`
      : html`<div class="empty">no frames found in this folder</div>`}
    ${enlarged && focused
      ? html`<${Lightbox} src=${api.pick.frameUrl(focus)}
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

"use strict";

// The process stage: remove-background's knobs with every frame's cutout
// drawn under them. Each thumbnail is one request that carries its cost
// back in headers -- the key colour used and the share it took -- so the
// badge under a frame says what the key did to it. Save runs the real
// writer, so cutouts/<name>/ lands exactly as the command would write it.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { folderName, html } from "../html.js";
import { getJson, postJson } from "../api.js";
import {
  Lightbox,
  NumberField,
  Slider,
  Switch,
  TextField,
  useBanner,
  useDebounced,
} from "../components.js";

const DEFAULTS = {
  color: "",
  tolerance: 12,
  soft: 0,
  despill: false,
  everywhere: false,
  border: 1,
};

// The same two thresholds remove-background's own summary advises on.
const NOTHING_CLEARED = 0.001;
const EVERYTHING_CLEARED = 0.99;

function knobQuery(knobs, extra = {}) {
  const params = new URLSearchParams({
    color: knobs.color,
    tolerance: String(knobs.tolerance),
    soft: String(knobs.soft),
    despill: knobs.despill ? "true" : "false",
    everywhere: knobs.everywhere ? "true" : "false",
    border: String(knobs.border),
    ...extra,
  });
  return params.toString();
}

function pct(share) {
  return `${Math.round(share * 100)}%`;
}

export function ProcessStage({ stage, onSaved }) {
  const [frames, setFrames] = useState([]);
  const [knobs, setKnobs] = useState(DEFAULTS);
  const [results, setResults] = useState({});
  const [zoom, setZoom] = useState(120);
  const [enlarged, setEnlarged] = useState(false);
  const [focus, setFocus] = useState(0);
  const [failed, setFailed] = useState(null);
  const generation = useRef(0);
  const [banner, showBanner] = useBanner();

  useEffect(() => {
    getJson("/process/frames.json")
      .then((data) => setFrames(data.frames))
      .catch((error) => showBanner(String(error), true));
  }, []);

  // Every knob change keys every frame again. A generation counter drops
  // answers to a question that is no longer being asked, and the pictures
  // they would have replaced are released rather than leaked.
  const rekey = useDebounced((next, list) => {
    const mine = ++generation.current;
    setFailed(null);
    list.forEach(async (frame) => {
      try {
        const query = knobQuery(next, { w: String(Math.min(640, Math.round(zoom * 2))) });
        const response = await fetch(`/process/thumb/${frame.index}?${query}`);
        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.error || response.statusText);
        }
        const blob = await response.blob();
        if (mine !== generation.current) return;
        const url = URL.createObjectURL(blob);
        const color = response.headers.get("X-Key-Color");
        const cleared = Number(response.headers.get("X-Cleared"));
        setResults((old) => {
          const was = old[frame.index];
          if (was) URL.revokeObjectURL(was.url);
          return { ...old, [frame.index]: { url, color, cleared } };
        });
      } catch (error) {
        if (mine === generation.current) setFailed(String(error));
      }
    });
  }, 250);

  useEffect(() => {
    if (frames.length) rekey(knobs, frames);
  }, [frames]);

  const set = (name, value) => {
    const next = { ...knobs, [name]: value };
    setKnobs(next);
    rekey(next, frames);
  };

  const save = async () => {
    try {
      const data = await postJson("/process/save", knobs);
      showBanner(
        `written to ${data.output} (${data.written} cutouts, ${pct(data.cleared)} cleared)`
      );
      if (onSaved) onSaved();
    } catch (error) {
      showBanner(String(error), true);
    }
  };

  const onGridKey = (event) => {
    if (enlarged) return;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      const step = event.key === "ArrowLeft" ? -1 : 1;
      setFocus((f) => Math.max(0, Math.min(frames.length - 1, f + step)));
    } else if (event.key === "l" || event.key === "L" || event.key === "Enter") {
      setEnlarged(true);
    }
  };

  const done = frames.filter((frame) => results[frame.index]).length;
  const shares = frames.map((frame) => results[frame.index]?.cleared).filter(
    (share) => share !== undefined
  );
  const overall = shares.length
    ? shares.reduce((sum, share) => sum + share, 0) / shares.length
    : null;
  const complete = frames.length > 0 && done === frames.length;
  const notes = [];
  if (complete && Math.max(...shares) < NOTHING_CLEARED) {
    notes.push(
      "almost nothing matched. Check the colour, or raise tolerance if the " +
        "background is not perfectly flat."
    );
  } else if (complete && Math.min(...shares) > EVERYTHING_CLEARED) {
    notes.push("almost everything matched, so the subject went with the background. Lower tolerance.");
  }
  if (failed) notes.push(failed);
  const focused = frames[focus];
  const focusedResult = focused && results[focused.index];

  return html`<div class="stage">
    <div class="stage-head">
      <span class="stage-title">remove background</span>
      <span class="count">
        ${frames.length
          ? complete
            ? `${frames.length} frames keyed · ${pct(overall)} cleared on average`
            : `keying ${done} of ${frames.length}…`
          : "nothing to key"}
      </span>
      <span class="subtitle" title=${stage.input}>${folderName(stage.input)}</span>
      <span class="grow"></span>
      <div class="actions">
        <button class="btn filled" disabled=${!frames.length} onClick=${save}>
          save cutouts
        </button>
      </div>
    </div>
    <div class="knobs">
      <${TextField} label="colour"
        title="background colour to remove: #rrggbb, a colour name, or r,g,b; empty samples each frame's own border"
        value=${knobs.color} placeholder="sampled"
        onInput=${(e) => set("color", e.currentTarget.value)} />
      <${NumberField} label="tolerance"
        title="how far a channel may stray from the colour and still be erased"
        min="0" value=${knobs.tolerance}
        onInput=${(e) => set("tolerance", Number(e.currentTarget.value))} />
      <${NumberField} label="soft"
        title="fade, rather than erase, over this much further -- what an anti-aliased outline needs"
        min="0" value=${knobs.soft}
        onInput=${(e) => set("soft", Number(e.currentTarget.value))} />
      <${Switch} label="despill" title="take the key colour out of faded edge pixels"
        checked=${knobs.despill}
        onChange=${(e) => set("despill", e.currentTarget.checked)} />
      <${Switch} label="everywhere"
        title="remove matching pixels anywhere, not just those reachable from the edge"
        checked=${knobs.everywhere}
        onChange=${(e) => set("everywhere", e.currentTarget.checked)} />
      <${NumberField} label="border"
        title="how many pixels deep to sample the background from"
        min="1" value=${knobs.border}
        onInput=${(e) => set("border", Number(e.currentTarget.value))} />
      <span class="grow"></span>
      <${Slider} label="size" title="thumbnail size" min="80" max="320"
        value=${zoom} onInput=${(e) => setZoom(Number(e.currentTarget.value))} />
    </div>
    ${notes.length
      ? html`<div class="notes">
          ${notes.map((note) => html`<div class="note">note: ${note}</div>`)}
        </div>`
      : null}
    <p class="hint">arrows move · l or double-click enlarges the cutout</p>
    ${frames.length
      ? html`<div class="grid" tabIndex="0" onKeyDown=${onGridKey}
                   style=${`--cell: ${zoom}px`}>
          ${frames.map((frame) => {
            const result = results[frame.index];
            return html`<div key=${frame.index}
              class=${"cell cut" + (result ? "" : " pending")}
              tabIndex="-1"
              title=${frame.name + (result ? ` - ${result.color}, ${pct(result.cleared)} cleared` : "")}
              onClick=${() => setFocus(frame.index)}
              onDblclick=${() => {
                setFocus(frame.index);
                setEnlarged(true);
              }}>
              ${result
                ? html`<img draggable="false" alt=${frame.name} src=${result.url} />`
                : html`<div class="empty">…</div>`}
              <span class="badge">
                ${result ? `${result.color} · ${pct(result.cleared)}` : "keying…"}
              </span>
            </div>`;
          })}
        </div>`
      : html`<div class="empty">no frames found in this folder</div>`}
    ${enlarged && focused
      ? html`<${Lightbox} src=${"/process/frame/" + focused.index + "?" + knobQuery(knobs)}
          caption=${focused.name +
            (focusedResult
              ? ` - ${focusedResult.color}, ${pct(focusedResult.cleared)} cleared`
              : "") +
            "  (arrows step, esc closes)"}
          step=${(d) =>
            setFocus((f) => Math.max(0, Math.min(frames.length - 1, f + d)))}
          onClose=${() => setEnlarged(false)} />`
      : null}
    ${banner}
  </div>`;
}

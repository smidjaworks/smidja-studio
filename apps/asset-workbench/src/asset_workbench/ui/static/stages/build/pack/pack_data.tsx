// The pack page's third view: what the atlas will carry for each frame -- where it sits on the
// sheet, and the pivot, boxes and points set in edit (anchors.py). Read from the layout, so it
// is what a save writes. Props only.

import type { JSX } from "preact";
import type { Layout, LayoutDrift, LayoutFrame } from "./pack_model.js";
import { t, tx, tw } from "../../../lib/i18n.js";

type AnchorBox = Schema<"AnchorBox">;

// A box as the atlas holds it: `x, y, w, h`, or a shape's name with its box or its corners.
const list = (value: AnchorBox | number[] | undefined): string => {
  if (!value) return t("none");
  if (Array.isArray(value)) return value.join(", ");
  if ("points" in value) return `${t("polygon")} · ${value.points.map((corner) => corner.join(",")).join(" ")}`;
  return `${tw(value.shape)} · ${value.box.join(", ")}`;
};

// How the set's heights drift, in one line: the frames the survey flagged, or nothing.
function driftNote(drift: LayoutDrift | undefined): string | null {
  if (!drift || !drift.off.length) return null;
  const [first] = drift.off;
  if (drift.off.length === 1) {
    const by = Math.abs(first.height - first.median);
    return first.height < first.median
      ? t("frame {n} is {by} px shorter than its neighbours", { n: first.index + 1, by })
      : t("frame {n} is {by} px taller than its neighbours", { n: first.index + 1, by });
  }
  return t("{n} frames stand off the set's {median} px", { n: drift.off.length, median: drift.median });
}

type FrameDataProps = { layout: Layout; on: boolean; name: string; onTurnOn: () => void };

export function FrameData({ layout, on, name, onTurnOn }: FrameDataProps): JSX.Element {
  if (!on) {
    return (
      <div class="frame-data">
        <p class="panel-hint">{t("frame data is off: the atlas carries only each frame's place on the sheet.")}</p>
        <button type="button" class="btn tonal small" onClick={onTurnOn}>{t("write frame data")}</button>
      </div>
    );
  }
  const note = driftNote(layout.drift);
  return (
    <div class="frame-data">
      <div class="frame-data-head">
        <span class="size-chip">{name}.json</span>
        <span class="panel-hint">{tx("written next to the png · each frame's anchors sit under its {data}", { data: <code>data</code> })}</span>
        {note && <span class="size-chip warn grow-end" title={t("the character's height, frame to frame")}>{note}</span>}
      </div>
      <table class="data-table" aria-label={t("frame data")}>
        <thead><tr><th>{t("sprite")}</th><th>{t("rect")}</th><th>{t("pivot")}</th><th>{t("hurtbox")}</th><th>{t("hitbox")}</th><th>{t("points")}</th></tr></thead>
        <tbody>
          {layout.frames.map((frame) => <FrameDataRow key={frame.index} frame={frame} />)}
        </tbody>
      </table>
      <p class="panel-hint">{tx("Pivots and boxes are in each frame's own pixels, before any trim (take away {offset} to find one inside the sheet's rect). A frame with no anchors takes the first that has some; a set with none gets a pivot at the bottom centre.",
        { offset: <code>source.offset</code> })}</p>
    </div>
  );
}

// One frame's row: its name, its rect on the sheet and the anchors set in edit.
function FrameDataRow({ frame }: { frame: LayoutFrame }): JSX.Element {
  const data = frame.data || {};
  return (
    <tr>
      <td>{frame.name}</td>
      <td>{frame.x}, {frame.y}, {frame.w}, {frame.h}</td>
      <td>{list(data.pivot)}</td>
      <td>{list(data.hurtbox)}</td>
      <td class={data.hitbox ? "" : "none"}>{list(data.hitbox)}</td>
      <td class={data.points ? "" : "none"}>{data.points ? Object.keys(data.points).join(", ") : t("none")}</td>
    </tr>
  );
}

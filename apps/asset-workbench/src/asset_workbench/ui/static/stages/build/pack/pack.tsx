// The sheet page: pack-sprites' knobs in a settings card, the sheet drawn
// in a preview card beside it. The layout is recomputed as the knobs turn;
// Save runs the real writer, so the sheet and atlas land exactly as the
// command would have written them -- and, when an engine is ticked, the
// file that engine loads directly beside them (pack-sprites --export).
// The saved sheet's named animations are made in the same card ("animations"):
// they live in its atlas, and the engine files carry every one of them.
// Other frame sets may join the sheet after the open set's frames (a character's idle, run
// and attack on one atlas, canvas C2), each bringing an animation named in its row; so may one
// picture (sheet canvas 2026-11-03, M3: pack_picture.tsx). The frames themselves drag into another
// order on the sheet preview (F2a: pack_cells.tsx). Both cards keep one height, the window's below
// the page head: the settings scroll inside theirs, save at its foot, and the preview fits the sheet
// (TODO canvas 2026-11-20, S2).
//
// This module is the page's entry and holds what is open: the view, the saves, the sets joining
// (pack_sets.ts). What it sends and draws without state is pack_model.ts's; the reads are
// pack_state.ts's; the cards are pack_sets_card.tsx, pack_settings.tsx and pack_preview.tsx.

import type { JSX } from "preact";
import { useRef, useState } from "../../../vendor/hooks.module.js";
import { useBanner, ACTION_TOAST_MS } from "../../../ui/banner.js";
import { useAction } from "../../../ui/action.js";
import { setOfFolder } from "../../../lib/format.js";
import * as api from "../api.js";
import { StageHead } from "../chrome.js";
import { usePackCells } from "./pack_cells.js";
import { usePackLayout, useSavedAnimations } from "./pack_state.js";
import { useSheetSets } from "./pack_sets.js";
import { SetsCard } from "./pack_sets_card.js";
import { AnimationsLine, AtlasSettings, ExportSettings, SnapSettings } from "./pack_settings.js";
import { PreviewCard } from "./pack_preview.js";
import { cellSizes, gridCells, joinedBody, payload, rowName } from "./pack_model.js";
import type { Joining, Layout, PackKnobs } from "./pack_model.js";
import { t, tn } from "../../../lib/i18n.js";

// The clip lane runs the sheet with the same knobs.
export { DEFAULTS, payload } from "./pack_model.js";

type PackStageProps = {
  stage: { input: string; count: number; revision?: string };
  // The open sheet's name, which a save says, so it is never written to another one.
  sheet?: string;
  onSaved?: () => void;
  // The host's "assign to catalog…" for the saved sheet; left out where it is not offered.
  onAssign?: () => void;
  startView?: string;
};

type Saved = Answer<"saveSheet">;
// Where a save leads: the catalog, or the sheet's animations.
type Onward = { onAssign?: () => void; onAnimate: () => void };

// What a save wrote, in a sentence: the files, why there is no library copy (the server's note),
// the catalog slots it filled, and the animations that lost frames.
function savedLine(data: Saved): string {
  const also = (data.exports || []).map((e: { file: string }) => e.file);
  const filled = data.slots_filled || 0;
  return t("written to {output} and {atlas}", { output: data.output, atlas: data.atlas }) +
    (also.length ? t(", with {files}", { files: also }) : "") +
    (data.note ? ` (${data.note})` : "") +
    (filled ? tn(filled, "; {n} catalog slot built from this set now shows it", "; {n} catalog slots built from this set now show it") : "") +
    (data.changed.length ? t("; frames these animations played are gone, check them: {names}", { names: data.changed }) : "");
}

// The way on the toast offers (it holds one): the catalog, unless the save filled its slots
// already or the host does not offer it; then the sheet's animations.
function onwardOf(data: Saved, { onAssign, onAnimate }: Onward) {
  return onAssign && !data.slots_filled
    ? { label: t("assign to catalog…"), onClick: onAssign }
    : { label: t("make an animation →"), onClick: onAnimate };
}

// The saves: each writes the sheet, its atlas and the exports, and counts, so the animations
// read the sheet anew after each one.
type Shown = { revision?: string; sheet?: string };

function usePackSave(knobs: PackKnobs, joining: { current: Joining }, shown: Shown, onward: Onward, onSaved?: () => void) {
  const showBanner = useBanner();
  const [saves, setSaves] = useState(0);
  const { busy, run } = useAction();
  const onDone = (data: Saved) => {
    // Lost frames are an error and stay; a plain save's toast stays long enough to take its way on.
    if (data.changed.length) showBanner.error(savedLine(data));
    else showBanner.done(savedLine(data), { action: onwardOf(data, onward), ms: ACTION_TOAST_MS });
    setSaves((n) => n + 1);
    if (onSaved) onSaved();
  };
  const save = () => run(() => api.pack.save({ ...payload(knobs), ...joinedBody(joining.current), ...shown }), { onDone });
  return { saves, save, busy };
}

// The room a snapped sheet is enlarged into.
const SNAP_ROOM = { width: 600, height: 240 };

// The sheet as the preview draws it: snapped or not, a snapped (small) sheet drawn a whole
// number of times larger so its pixels show, and the grid of its cells.
function sheetPicture(layout: Layout | null, knobs: PackKnobs) {
  const snapped = layout && layout.pixel_snap;
  const sheet = layout && layout.sheet;
  const zoom = snapped && snapped.size > 1 && sheet
    ? Math.max(1, Math.floor(Math.min(SNAP_ROOM.width / sheet.width, SNAP_ROOM.height / sheet.height))) : 1;
  return { snapped, sheet, zoom, cells: gridCells(sheet, knobs) };
}

// Each joined set's frames on the preview, tinted as its row, while other sets are on the sheet.
function regionsOf(layout: Layout | null, hasJoined: boolean) {
  const spans = layout && layout.sets;
  return layout && layout.sheet && hasJoined && spans
    ? layout.frames.map((frame, i) => ({ frame, at: spans.findIndex((span) => i >= span.first && i < span.first + span.count) }))
    : [];
}

// What a save gives an animation: every set the sheet has none for (by its name).
function toMakeOf(sets: ReturnType<typeof useSheetSets>, name: string, animations: string[] | null): string[] {
  const joined = sets.joined;
  return joined.length > 0 && animations !== null
    ? [sets.own.trim() || name, ...joined.map((row) => row.animation.trim() || rowName(row))].filter((a) => !animations.includes(a))
    : [];
}

export function PackStage({ stage, sheet: sheetName, onSaved, onAssign, startView = "sheet" }: PackStageProps): JSX.Element {
  // The preview card shows the sheet, plays it through its atlas, lists its frame data,
  // or makes the saved sheet's animations.
  const [view, setView] = useState(startView);
  const joining = useRef<Joining>({ joined: [], own: "", ownAt: 0, order: {}, leftOut: {} });
  const sheetImg = useRef<HTMLImageElement | null>(null);
  const { knobs, set, notify, layout, preview, snapPair } = usePackLayout(joining);
  const { saves, save, busy } = usePackSave(knobs, joining, { revision: stage.revision, sheet: sheetName }, { onAssign, onAnimate: () => setView("animations") }, onSaved);
  const sets = useSheetSets(joining, () => notify(knobs), saves);
  const saved = useSavedAnimations(saves, view === "animations");
  const exporting = knobs.exports.length;
  const name = setOfFolder(stage.input).name || "sheet";
  const { snapped, sheet, zoom, cells } = sheetPicture(layout, knobs);
  const count = layout ? layout.source.count : stage.count;
  // The frames dragged on the sheet into another order (F2a), in the sheet view.
  const cellDrag = usePackCells({
    layout, cells, imgRef: sheetImg, disabled: view !== "sheet" || !preview,
    onOrder: (setName, files) => sets.changeOrder({ ...joining.current.order, [setName as string]: files }),
    onLeaveOut: (setName, file) => sets.leaveOut(setName, file),
  });

  return (
    <div class="stage">
      <StageHead title={t("sheet")} count={tn(count, "{n} sprite", "{n} sprites")} folder={stage.input} />
      <div class="cards pack-cards">
        <div class="card pack-settings">
          <div class="pack-settings-body">
            <SetsCard sets={sets} name={name} own={stage.count} count={count} exporting={exporting > 0} />
            <AtlasSettings knobs={knobs} set={set} sizes={cellSizes(layout && layout.frames)} />
            <SnapSettings knobs={knobs} set={set} snapped={snapped} />
            <ExportSettings knobs={knobs} set={set} />
            <AnimationsLine animations={saved.animations} toMake={toMakeOf(sets, name, saved.animations)} name={name}
              onEdit={view !== "animations" ? () => setView("animations") : null} />
          </div>
          <button type="button" class="btn filled" disabled={!layout || busy} aria-busy={busy} onClick={save}>
            {exporting ? tn(exporting, "save sheet + {n} export", "save sheet + {n} exports") : t("save sheet")}
          </button>
        </div>
        <PreviewCard view={view} onView={setView} layout={layout} preview={preview} snapPair={snapPair}
          revision={saved.revision} onAnimationsSaved={() => { saved.read(); if (onSaved) onSaved(); }}
          frameData={knobs.frame_data} onFrameData={() => set("frame_data", true)} name={name}
          picture={{ sheet, imgRef: sheetImg, zoom, pixelated: !!(snapped && snapped.size > 1), cells, regions: regionsOf(layout, sets.joined.length > 0), overlay: cellDrag.overlay }}
          cellDrag={cellDrag} onFileOrder={() => sets.changeOrder({})} onBringBack={() => sets.leaveOut(null)} />
      </div>
    </div>
  );
}

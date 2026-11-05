// The build page's sheets (build.tsx): the start with no sets, the import sheet, and what
// "this set" opens (remove, add to catalog, edit with a pipeline, mirrored copy).

import type { JSX } from "preact";
import { ImportSheet } from "./framesource.js";
import { MirrorSheet } from "./mirror.js";
import { FrameEditSheet } from "./frame_edit.js";
import { RemoveSheet } from "../../shared/removeset.js";
import { AssignDialog } from "../../shared/assign_dialog.js";
import { plural } from "../../lib/format.js";
import { EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import type { BuildState } from "./build_setbar.js";
import type { BuildBase } from "./build.js";
import { t, tn } from "../../lib/i18n.js";

// Nothing to build from yet: three ways to get frames, none of them needing the make half.
export function StartBuild({ build }: { build: BuildBase }): JSX.Element {
  const { sheets, props } = build;
  return (
    <>
      <EmptyState className="start-build" icon={IconFilm} title={t("start with some frames")}
        action={<div class="start-doors">
          <button class="btn filled" onClick={() => sheets.setImporting("folder")}>{t("from a folder of images")}</button>
          <button class="btn filled" onClick={() => sheets.setImporting("video")}>{t("from a video")}</button>
          <button class="btn tonal" onClick={props.onNewSet}>{t("from your renders")}</button>
        </div>}>{t("Import a folder of images or a video, or build a set from the renders you kept.")}</EmptyState>
      <ImportFor build={build} />
    </>
  );
}

// The import sheet, when one is open; the set it makes is opened on pick.
export function ImportFor({ build }: { build: BuildBase }): JSX.Element | null {
  const { sheets, state, showBanner, reread, props } = build;
  if (!sheets.importing || !state) return null;
  const taken = new Set(state.sets.map((set) => set.name));
  return (
    <ImportSheet source={sheets.importing as "folder" | "video"} sets={taken} /* the doors are folder and video */
      onClose={() => sheets.setImporting(null)}
      onDone={(result) => {
        sheets.setImporting(null);
        showBanner.done(`imported ${result.name}: ${plural(result.frames.length, "frame")}` +
          (result.notes.length ? ` · ${result.notes.join("; ")}` : ""));
        reread();
        if (props.name !== "pick" && props.onStart) props.onStart("pick");
      }} />
  );
}

// The sheets "this set" opens: remove, add to catalog, edit with a pipeline, mirrored copy.
export function SetSheets({ build, state }: { build: BuildBase; state: BuildState }): JSX.Element {
  const { sheets, showBanner, reread } = build;
  const active = state.active || ""; // the sheets open only on an open set
  const taken = new Set(state.sets.map((set) => set.name));
  const activeSet = state.sets.find((set) => set.name === state.active);
  return (
    <>
      {sheets.removing && <RemoveSheet sets={[{ name: sheets.removing }]} onClose={() => sheets.setRemoving(null)}
        onDone={(results) => {
          const [result] = results as { name: string }[]; // one answer per set, each naming it
          sheets.setRemoving(null);
          showBanner.done(t("removed {name} and its picks, cutouts, sheet and animations", { name: result.name }));
          reread();
        }} />}
      {sheets.assigning && <AssignDialog entry={sheets.assigning} onClose={() => sheets.setAssigning(null)}
        onDone={(slots) => { sheets.setAssigning(null); showBanner.done(tn(slots.length, "assigned to {n} slot in the catalog", "assigned to {n} slots in the catalog")); }} />}
      {sheets.isQwenEditing && <FrameEditSheet set={active} count={(activeSet && activeSet.count) || 0} taken={taken}
        onBanner={showBanner} onClose={() => sheets.setQwenEditing(false)}
        onMade={(built) => {
          sheets.setQwenEditing(false);
          showBanner.done(tn(built.frames.length, "made {name}: {n} frame edited from {from}; {from} is unchanged",
            "made {name}: {n} frames edited from {from}; {from} is unchanged", { name: built.name, from: active }));
          reread();
        }} />}
      {sheets.isMirroring && <MirrorSheet set={active} taken={taken}
        onClose={() => sheets.setMirroring(false)}
        onDone={(result) => {
          sheets.setMirroring(false);
          showBanner.done(t("made {name}: {n} frames mirrored from {from}", { name: result.name, n: result.frames.length, from: result.source!.set })); // a mirror names its set
          reread();
        }} />}
    </>
  );
}

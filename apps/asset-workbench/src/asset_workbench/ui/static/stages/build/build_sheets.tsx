// The build page's sheets (build.tsx): the start with no sets, the import sheet, and what
// "this set" opens (rename, remove, add to catalog, edit with a pipeline, mirrored copy).

import type { JSX } from "preact";
import { ImportSheet } from "./framesource.js";
import { MirrorSheet, mirroredLine } from "../../shared/mirror_sheet.js";
import { RemoveSheet, removedLine } from "../../shared/removeset.js";
import { RenameSetDialog, renamedLine } from "../../shared/renameset.js";
import { AssignDialog, assignedLine } from "../../shared/assign_dialog.js";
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
          <button class="btn filled" onClick={() => sheets.open("importing", "folder")}>{t("from a folder of images")}</button>
          <button class="btn filled" onClick={() => sheets.open("importing", "video")}>{t("from a video")}</button>
          <button class="btn tonal" onClick={props.onNewSet}>{t("from your renders")}</button>
        </div>}>{t("Import a folder of images or a video, or build a set from the renders you kept.")}</EmptyState>
      <ImportFor build={build} />
    </>
  );
}

// The import sheet, when one is open; the set it makes is opened on pick.
export function ImportFor({ build }: { build: BuildBase }): JSX.Element | null {
  const { sheets, state, showBanner, reread, props } = build;
  const { importing } = sheets.is;
  if (!importing || !state) return null;
  const taken = new Set(state.sets.map((set) => set.name));
  return (
    <ImportSheet source={importing as "folder" | "video"} sets={taken} /* the doors are folder and video */
      onClose={() => sheets.close("importing")}
      onDone={(result) => {
        sheets.close("importing");
        showBanner.done(tn(result.frames.length, "imported {name}: {n} frame", "imported {name}: {n} frames", { name: result.name }) +
          (result.notes.length ? ` · ${result.notes.join("; ")}` : ""));
        reread();
        if (props.name !== "pick" && props.onStart) props.onStart("pick");
      }} />
  );
}

// The sheets "this set" opens: rename, remove, add to catalog, edit with a pipeline, mirrored copy.
export function SetSheets({ build, state }: { build: BuildBase; state: BuildState }): JSX.Element {
  const { sheets, showBanner, reread } = build;
  const active = state.active || ""; // the sheets open only on an open set
  const taken = new Set(state.sets.map((set) => set.name));
  const { removing, assigning, mirroring } = sheets.is;
  const renamingSet = state.sets.find((set) => set.name === sheets.is.renaming);
  return (
    <>
      {renamingSet && <RenameSetDialog set={{ name: renamingSet.name, count: renamingSet.count }} onClose={() => sheets.close("renaming")}
        onDone={(result) => { sheets.close("renaming"); showBanner.done(renamedLine(result)); reread(); }} />}
      {removing && <RemoveSheet sets={[{ name: removing }]} onClose={() => sheets.close("removing")}
        onDone={(results) => { sheets.close("removing"); showBanner.done(removedLine(results)); reread(); }} />}
      {assigning && <AssignDialog entry={assigning} onClose={() => sheets.close("assigning")}
        onDone={(slots) => { sheets.close("assigning"); showBanner.done(assignedLine(slots)); }} />}
      {mirroring && <MirrorSheet set={active} taken={taken}
        onClose={() => sheets.close("mirroring")}
        onDone={(result) => { sheets.close("mirroring"); showBanner.done(mirroredLine(result)); reread(); }} />}
    </>
  );
}

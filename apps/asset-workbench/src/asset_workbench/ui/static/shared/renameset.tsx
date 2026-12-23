// "Rename set…" (canvas 2026-11-16, NA): a new name for a frame set, and what moves with it, read
// from the footprint routes as the remove dialog reads them. The set bar asks it for the open set;
// the frame sets place for any set, in its own project. A footage folder keeps its name, so
// neither offers it there.

import type { JSX } from "preact";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { NameDialog } from "./name_dialog.js";
import { SET_NAME_MAX } from "./replace_set.js";
import { t, tn } from "../lib/i18n.js";

type Footprint = Answer<"frameSetFootprint">;
// The answer of either route: the place's names no sets, the set bar's does.
export type RenamedSet = Answer<"renameFrameSetIn">;

// A set to rename: the open project's when it names no `project` (its folder).
type SetRef = { name: string; count: number; project?: string | null };

const footprint = ({ name, project }: SetRef): Promise<Footprint> =>
  (project ? api.framesets.footprint(project, name) : api.build.footprint(name));
const renameOne = ({ name, project }: SetRef, to: string): Promise<RenamedSet> =>
  (project ? api.framesets.rename(project, name, to) : api.build.rename(name, to));

// What the stages wrote for it, in words: "picks, cutouts, the sheet, its animations".
function outputsLine(found: Footprint): string {
  const parts = [
    found.versions > 0 && t("versions"),
    found.cutouts > 0 && t("cutouts"),
    found.sheets > 0 && t("the sheet"),
    found.animations > 0 && t("its animations"),
    found.scenes > 0 && t("the composed scene"),
    found.pictures > 0 && t("added pictures"),
  ].filter(Boolean);
  return parts.join(", ");
}

// The lines of what moves with the set: always its frames and history, the rest when there is any.
function movesOf(found: Footprint): string[] {
  const outputs = outputsLine(found);
  const used = found.used_by;
  return [
    t("the frames and frameset.json"),
    outputs,
    used.length ? tn(used.length, "{n} catalog link ({names})", "{n} catalog links ({names})", { names: used.join(", ") }) : "",
    found.joined_into.length ? tn(found.joined_into.length, "{n} other sheet that joins it", "{n} other sheets that join it") : "",
    found.made_from.length ? tn(found.made_from.length, "{n} set made from it", "{n} sets made from it") : "",
    t("where its frames came from (history)"),
  ].filter(Boolean);
}

// The list under the name field; "counting…" while the footprint is read.
function MovesWithIt({ found }: { found: Footprint | null }): JSX.Element {
  return (
    <div class="rename-moves">
      <div class="card-label">{t("moves with it")}</div>
      {found === null
        ? <p class="hint">{t("counting…")}</p>
        : <ul>{movesOf(found).map((line) => <li key={line}>{line}</li>)}</ul>}
      <p class="hint">{t("A footage set is your own folder and keeps its name.")}</p>
    </div>
  );
}

type RenameSetDialogProps = { set: SetRef; onClose: () => void; onDone: (renamed: RenamedSet) => void };

export function RenameSetDialog({ set, onClose, onDone }: RenameSetDialogProps): JSX.Element {
  const showBanner = useBanner();
  const [found] = useAnswer(() => footprint(set), [set.project || "", set.name],
    { onError: (error) => { showBanner.error(error); onClose(); } });
  const rename = (to: string) => renameOne(set, to).then((renamed) => { onDone(renamed); return renamed; });
  return (
    <NameDialog title={tn(set.count, "rename {name} · {n} frame", "rename {name} · {n} frames", { name: set.name })} label={t("new name")} max={SET_NAME_MAX}
      value={set.name} yes={t("rename")} onYes={rename} onClose={onClose}>
      <MovesWithIt found={found} />
    </NameDialog>
  );
}

// What a host says once a set is renamed.
export const renamedLine = (renamed: RenamedSet): string => t("renamed {was} to {name}", { was: renamed.was, name: renamed.name });

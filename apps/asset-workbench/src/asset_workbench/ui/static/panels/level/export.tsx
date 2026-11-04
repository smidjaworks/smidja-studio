// Export a level to Godot: the game's folder (the one holding project.godot; the catalog's game
// export's folder until this level has its own), the live link, and every file the write would
// touch, each new, an update, unchanged, or changed in Godot since the workbench wrote it. A changed
// file stops the write until the user says keep Godot's or replace. What the level holds that does
// not go (a sprite whose slot is not approved, a layer without a picture) is listed under it. The
// server plans and writes (exports/level.py).

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { bytesText, plural } from "../../lib/format.js";
import { pref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { conflictChoices } from "../../shared/exportdialog.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import { errorText } from "../../lib/i18n.js";
import { checkedOf } from "./model.js";
import type { Level } from "./model.js";

type Plan = Schema<"LevelExportPlan">;
type ExportState = Schema<"LevelExport">;
type Conflicts = "keep" | "replace";

const STATES: Record<Plan["rows"][number]["state"], [string, string]> = {
  new: ["new", "info"], update: ["update", "info"], unchanged: ["unchanged", ""], changed: ["changed in Godot", "warn"],
};
const CONFLICTS = conflictChoices("Godot's");
// The engine whose adapter writes the level: Godot is the only one that writes levels yet.
const ENGINE = "godot";

// The folder a level is exported to: its own, else the one the catalog's game export last used.
export const exportFolder = (level: Level): string => level.export.folder || pref<{ folder?: string } | null>("export.game", null)?.folder || "";

// What a write to `folder` would do, asked again a moment after the folder changes.
function useExportPlan(areaId: string, folder: string) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [problem, setProblem] = useState("");
  useEffect(() => {
    let isCurrent = true;
    const timer = setTimeout(() => {
      if (!folder.trim()) { setPlan(null); setProblem("choose the game's folder: the one holding project.godot"); return; }
      api.levels.exportPlan({ area_id: areaId, folder: folder.trim(), engine: ENGINE })
        .then((answer) => { if (isCurrent) { setPlan(answer); setProblem(""); } })
        .catch((e) => { if (isCurrent) { setPlan(null); setProblem(errorText(e)); } });
    }, plan ? 350 : 0);
    return () => { isCurrent = false; clearTimeout(timer); };
  }, [folder, areaId]);
  return { plan, problem };
}

type SideProps = { folder: ReturnType<typeof useFolder>; plan: Plan | null; problem: string; isLive: boolean; onLive: (isOn: boolean) => void };

// The game's folder, the scene, and the live link.
function ExportSide({ folder, plan, problem, isLive, onLive }: SideProps): JSX.Element {
  return (
    <div class="game-side">
      <FolderField folder={folder} label="game folder" hint="A Godot 4.3 or newer project: the folder holding project.godot." />
      {problem ? <p class="hint warn">{problem}</p> : plan && <p class="hint">the scene: <span class="mono">{plan.scene}</span></p>}
      <span class="cap">live link</span>
      {plan || isLive
        ? <Switch label="write every save into the game" checked={isLive} onChange={(e) => onLive(checkedOf(e))} />
        : <p class="hint">Choose a Godot game first.</p>}
      <p class="hint">With the link on, each save of this level is written straight into the game and Godot reloads it.
        A file changed in Godot since it was written is never written over.</p>
    </div>
  );
}

function FileTable({ plan }: { plan: Plan }): JSX.Element {
  return (
    <div class="game-table-wrap"><table class="game-table" aria-label="files to write">
      <thead><tr><th>file</th><th>size</th><th>state</th></tr></thead>
      <tbody>{plan.rows.map((row) => <tr key={row.path}>
        <td class="mono">{row.path}</td>
        <td class="mono dim">{bytesText(row.size)}</td>
        <td><span class={"badge " + STATES[row.state][1]}>{STATES[row.state][0]}</span></td>
      </tr>)}</tbody>
    </table></div>
  );
}

type FilesProps = { plan: Plan | null; problem: string; conflicts: Conflicts; onConflicts: (conflicts: Conflicts) => void };

// Every file the write would touch, what changed in Godot, and what does not go.
function ExportFiles({ plan, problem, conflicts, onConflicts }: FilesProps): JSX.Element {
  const changed = plan ? plan.counts.changed : 0;
  return (
    <div class="game-main">
      <div class="game-head"><span class="cap">what will be written</span>
        <span class="hint">{plan ? `${plural(plan.rows.length, "file")} · ${plan.counts.new} new · ${plan.counts.update} to update · ` +
          `${plan.counts.unchanged} unchanged · ${changed} changed in Godot` : ""}</span></div>
      {plan === null
        ? (problem ? <EmptyState inline needs title="needs a Godot game folder">Choose the folder that holds
            project.godot.</EmptyState> : <Loading inline>reading the level…</Loading>)
        : <FileTable plan={plan} />}
      {changed > 0 && <><p class="hint warn">{plural(changed, "file")} changed in Godot since the workbench wrote {changed === 1 ? "it" : "them"}:
          writing replaces what was added there.</p><Segmented label="files changed in Godot" value={conflicts} options={CONFLICTS} onChange={onConflicts} /></>}
      {plan && plan.held.length > 0 && <div class="lv-held"><span class="cap">not going</span>
        {plan.held.map((held, i) => <span key={i} class="hint"><b>{held.name}</b>: {held.why}</span>)}</div>}
    </div>
  );
}

type LevelExportDialogProps = { areaId: string; level: Level; onExport: (state: ExportState) => void; onClose: () => void };

export function LevelExportDialog({ areaId, level, onExport, onClose }: LevelExportDialogProps): JSX.Element {
  const [folder, setFolder] = useState(() => exportFolder(level));
  const where = useFolder("folder", { value: folder, onChange: setFolder });
  const { plan, problem } = useExportPlan(areaId, folder);
  const [conflicts, setConflicts] = useState<Conflicts>("keep");
  const { busy: isBusy, run } = useAction();
  const isLive = level.export.live;
  const writes = plan ? plan.counts.new + plan.counts.update + (conflicts === "replace" ? plan.counts.changed : 0) : 0;
  const go = () => run(() => api.levels.export({ area_id: areaId, folder: folder.trim(), engine: ENGINE, conflicts }), {
    say: (answer) => `wrote ${plural(answer.written.length, "file")} to ${answer.folder}`,
    onDone: () => { onExport({ folder: (plan as Plan).folder, live: isLive }); onClose(); }, // the button waits for a plan
  });
  const setLive = (isOn: boolean) => run(() => api.levels.save({ area_id: areaId, export: { folder: plan ? plan.folder : level.export.folder, live: isOn } }), {
    say: (saved) => (isOn ? `live: every save of this level is written into ${saved.export.folder}` : "the live link is off"),
    onDone: (saved) => onExport(saved.export),
  });
  return (
    <Dialog wide label="export to Godot" locked={isBusy} onClose={onClose} className="game-export">
      <DialogHeader disabled={isBusy} onClose={onClose}
        title={<>export to Godot <span class="hint">the level as a scene, with what it uses, written into the game's folder</span></>} />
      <div class="dialog-body game-body">
        <ExportSide folder={where} plan={plan} problem={problem} isLive={isLive} onLive={setLive} />
        <ExportFiles plan={plan} problem={problem} conflicts={conflicts} onConflicts={setConflicts} />
      </div>
      <div class="dialog-footer">
        <span class="hint game-foot">Godot 4.3 or newer: Parallax2D and TileMapLayer</span>
        <button type="button" class="btn text" onClick={onClose}>cancel</button>
        <button type="button" class="btn filled" disabled={isBusy || !plan || writes === 0} onClick={go}>
          {plan && writes === 0 ? "nothing to write" : `export ${plural(writes, "file")}`}</button>
      </div>
    </Dialog>
  );
}

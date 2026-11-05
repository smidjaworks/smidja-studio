// Export game assets: the catalog's finished animations, packed and written into the game's folder.
// The left column says where and how (engine, folder, the id the game loads a sheet by, which
// sheets, what else); the right shows exactly what would be written, a row per sheet and the
// assets.json it keeps. A sheet whose frames' height drifts is held back -- unticked, and says so --
// and any row can be ticked to export it anyway. With a folder chosen, each row also says what its
// files are there: new, an update of what was written last, or changed in the game since (or never
// written by the workbench); a changed file is kept unless the user says replace, and what is the
// same is not written again. The server does the planning and the writing (features/catalog/exports/game.py).

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useBanner } from "../../ui/banner.js";
import { Check, Segmented } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { conflictChoices } from "../../shared/exportdialog.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import type { Folder } from "../../shared/folder_browser.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { folderName, plural } from "../../lib/format.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconChecklist } from "../../ui/icons.js";

type Plan = Answer<"planGameExport">;
type PlanRow = Plan["rows"][number];
type Body = BodyOf<"planGameExport">;
// What is remembered of the dialog; an old one may still hold a `replace`, which is not sent.
type Options = Pick<Body, "engine" | "folder" | "pattern" | "which" | "frame_data" | "manifest" | "hold_drift"> & { replace?: boolean };
type Ticks = Record<string, boolean>;
type Conflicts = "keep" | "replace";

const ENGINES: Segment[] = [["godot", "Godot"], ["unity", "Unity"], ["plain", "plain"]];
const WHICH: Segment[] = [["approved", "approved"], ["review", "+ review"], ["all", "all"]];
const CONFLICTS = conflictChoices("the game's");
const DEFAULTS: Options = {
  engine: "godot", folder: "", pattern: "{character}/{animation}_{direction}", which: "approved",
  frame_data: true, manifest: true, hold_drift: true,
};
const isOption = (choices: Segment[], value: unknown): boolean => choices.some((choice) => (Array.isArray(choice) ? choice[0] : choice.value) === value);
const valid = (value: unknown): boolean => {
  const options = value as Partial<Options> | null; // a stored value, read field by field
  return !!options && typeof options === "object" && isOption(ENGINES, options.engine) && isOption(WHICH, options.which);
};

// What a Check's box says now.
const checkedOf = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked; // a Check is a checkbox

// The body without a remembered `replace`: the server's default stands, and the conflict choice says it.
function bodyOf(options: Options): Body {
  const { replace: _replace, ...kept } = options;
  return { ...kept, folder: options.folder.trim(), pattern: options.pattern.trim() } as Body; // replace is left to the server's default
}

// The plan again after a pause, as a path or a pattern is typed; the ticks the user changed from
// what the plan suggested (by animation id) go with it to the preview.
function usePlan(body: Body, ticks: Ticks) {
  const showBanner = useBanner();
  const [plan, setPlan] = useState<Plan | null>(null);
  const isTicked = (row: PlanRow) => (row.animation_id in ticks ? ticks[row.animation_id] : row.on) && row.exportable;
  const chosen = plan ? plan.rows.filter(isTicked).map((r) => r.animation_id) : [];
  const key = JSON.stringify([body, chosen]);
  useEffect(() => {
    let isCurrent = true;
    const timer = setTimeout(() => {
      api.catalog.gamePlan({ ...body, only: plan ? chosen : null })
        .then((answer) => { if (isCurrent) setPlan(answer); })
        .catch((e) => { if (isCurrent) { setPlan(null); showBanner.error(e); } });
    }, plan ? 350 : 0);
    return () => { isCurrent = false; clearTimeout(timer); };
  }, [key]);
  return { plan, chosen, isTicked };
}

// The dialog's choices, the plan they make, and the export.
function useGameExport(onClose: () => void) {
  const [options, setOptions] = usePref("export.game", DEFAULTS, { valid });
  const [ticks, setTicks] = useState<Ticks>({});
  const [conflicts, setConflicts] = useState<Conflicts>("keep");
  const { busy, run } = useAction();
  const set = (patch: Partial<Options>) => setOptions({ ...options, ...patch });
  const where = useFolder("folder", { value: options.folder, onChange: (folder) => set({ folder }) });
  const body = bodyOf(options);
  const planned = usePlan(body, ticks);
  const go = () =>
    run(() => api.catalog.gameExport({ ...body, only: planned.chosen, conflicts }), {
      say: (done) => {
        const also = done.manifest ? ` and ${folderName(done.manifest)}` : "";
        const left = done.skipped.length ? `; skipped ${done.skipped.map((s) => `${s.id} (${s.why})`).join(", ")}` : "";
        return `wrote ${plural(done.written.length, "sheet")}${also} to ${body.folder}${left}`;
      },
      onDone: onClose,
    });
  const tick = (row: PlanRow, isOn: boolean) => setTicks({ ...ticks, [row.animation_id]: isOn });
  return { options, set, ticks, tick, conflicts, setConflicts, busy, where, body, go, ...planned };
}

type GameExportProps = { onClose: () => void };

export function GameExport({ onClose }: GameExportProps): JSX.Element {
  const exporting = useGameExport(onClose);
  const { plan, chosen, busy, body } = exporting;
  const counts = plan?.counts;
  const foot = counts && body.folder
    ? `${counts.new} new · ${counts.update} to update · ${counts.changed} changed in the game; what is the same is not written again`
    : "nothing outside the game's folder is written";
  return (
    <Dialog wide label="export game assets" locked={busy} onClose={onClose} className="game-export">
      <DialogHeader disabled={busy} onClose={onClose}
        title={<>export game assets <span class="hint">approved sheets of the catalog, written into the game's folder</span></>} />
      <div class="dialog-body game-body">
        <GameSide options={exporting.options} where={exporting.where} set={exporting.set} />
        <GameMain exporting={exporting} />
      </div>
      <div class="dialog-footer">
        <span class="hint game-foot">{foot}</span>
        <button type="button" class="btn text" onClick={onClose}>cancel</button>
        <button type="button" class="btn filled" disabled={busy || !body.folder || chosen.length === 0} onClick={exporting.go}>
          export {plural(chosen.length, "sheet")}</button>
      </div>
    </Dialog>
  );
}

type GameSideProps = { options: Options; where: Folder; set: (patch: Partial<Options>) => void };

// Where and how: the engine, the folder, the id pattern, which sheets, and what else goes.
function GameSide({ options, where, set }: GameSideProps): JSX.Element {
  return (
    <div class="game-side">
      <span class="cap">where</span>
      <Segmented wide label="engine" value={options.engine} options={ENGINES} onChange={(engine) => set({ engine })} />
      <FolderField folder={where} label="game folder"
        hint="The game's folder, already there. Nothing outside it is written." />
      <TextField label="id pattern" value={options.pattern} placeholder="{character}/{animation}_{direction}"
        onInput={(e) => set({ pattern: e.currentTarget.value })} />
      <span class="hint">{"{character} {animation} {direction} · the id the game loads a sheet by"}</span>
      <span class="cap">which</span>
      <Segmented wide label="which sheets" value={options.which} options={WHICH} onChange={(which) => set({ which })} />
      <span class="cap">also</span>
      <Check label="frame data: pivots, boxes, points" checked={options.frame_data}
        onChange={(e) => set({ frame_data: checkedOf(e) })} />
      <Check label="assets.json manifest" checked={options.manifest}
        onChange={(e) => set({ manifest: checkedOf(e) })} />
      <Check label="hold back sets whose height drifts" checked={options.hold_drift}
        onChange={(e) => set({ hold_drift: checkedOf(e) })} />
    </div>
  );
}

type GameMainProps = { exporting: ReturnType<typeof useGameExport> };

// What will be written: a row per sheet, what is held back, the files changed in the game, the manifest.
function GameMain({ exporting }: GameMainProps): JSX.Element {
  const { plan, ticks, conflicts } = exporting;
  const held = plan ? plan.rows.filter((r) => !r.on && r.exportable && !(r.animation_id in ticks)) : [];
  const summary = plan ? `${plan.rows.filter((r) => r.on).length} ready · ${plan.rows.filter((r) => !r.on).length} held back` : "";
  const changed = plan?.counts ? plan.counts.changed : 0;
  return (
    <div class="game-main">
      <div class="game-head"><span class="cap">what will be written</span><span class="hint">{summary}</span></div>
      {plan === null
        ? <Loading inline>reading the catalog…</Loading>
        : plan.rows.length === 0
        ? <EmptyState inline icon={IconChecklist} title="nothing at this status">Link a frame set to an animation in the
            coverage matrix, or choose “+ review” or “all”.</EmptyState>
        : <PlanTable rows={plan.rows} isTicked={exporting.isTicked} onTick={exporting.tick} />}
      {held.length > 0 && <p class="hint">{held[0].id} is held back{held[0].note ? `: ${held[0].note}` : ""}.
        Tick it to export it anyway{held.length > 1 ? ` (${held.length - 1} more held back)` : ""}.</p>}
      {changed > 0 && <><p class="hint warn">{plural(changed, "file")} in the game's folder changed since the workbench
          wrote {changed === 1 ? "it" : "them"}, or {changed === 1 ? "was" : "were"} never written by it.</p>
        <Segmented label="files changed in the game" value={conflicts} options={CONFLICTS} onChange={exporting.setConflicts} /></>}
      <span class="cap">assets.json</span>
      <pre class="cat-preview" aria-label="assets.json">{plan ? plan.manifest : "…"}</pre>
    </div>
  );
}

type PlanTableProps = { rows: PlanRow[]; isTicked: (row: PlanRow) => boolean; onTick: (row: PlanRow, isOn: boolean) => void };

function PlanTable({ rows, isTicked, onTick }: PlanTableProps): JSX.Element {
  return (
    <div class="game-table-wrap"><table class="game-table" aria-label="sheets to export">
      <thead><tr><th></th><th>id</th><th>files</th><th>size</th><th>state</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.animation_id}>
            <td><Check ariaLabel={`export ${row.id}`} checked={isTicked(row)} disabled={!row.exportable}
              onChange={(e) => onTick(row, checkedOf(e))} /></td>
            <td class="mono">{row.id}</td>
            <td class="mono dim">{row.files.join(" ")}</td>
            <td class="mono">{row.size}</td>
            <td><span class={"badge " + row.tone} title={row.note || ""}>{row.state}</span></td>
          </tr>
        ))}
      </tbody>
    </table></div>
  );
}

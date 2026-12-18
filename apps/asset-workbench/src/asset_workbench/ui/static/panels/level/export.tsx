// Export a level into a game: the engine (picked in the dialog's head and remembered on the level:
// Godot, Tiled or JSON, from /levels/engines.json), the game's folder (for Godot the one holding
// project.godot, else any folder; the catalog's game export's folder until this level has its own),
// the live link, and every file the write would touch, each new, an update, unchanged, or changed
// there since the workbench wrote it. A changed file stops the write until the user says keep the
// game's or replace. What the level holds that does not go (a sprite whose slot is not approved, a
// layer without a picture) is listed under it. The server plans and writes (features/catalog/exports/level.py).
// One column, as big as its fields (desktop look canvas 2026-12-04, G): the engine as chips with
// one hint, the folder, the live link; the files folded under *what will be written*.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { bytesText } from "../../lib/format.js";
import { pref } from "../../lib/prefs.js";
import { startFolder } from "../../shared/godot_model.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { checkedOf, Switch } from "../../ui/toggles.js";
import { ChipGroup } from "../../ui/chip.js";
import { MoreFold } from "../../ui/fold_section.js";
import { Captioned } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import { ConflictChoice } from "../../shared/exportdialog.js";
import { useEngines } from "../../shared/engines.js";
import type { EngineChoice } from "../../shared/engines.js";
import { errorText, t, tn, tw, w } from "../../lib/i18n.js";
import type { Level } from "./model.js";

type Plan = Schema<"LevelExportPlan">;
type ExportState = Schema<"LevelExport">;
type Engine = ExportState["engine"];
type Conflicts = "keep" | "replace";

// What the dialog says of each engine; the engine's name itself is a proper noun, not translated.
type EngineWords = {
  label: string; what: string; folder: string; choose: string; primary: string; changed: string; keep: string; foot: string;
};
const ANY_FOLDER = t("Any folder that is there. Nothing outside it is written.");
const WORDS: Record<Engine, EngineWords> = {
  godot: {
    label: "Godot", what: t("a scene, TileSets and SpriteFrames in its project"), folder: t("A Godot 4.3 or newer project: the folder holding project.godot."),
    choose: t("choose the game's folder: the one holding project.godot"), primary: t("the scene"), changed: t("changed in Godot"),
    keep: t("keep Godot's"), foot: t("Godot 4.3 or newer: Parallax2D and TileMapLayer"),
  },
  tiled: {
    label: "Tiled", what: t("a .tmx map, which most engines import"), folder: ANY_FOLDER, choose: t("choose the game's folder"),
    primary: t("the map"), changed: t("changed since written"), keep: t("keep the game's"), foot: t("Tiled 1.10 or newer: a .tmx map with its tilesets inside"),
  },
  json: {
    label: "JSON", what: t("the level itself, for a game that reads it"), folder: ANY_FOLDER, choose: t("choose the game's folder"),
    primary: t("the level file"), changed: t("changed since written"), keep: t("keep the game's"), foot: t("plain JSON, valid against the level model's JSON Schema"),
  },
};
type RowState = Plan["rows"][number]["state"];
const STATE_LOOK: Record<RowState, string> = { new: "info", update: "info", unchanged: "", changed: "warn" };
const STATE_WORD: Record<Exclude<RowState, "changed">, string> = { new: t("new"), update: t("update"), unchanged: t("unchanged") };

// What the level page's head calls an engine.
export const engineLabel = (engine: Engine): string => WORDS[engine].label;

// The folder a level is exported to: its own, else the one the catalog's game export last used.
export const exportFolder = (level: Level): string =>
  startFolder(level.export.folder || pref<{ folder?: string } | null>("export.game", null)?.folder || "", "folder");

// Godot alone until the server's list of engines is read.
// Why a picture does not go, as features/catalog/exports/level.py (and workbench-export's target)
// say it: a stable few of the server's words, drawn in the page's; another is said as it is.
const WHY_HELD = new Set([
  w("no picture"), w("its tileset has no picture"), w("nothing painted"), w("its slot is gone"), w("not approved"), w("no sheet"),
  w("its picture is gone"), w("outside the folder"),
]);
const whyHeld = (why: string): string => (WHY_HELD.has(why) ? tw(why) : why);

const FIRST_ENGINES: EngineChoice[] = [["godot", "Godot"]];


// What a write to `folder` with `engine` would do, asked again a moment after either changes
// (at once the first time); with no folder, what to choose.
function useExportPlan(areaId: string, folder: string, engine: Engine) {
  const where = folder.trim();
  const asked = useAnswer<Plan>(() => (where ? api.levels.exportPlan({ area_id: areaId, folder: where, engine }) : null),
    [where, areaId, engine], { delay: (held) => (held ? 350 : 0), empty: null });
  const problem = !where ? WORDS[engine].choose : asked.error ? errorText(asked.error) : "";
  return { plan: asked.answer, problem };
}

type EngineProps = { engine: Engine; choices: EngineChoice[]; onEngine: (engine: Engine) => void };

// The engine as chips, the chosen one's hint saying what it writes.
function EngineChips({ engine, choices, onEngine }: EngineProps): JSX.Element {
  return (
    <Captioned label={t("engine")}>
      {/* a chip's value is one of the engines the server listed */}
      <ChipGroup className="handoff-choices" label={t("engine")} options={choices.map(([id, label]): [Engine, string] => [id as Engine, label])} value={engine} onChange={(id) => onEngine(id as Engine)} />
      <span class="hint">{WORDS[engine].what}</span>
    </Captioned>
  );
}

type SideProps = EngineProps & { folder: ReturnType<typeof useFolder>; words: EngineWords; plan: Plan | null; problem: string; isLive: boolean; onLive: (isOn: boolean) => void };

// The engine, the game's folder (its hint the file the level becomes, once there is a plan), and
// the live link, which waits for a folder.
function ExportSide({ folder, words, plan, problem, isLive, onLive, ...engine }: SideProps): JSX.Element {
  const hint = plan ? <>{words.primary}: <span class="mono">{plan.scene}</span></> : null;
  return (
    <>
      <EngineChips {...engine} />
      <FolderField folder={folder} label={t("game folder")} hint={hint} />
      {problem && plan === null && folder.path.trim() && <p class="hint warn">{problem}</p>}
      <Captioned label={t("live link")}>
        <Switch label={t("write every save into the game")} checked={isLive} disabled={!plan && !isLive} onChange={(e) => onLive(checkedOf(e))} />
      </Captioned>
    </>
  );
}

function FileTable({ plan, words }: { plan: Plan; words: EngineWords }): JSX.Element {
  return (
    <div class="game-table-wrap"><table class="game-table" aria-label={t("files to write")}>
      <thead><tr><th>{t("file")}</th><th>{t("size")}</th><th>{t("state")}</th></tr></thead>
      <tbody>{plan.rows.map((row) => <tr key={row.path}>
        <td class="mono">{row.path}</td>
        <td class="mono dim">{bytesText(row.size)}</td>
        <td><span class={"badge " + STATE_LOOK[row.state]}>{row.state === "changed" ? words.changed : STATE_WORD[row.state]}</span></td>
      </tr>)}</tbody>
    </table></div>
  );
}

type FilesProps = {
  plan: Plan | null; problem: string; words: EngineWords; conflicts: Conflicts; onConflicts: (conflicts: Conflicts) => void; refused: string;
};

// What a plan touches, in one line: its files, new, to update, unchanged and changed.
const planLine = (plan: Plan, words: EngineWords): string => `${tn(plan.rows.length, "{n} file", "{n} files")} · ` +
  t("{new} new · {update} to update · {unchanged} unchanged", { new: plan.counts.new, update: plan.counts.update, unchanged: plan.counts.unchanged }) +
  ` · ${plan.counts.changed} ${words.changed}`;

// Every file the write would touch (folded), what changed in the game, what does not go, and a refused write.
function ExportFiles({ plan, problem, words, conflicts, onConflicts, refused }: FilesProps): JSX.Element {
  const changed = plan ? plan.counts.changed : 0;
  return (
    <>
      {plan === null
        ? (problem ? <EmptyState inline needs title={t("needs the game's folder")}>{words.folder}</EmptyState> : <Loading inline>{t("reading the level…")}</Loading>)
        : <MoreFold title={t("what will be written")} summary={planLine(plan, words)}><FileTable plan={plan} words={words} /></MoreFold>}
      {changed > 0 && <><p class="hint warn">{tn(changed, "{n} file changed since the workbench wrote it: writing replaces what was added there.",
          "{n} files changed since the workbench wrote them: writing replaces what was added there.")}</p>
        <ConflictChoice keep={words.keep} value={conflicts} onChange={onConflicts} /></>}
      {plan && plan.held.length > 0 && <div class="lv-held"><span class="field-cap">{t("not going")}</span>
        {plan.held.map((held, i) => <span key={i} class="hint"><b>{held.name}</b>: {whyHeld(held.why)}</span>)}</div>}
      <DialogError error={refused} />
    </>
  );
}

type LevelExportDialogProps = { areaId: string; level: Level; onExport: (state: ExportState) => void; onClose: () => void };

export function LevelExportDialog({ areaId, level, onExport, onClose }: LevelExportDialogProps): JSX.Element {
  const [folder, setFolder] = useState(() => exportFolder(level));
  const [engine, setEngine] = useState<Engine>(level.export.engine);
  const where = useFolder("folder", { value: folder, onChange: setFolder });
  const choices = useEngines("level", { first: FIRST_ENGINES });
  const { plan, problem } = useExportPlan(areaId, folder, engine);
  const [conflicts, setConflicts] = useState<Conflicts>("keep");
  const { busy: isBusy, problem: refused, run } = useAction({ inline: true });
  const words = WORDS[engine];
  const isLive = level.export.live;
  const writes = plan ? plan.counts.new + plan.counts.update + (conflicts === "replace" ? plan.counts.changed : 0) : 0;
  const go = () => run(() => api.levels.export({ area_id: areaId, folder: folder.trim(), engine, conflicts }), {
    say: (answer) => tn(answer.written.length, "wrote {n} file to {folder}", "wrote {n} files to {folder}", { folder: answer.folder }),
    onDone: () => { onExport({ folder: (plan as Plan).folder, engine, live: isLive }); onClose(); }, // the button waits for a plan
  });
  const setLive = (isOn: boolean) => run(() => api.levels.save({ area_id: areaId, export: { folder: plan ? plan.folder : level.export.folder, engine, live: isOn } }), {
    say: (saved) => (isOn ? t("live: every save of this level is written into {folder}", { folder: saved.export.folder }) : t("the live link is off")),
    onDone: (saved) => onExport(saved.export),
  });
  return (
    <Dialog size="form" label={t("export level")} locked={isBusy} onClose={onClose}>
      <DialogHeader title={t("export level")} onClose={onClose} />
      <div class="dialog-body form-col">
        <ExportSide engine={engine} choices={choices} onEngine={setEngine} folder={where} words={words} plan={plan} problem={problem} isLive={isLive} onLive={setLive} />
        <ExportFiles plan={plan} problem={problem} words={words} conflicts={conflicts} onConflicts={setConflicts} refused={refused} />
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{words.foot}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={isBusy || !plan || writes === 0} aria-busy={isBusy} onClick={go}>
          {plan && writes === 0 ? t("nothing to write") : tn(writes, "export {n} file", "export {n} files")}</button>
      </div>
    </Dialog>
  );
}

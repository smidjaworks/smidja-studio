// Export a level into a game: the engine (picked in the dialog's head and remembered on the level:
// Godot, Tiled or JSON, from /levels/engines.json), the game's folder (for Godot the one holding
// project.godot, else any folder; the catalog's game export's folder until this level has its own),
// the live link, and every file the write would touch, each new, an update, unchanged, or changed
// there since the workbench wrote it. A changed file stops the write until the user says keep the
// game's or replace. What the level holds that does not go (a sprite whose slot is not approved, a
// layer without a picture) is listed under it. The server plans and writes (features/catalog/exports/level.py).

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { bytesText } from "../../lib/format.js";
import { pref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { Switch } from "../../ui/toggles.js";
import { OptionCards } from "../../ui/options.js";
import type { OptionCard } from "../../ui/options.js";
import { Captioned } from "../../ui/fields.js";
import { normalize } from "../../ui/anchored_list.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import { ConflictChoice } from "../../shared/exportdialog.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import { checkedOf } from "./model.js";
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
export const exportFolder = (level: Level): string => level.export.folder || pref<{ folder?: string } | null>("export.game", null)?.folder || "";

// The engines a level can be written for, in the server's order; Godot alone until the list is read.
function useEngineChoices(): Choice[] {
  const [choices, setChoices] = useState<Choice[]>([["godot", "Godot"]]);
  useEffect(() => {
    api.levels.engines().then((engines) => setChoices(engines.map((engine): Choice => [engine.name, engine.label]))).catch(() => {});
  }, []);
  return choices;
}

// What a write to `folder` with `engine` would do, asked again a moment after either changes.
function useExportPlan(areaId: string, folder: string, engine: Engine) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [problem, setProblem] = useState("");
  useEffect(() => {
    let isCurrent = true;
    const timer = setTimeout(() => {
      if (!folder.trim()) { setPlan(null); setProblem(WORDS[engine].choose); return; }
      api.levels.exportPlan({ area_id: areaId, folder: folder.trim(), engine })
        .then((answer) => { if (isCurrent) { setPlan(answer); setProblem(""); } })
        .catch((e) => { if (isCurrent) { setPlan(null); setProblem(errorText(e)); } });
    }, plan ? 350 : 0);
    return () => { isCurrent = false; clearTimeout(timer); };
  }, [folder, areaId, engine]);
  return { plan, problem };
}

type EngineProps = { engine: Engine; choices: Choice[]; onEngine: (engine: Engine) => void };

// The engine, a card each with a line on what it writes (dialog consistency canvas 2026-11-18, 4A).
function EngineCards({ engine, choices, onEngine }: EngineProps): JSX.Element {
  const cards = normalize(choices).map((choice): OptionCard => ({
    id: choice.value, title: choice.label, body: choice.value in WORDS ? WORDS[choice.value as Engine].what : undefined,
  }));
  return <Captioned label={t("engine")}><OptionCards label={t("engine")} options={cards} value={engine} onChange={(id) => onEngine(id as Engine)} /></Captioned>;
}

type SideProps = EngineProps & { folder: ReturnType<typeof useFolder>; words: EngineWords; plan: Plan | null; problem: string; isLive: boolean; onLive: (isOn: boolean) => void };

// The engine, the game's folder, the file the level becomes, and the live link.
function ExportSide({ folder, words, plan, problem, isLive, onLive, ...engine }: SideProps): JSX.Element {
  return (
    <div class="game-side">
      <EngineCards {...engine} />
      <FolderField folder={folder} label={t("game folder")} hint={words.folder} />
      {problem ? <p class="hint warn">{problem}</p> : plan && <p class="hint">{words.primary}: <span class="mono">{plan.scene}</span></p>}
      <span class="field-cap">{t("live link")}</span>
      {plan || isLive
        ? <Switch label={t("write every save into the game")} checked={isLive} onChange={(e) => onLive(checkedOf(e))} />
        : <p class="hint">{t("Choose the game's folder first.")}</p>}
      <p class="hint">{t("With the link on, each save of this level is written straight into the game as {engine} reads it. A file changed there since it was written is never written over.", { engine: words.label })}</p>
    </div>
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

// Every file the write would touch, what changed in the game, what does not go, and a refused write.
function ExportFiles({ plan, problem, words, conflicts, onConflicts, refused }: FilesProps): JSX.Element {
  const changed = plan ? plan.counts.changed : 0;
  return (
    <div class="game-main">
      <div class="game-head"><span class="field-cap">{t("what will be written")}</span>
        <span class="hint">{plan ? `${tn(plan.rows.length, "{n} file", "{n} files")} · ` +
          t("{new} new · {update} to update · {unchanged} unchanged", { new: plan.counts.new, update: plan.counts.update, unchanged: plan.counts.unchanged }) +
          ` · ${changed} ${words.changed}` : ""}</span></div>
      {plan === null
        ? (problem ? <EmptyState inline needs title={t("needs the game's folder")}>{words.folder}</EmptyState> : <Loading inline>{t("reading the level…")}</Loading>)
        : <FileTable plan={plan} words={words} />}
      {changed > 0 && <><p class="hint warn">{tn(changed, "{n} file changed since the workbench wrote it: writing replaces what was added there.",
          "{n} files changed since the workbench wrote them: writing replaces what was added there.")}</p>
        <ConflictChoice keep={words.keep} value={conflicts} onChange={onConflicts} /></>}
      {plan && plan.held.length > 0 && <div class="lv-held"><span class="field-cap">{t("not going")}</span>
        {plan.held.map((held, i) => <span key={i} class="hint"><b>{held.name}</b>: {held.why}</span>)}</div>}
      <DialogError error={refused} />
    </div>
  );
}

type LevelExportDialogProps = { areaId: string; level: Level; onExport: (state: ExportState) => void; onClose: () => void };

export function LevelExportDialog({ areaId, level, onExport, onClose }: LevelExportDialogProps): JSX.Element {
  const [folder, setFolder] = useState(() => exportFolder(level));
  const [engine, setEngine] = useState<Engine>(level.export.engine);
  const where = useFolder("folder", { value: folder, onChange: setFolder });
  const choices = useEngineChoices();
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
    <Dialog size="large" label={t("export level")} locked={isBusy} onClose={onClose} className="game-export">
      <DialogHeader title={t("export level")} onClose={onClose} />
      <div class="dialog-body game-body">
        <ExportSide engine={engine} choices={choices} onEngine={setEngine} folder={where} words={words} plan={plan} problem={problem} isLive={isLive} onLive={setLive} />
        <ExportFiles plan={plan} problem={problem} words={words} conflicts={conflicts} onConflicts={setConflicts} refused={refused} />
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{words.foot}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={isBusy || !plan || writes === 0} onClick={go}>
          {plan && writes === 0 ? t("nothing to write") : tn(writes, "export {n} file", "export {n} files")}</button>
      </div>
    </Dialog>
  );
}

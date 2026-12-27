// What the game place's about tab says of Godot (canvas 2026-11-21). A game in a Godot project gets
// its project's facts and a sync row whose dialog shows the Godot tab's table (2B); the art folder
// is edited in the Godot tab only. Any other game gets "move into a Godot project…" (5A): a Godot
// project's folder, what would move there and how much, then the move (services/godot_move.py),
// after which the shell opens the game again.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer, PLAN_DELAY } from "../lib/hooks.js";
import { bytesText } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { useAction } from "../ui/action.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { FormRow, FormRows } from "../ui/form_rows.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { CouldNotLoad, Loading } from "../ui/empty.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { GodotFacts, useGodotSync, useSyncRun } from "./godot_tab.js";
import { SyncTable } from "./godot_table.js";
import { changesLine, changing, syncedLine, writes } from "./godot_model.js";
import type { OpenHit, SyncPlan } from "./godot_model.js";

type MovePlan = Answer<"planMoveIntoGodot">;
type SyncProps = { onOpenHit: OpenHit; onSynced: () => void; onClose: () => void };

type SyncBodyProps = { plan: SyncPlan | null; problem: unknown; onRetry: () => void; onOpenHit: OpenHit };

// What a sync would change; a failed read says so with a retry, never "reading…" for good.
function SyncBody({ plan, problem, onRetry, onOpenHit }: SyncBodyProps): JSX.Element {
  if (problem) return <CouldNotLoad inline title={t("could not read the Godot project")} error={problem} onRetry={onRetry} />;
  if (!plan) return <Loading inline>{t("reading what a sync would write…")}</Loading>;
  return <SyncTable rows={changing(plan)} held={plan.held} onOpenHit={onOpenHit} />;
}

// The sync as a dialog: what changes, then cancel or sync.
function SyncDialog({ onOpenHit, onSynced, onClose }: SyncProps): JSX.Element {
  const { game, plan, problem, reload } = useGodotSync();
  const { busy, problem: refused, sync } = useSyncRun(game, () => { onSynced(); onClose(); }, { inline: true });
  const n = plan ? writes(plan) : 0;
  return (
    <Dialog size="rows" label={t("sync to Godot")} locked={busy} onClose={onClose}>
      <DialogHeader title={t("sync to Godot")} onClose={onClose} />
      <FormRows>
        <FormRow label={t("what changes")} wide>
          <SyncBody plan={plan} problem={problem} onRetry={reload} onOpenHit={onOpenHit} />
        </FormRow>
        <DialogError error={refused} />
      </FormRows>
      <DialogFoot outcome={game ? syncedLine(game.synced) : ""} onCancel={onClose} busy={busy} disabled={n === 0} onCommit={sync}
        commit={n === 0 ? t("nothing to sync") : tn(n, "sync {n} file", "sync {n} files")} />
    </Dialog>
  );
}

// About for a game in a Godot project: its facts, and how much a sync would change.
export function GodotAbout({ onOpenHit }: { onOpenHit: OpenHit }): JSX.Element {
  const { game, plan, reload } = useGodotSync();
  const [isOpen, setOpen] = useState(false);
  return (
    <>
      {game && <GodotFacts game={game} />}
      <SettingGroup label={t("Godot")}>
        <SettingRow label={t("sync")} hint={changesLine(plan)}>
          <button type="button" class="btn filled" onClick={() => setOpen(true)}>{t("sync to Godot…")}</button>
        </SettingRow>
      </SettingGroup>
      {isOpen && <SyncDialog onOpenHit={onOpenHit} onSynced={reload} onClose={() => setOpen(false)} />}
    </>
  );
}

// What would move into the folder chosen, asked again a moment after it changes. `isStale` while
// the plan held is for a path since changed, so the move waits for the new one.
function useMovePlan(id: string, path: string) {
  const where = path.trim();
  const asked = useAnswer<MovePlan & { askedFor: string }>(
    () => (where ? api.projects.movePlan(id, where).then((plan) => ({ ...plan, askedFor: where })) : null), [id, where],
    { delay: (held) => (held ? PLAN_DELAY : 0), empty: null });
  const plan = asked.answer;
  return { plan, isEmpty: !where, isStale: !!plan && plan.askedFor !== where, unread: asked.error, reread: asked.reload };
}

function MoveTable({ plan }: { plan: MovePlan }): JSX.Element {
  return (
    <div class="game-table-wrap"><table class="game-table" aria-label={t("what moves")}>
      <thead><tr><th>{t("folder")}</th><th>{t("goes to")}</th><th>{t("size")}</th></tr></thead>
      <tbody>{plan.moves.map((one) => <tr key={one.name}>
        <td class="mono">{one.name}/</td>
        <td class="mono dim">{one.to}</td>
        <td class="mono dim">{bytesText(one.bytes)}</td>
      </tr>)}</tbody>
    </table></div>
  );
}

// What moves: nothing chosen yet, a failed read with a retry, reading, or the table.
function MoveWhat({ moving }: { moving: ReturnType<typeof useMovePlan> }): JSX.Element {
  if (moving.isEmpty) return <p class="hint">{t("nothing chosen yet")}</p>;
  if (moving.unread) return <CouldNotLoad inline title={t("could not read what would move")} error={moving.unread} onRetry={moving.reread} />;
  if (!moving.plan) return <Loading inline>{t("reading what would move…")}</Loading>;
  return <MoveTable plan={moving.plan} />;
}

type MoveProps = { id: string; onMoved: (id: string) => void; onClose: () => void };

// Choose the project, see what moves, move it.
function MoveDialog({ id, onMoved, onClose }: MoveProps): JSX.Element {
  const folder = useFolder("folder");
  const moving = useMovePlan(id, folder.path);
  const { plan, isStale } = moving;
  const { busy, problem: refused, run } = useAction({ inline: true });
  const go = () => run(() => api.projects.moveIntoGodot(id, folder.path.trim()), {
    say: (entry) => t("moved {name} into {folder}", { name: entry.label, folder: entry.path }),
    onDone: (entry) => { onClose(); onMoved(entry.id); },
  });
  return (
    <Dialog size="rows" label={t("move into a Godot project")} locked={busy} onClose={onClose}>
      <DialogHeader title={t("move into a Godot project")} onClose={onClose} />
      <FormRows>
        <FormRow label={t("Godot project")} hint={t("the folder holding project.godot")} wide>
          <FolderField folder={folder} name={t("Godot project")} />
        </FormRow>
        <FormRow label={t("what moves there")} wide><MoveWhat moving={moving} /></FormRow>
        <DialogError error={refused} />
      </FormRows>
      <DialogFoot outcome={plan && !isStale ? t("{size} moves into {work}, which Godot skips", { size: bytesText(plan.bytes), work: plan.work }) : ""}
        onCancel={onClose} commit={t("move")} disabled={!plan || isStale} busy={busy} onCommit={go} />
    </Dialog>
  );
}

type MoveRowProps = { id: string | null; onMoved: (id: string) => void };

// About for any other game: moving it into a Godot project. `id` is the open game's entry; a game
// opened from the command line is no listed game, so it has no row.
export function MoveIntoGodot({ id, onMoved }: MoveRowProps): JSX.Element | null {
  const [isOpen, setOpen] = useState(false);
  if (!id || id === "cli") return null;
  return (
    <SettingGroup label={t("Godot")}>
      <SettingRow label={t("Godot project")} hint={t("Move the game's work into a Godot project's smidja/, and sync its art there.")}>
        <button type="button" class="btn tonal" onClick={() => setOpen(true)}>{t("move into a Godot project…")}</button>
      </SettingRow>
      {isOpen && <MoveDialog id={id} onMoved={onMoved} onClose={() => setOpen(false)} />}
    </SettingGroup>
  );
}

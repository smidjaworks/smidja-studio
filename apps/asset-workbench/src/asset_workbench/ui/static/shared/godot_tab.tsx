// The game place's Godot tab (canvas 2026-11-21, 2A), shown for a game in a Godot project: the
// project's facts, the art folder sync writes into (edited here only) and the work folder Godot
// skips, whether the sounds go along, then what a sync would write and the sync. The table (godot_table.tsx) is about's sync
// dialog's too (2B). A file dropped on the tab is asked what made it (godot_find.ts).
// Words for a plan are shared/godot_model.ts's; the server plans and syncs.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { errorText, t, tn } from "../lib/i18n.js";
import { useAction } from "../ui/action.js";
import { Facts } from "../ui/facts.js";
import { TextField } from "../ui/fields.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { checkedOf, Segmented, Switch } from "../ui/toggles.js";
import { CouldNotLoad, Loading } from "../ui/empty.js";
import { hasSide, soundSides } from "../lib/sound_sides.js";
import { keepSoundsGo } from "./export_options.js";
import { soundsWord } from "./game_words.js";
import { changing, godotPlanChanged, isHeard, syncedLine, syncedSaid, writes } from "./godot_model.js";
import type { GodotGame, OpenHit, SyncPlan } from "./godot_model.js";
import { SyncTable } from "./godot_table.js";
import { useFindDropped } from "./godot_find.js";
import { DropVeil } from "../ui/drop_veil.js";

type Shown = "changing" | "all";

// The open game's project and what a sync would write, both read again after a sync or a new art folder.
export function useGodotSync() {
  const game = useAnswer<GodotGame>(() => api.catalog.godot.read(), []);
  const plan = useAnswer<SyncPlan>(() => api.catalog.godot.plan(), [game.answer && game.answer.art]);
  const reload = (): void => { game.reload(); plan.reload(); };
  return { game: game.answer, plan: plan.answer, problem: game.error || plan.error, reload };
}

// The project's name, the Godot it was made with, and its folder.
export function GodotFacts({ game }: { game: GodotGame }): JSX.Element {
  return <Facts label={t("the Godot project")} columns={3} items={[
    [t("Godot project"), game.name],
    [t("made with"), game.version ? "Godot " + game.version : null],
    [t("folder"), game.folder, { mono: true }],
  ]} />;
}

type ArtRowProps = { game: GodotGame; onSaved: () => void };

// The art folder, kept when the field is left or Enter is pressed.
function ArtRow({ game, onSaved }: ArtRowProps): JSX.Element {
  const [art, setArt] = useState(game.art);
  const [isSaved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { setArt(game.art); }, [game.art]);
  const keep = (): void => {
    if (art.trim() === game.art) return;
    setError(null);
    api.catalog.godot.art(art).then(() => { setSaved(true); godotPlanChanged(); onSaved(); }).catch((e) => setError(errorText(e)));
  };
  return (
    <SettingRow label={t("art folder")} saved={isSaved} error={error}
      hint={t("Where sync writes the sheets, SpriteFrames, TileSets and levels: {ref}", { ref: game.art_ref })}>
      <TextField bare ariaLabel={t("art folder")} value={art} onInput={(e) => setArt(e.currentTarget.value)} onBlur={keep} onEnter={keep} />
    </SettingRow>
  );
}

type SoundsRowProps = { plan: SyncPlan | null; isOn: boolean; onSaved: () => void };

// Whether the sounds and the recorded lines go: the game export's own choice, as this game's user may
// never open its dialog. Shown while there is a side of the sound place, or the game has some.
function SoundsRow({ plan, isOn, onSaved }: SoundsRowProps): JSX.Element | null {
  const heard = (plan?.rows ?? []).filter(isHeard);
  if (isOn && soundSides().length === 0 && heard.length === 0) return null;
  const label = soundsWord(hasSide("voices") || heard.some((row) => row.what === "line"));
  const keep = (event: Event): void => { keepSoundsGo(checkedOf(event)).then(() => { godotPlanChanged(); onSaved(); }); };
  return (
    <SettingRow label={label} hint={t("What is in use goes along, to sounds/ and voices/ in the art folder. The game export has the same choice.")}>
      <Switch ariaLabel={label} checked={isOn} onChange={keep} />
    </SettingRow>
  );
}

type ToolsProps = { plan: SyncPlan; shown: Shown; onShown: (shown: Shown) => void; synced: string | null; busy: boolean; onSync: () => void };

// What the table shows, when the game was last synced, and the sync.
function SyncTools({ plan, shown, onShown, synced, busy, onSync }: ToolsProps): JSX.Element {
  const n = writes(plan);
  return (
    <div class="game-tab-tools row gap-10">
      <Segmented label={t("files shown")} value={shown} onChange={onShown} options={[
        ["changing", t("what changes {n}", { n: changing(plan).length })],
        ["all", t("every file {n}", { n: plan.rows.length })],
      ]} />
      <span class="grow" />
      <span class="hint">{syncedLine(synced)}</span>
      <button type="button" class="btn filled" disabled={busy || n === 0} aria-busy={busy} onClick={onSync}>
        {n === 0 ? t("nothing to sync") : tn(n, "sync {n} file to Godot", "sync {n} files to Godot")}</button>
    </div>
  );
}

// The sync, said in a toast once done, then everything read again. A refusal is a toast in the
// tab, and the dialog's own line `inline`.
export function useSyncRun(game: GodotGame | null, onDone: () => void, { inline = false } = {}) {
  const { busy, problem, run } = useAction({ inline });
  const sync = () => run(() => api.catalog.godot.sync(), { say: (done) => syncedSaid(done, (game && game.name) || t("the game")),
    onDone: () => { godotPlanChanged(); onDone(); } });
  return { busy, problem, sync };
}

export function GodotTab({ onOpenHit }: { onOpenHit: OpenHit }): JSX.Element {
  const [dragged, dropHandlers] = useFindDropped(onOpenHit);
  const { game, plan, problem, reload } = useGodotSync();
  const [shown, setShown] = useState<Shown>("changing");
  const { busy, sync } = useSyncRun(game, reload);
  if (problem) return <CouldNotLoad inline title={t("could not read the Godot project")} error={problem} onRetry={reload} />;
  if (!game) return <Loading inline>{t("reading the Godot project…")}</Loading>;
  return (
    <div class="game-tab stack" {...dropHandlers}>
      {dragged !== null && <DropVeil title={t("drop to find what made it")} hint={t("a picture, SpriteFrames, TileSet or level from the Godot project")} />}
      <GodotFacts game={game} />
      <SettingGroup label={t("folders")}>
        <ArtRow game={game} onSaved={reload} />
        <SoundsRow plan={plan} isOn={game.sounds} onSaved={reload} />
        <SettingRow label={t("work folder")} hint={t("Renders, frames and the workbench's own state. It holds a .gdignore, so Godot skips it.")}>
          <span class="mono">{game.work_ref}</span>
        </SettingRow>
      </SettingGroup>
      {plan ? <>
        <SyncTools plan={plan} shown={shown} onShown={setShown} synced={game.synced} busy={busy} onSync={sync} />
        <SyncTable rows={shown === "all" ? plan.rows : changing(plan)} held={plan.held} onOpenHit={onOpenHit} />
      </> : <Loading inline>{t("reading what a sync would write…")}</Loading>}
    </div>
  );
}

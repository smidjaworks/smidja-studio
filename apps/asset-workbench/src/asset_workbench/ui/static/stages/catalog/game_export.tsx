// Export game assets: the catalog's finished animations, packed and written into the game's folder.
// D11 (approved 2026-12-19), a tool in two panes: what will be written is the list on the left,
// scrolling on its own, with *which* (approved · + to review · all) as its filter and *hold back
// sets whose height drifts* beside it; the assets.json it keeps is a second tab. Where and how are
// the column on the right: the engine, the game folder, what to do with files changed in the game,
// what else goes, and under *more* the id the game loads a sheet by and the variations. A sheet
// whose frames' height drifts is held back -- unticked, and says so -- and any row can be ticked to
// export it anyway. With a folder chosen, the *in the game* column says what each sheet's files are
// there (the plan's `write`): new, an update of what was written last, or changed in the game since
// (or never written by the workbench); a changed file is kept unless the user says replace, and what
// is the same is not written again. With nothing to export the empty state stands where the list would. The server does the planning and the writing (features/catalog/exports/game.py).
// A character's variations (variations canvas 2026-11-17, N2) each get a folder of their own under the
// base's, `{variation}` in the id pattern, or are left out ("the base only"); a type a variation follows
// is written again as a copy of the base's sheet when "write what one follows" is ticked, and else the
// manifest names it. A row shows its variation's portrait, and a copy says it is the base's.

import type { JSX } from "preact";
import { FollowsMark } from "./variation_parts.js";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { PaneBar, TwoPane } from "../../ui/two_pane.js";
import { TabPanel, Tabs, usePanelId } from "../../ui/tabs.js";
import { useBanner } from "../../ui/banner.js";
import { Check, checkedOf, Segmented } from "../../ui/toggles.js";
import { Captioned, TextField } from "../../ui/fields.js";
import { MoreFold } from "../../ui/fold_section.js";
import { ChipGroup } from "../../ui/chip.js";
import { ConflictChoice } from "../../shared/exportdialog.js";
import { FolderField, useFolder } from "../../shared/folder_browser.js";
import type { Folder } from "../../shared/folder_browser.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { folderName } from "../../lib/format.js";
import { startFolder } from "../../shared/godot_model.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconChecklist } from "../../ui/icons.js";
import { Avatar } from "../../shared/catalog_status.js";
import { useEngines } from "../../shared/engines.js";
import { t, tc, tn, tw, w } from "../../lib/i18n.js";
import { noteOf, stateOf } from "./game_words.js";

type Plan = Answer<"planGameExport">;
type PlanRow = Plan["rows"][number];
type Body = BodyOf<"planGameExport">;
// What is remembered of the dialog; an old one may still hold a `replace`, which is not sent.
type Options = Pick<Body, "engine" | "folder" | "pattern" | "which" | "frame_data" | "manifest" | "hold_drift" | "variations" | "write_followed">
  & { replace?: boolean };
type Ticks = Record<string, boolean>;
type Conflicts = "keep" | "replace";

type Choice = [string, string];
// The engines the server writes sheets for (their names are proper names), then plain: no
// engine's file. Godot and plain until the list is read, so a remembered choice still shows.
const PLAIN: Choice = ["plain", w("plain")];
const FIRST_ENGINES: Choice[] = [["godot", "Godot"], PLAIN];
const WHICH: Choice[] = [["approved", w("approved")], ["review", w("+ to review")], ["all", w("all")]];
const VARIATIONS: Choice[] = [["each", w("each its own folder")], ["base_only", w("the base only")]];
// Why the plan is empty, by which sheets were asked for: a status is set by hand, so slots that
// have their frame set and were never approved are the usual cause.
const EMPTY: Record<string, string> = {
  approved: w("No animation made from a frame set is approved yet. Set one to approved in the coverage matrix, or choose “+ to review” or “all”."),
  review: w("No animation made from a frame set is approved or to review. Set its status in the coverage matrix, or choose “all”."),
  all: w("No animation is linked to a frame set yet. Link one in the coverage matrix."),
};
// What each engine writes beside a sheet's png and atlas, the hint under its chip; an engine not
// named here has none.
const SHEET_WRITES: Record<string, string> = {
  godot: w("each sheet as a SpriteFrames resource"),
  unity: w("each sheet with the .png.meta Unity slices it by"),
  aseprite: w("each sheet with Aseprite's JSON export beside it"),
  plain: w("the sheets and their atlas JSON, for any engine"),
};
// What an engine writes, for the hint under the chips.
const sheetWrites = (id: string): string => (SHEET_WRITES[id] ? tw(SHEET_WRITES[id]) : "");
// A list's choices with their words in the page's language.
const inWords = (list: Choice[]): Segment[] => list.map(([id, label]) => [id, tw(label)]);
// The id pattern an export starts from, and its field's placeholder: names, not words.
const ID_PATTERN = "{character}/{variation}/{animation}_{direction}";
const DEFAULTS: Options = {
  engine: "godot", folder: "", pattern: ID_PATTERN, which: "approved",
  frame_data: true, manifest: true, hold_drift: true, variations: "each", write_followed: false,
};
const isOption = (choices: Segment[], value: unknown): boolean => choices.some((choice) => (Array.isArray(choice) ? choice[0] : choice.value) === value);
const valid = (value: unknown): boolean => {
  const options = value as Partial<Options> | null; // a stored value, read field by field
  return !!options && typeof options === "object" && typeof options.engine === "string" && isOption(WHICH, options.which);
};

// What a Check's box says now.

// The body without a remembered `replace`: the server's default stands, and the conflict choice says it.
function bodyOf(options: Options): Body {
  const { replace: _replace, ...kept } = options;
  return { ...kept, folder: options.folder.trim(), pattern: options.pattern.trim() } as Body; // replace is left to the server's default
}

// The plan again after a pause, as a path or a pattern is typed; the ticks the user changed from
// what the plan suggested (by animation id) go with it to the preview.
function usePlan(body: Body, ticks: Ticks) {
  const showBanner = useBanner();
  const isTicked = (row: PlanRow) => (row.animation_id in ticks ? ticks[row.animation_id] : row.on) && row.exportable;
  const chosenOf = (plan: Plan | null): string[] => (plan ? plan.rows.filter(isTicked).map((row) => row.animation_id) : []);
  // The first plan suggests the ticks; each one after is asked with the rows ticked on the last,
  // and again whenever those change (a tick, or rows a new plan brought), so its counts and
  // manifest are always of the rows ticked.
  const [chosenKey, setChosenKey] = useState("[]");
  const [plan] = useAnswer<Plan>((held) => api.catalog.gamePlan({ ...body, only: held ? chosenOf(held) : null }),
    [JSON.stringify(body), chosenKey], { delay: (held) => (held ? 350 : 0), empty: null, onError: (error) => showBanner.error(error) });
  const chosen = chosenOf(plan);
  const ticked = JSON.stringify(chosen);
  useEffect(() => setChosenKey(ticked), [ticked]);
  return { plan, chosen, isTicked };
}

// The dialog's choices, the plan they make, and the export.
function useGameExport(onClose: () => void) {
  const [stored, setOptions] = usePref("export.game", DEFAULTS, { valid });
  // What was remembered before a choice was added takes the new choice's default. A game in a
  // Godot project opens on its art folder unless the folder kept is inside the project already.
  const [opened] = useState(() => startFolder(stored.folder || "", "art"));
  const [isChosen, setChosen] = useState(false);
  const options: Options = { ...DEFAULTS, ...stored, folder: isChosen ? stored.folder || "" : opened };
  const [ticks, setTicks] = useState<Ticks>({});
  const [conflicts, setConflicts] = useState<Conflicts>("keep");
  const { busy, problem, run } = useAction({ inline: true });
  const set = (patch: Partial<Options>) => setOptions({ ...options, ...patch });
  const where = useFolder("folder", { value: options.folder, onChange: (folder) => { setChosen(true); set({ folder }); } });
  const body = bodyOf(options);
  const planned = usePlan(body, ticks);
  const go = () =>
    run(() => api.catalog.gameExport({ ...body, only: planned.chosen, conflicts }), {
      say: (done) => {
        const also = done.manifest ? " " + t("and {file}", { file: folderName(done.manifest) }) : "";
        const left = done.skipped.length ? "; " + t("skipped {what}", { what: done.skipped.map((s) => `${s.id} (${s.why})`).join(", ") }) : "";
        return tn(done.written.length, "wrote {n} sheet{also} to {folder}", "wrote {n} sheets{also} to {folder}", { also, folder: body.folder }) + left;
      },
      onDone: onClose,
    });
  const tick = (row: PlanRow, isOn: boolean) => setTicks({ ...ticks, [row.animation_id]: isOn });
  return { options, set, ticks, tick, conflicts, setConflicts, busy, problem, where, body, go, ...planned };
}

type GameExportProps = { onClose: () => void };
type Exporting = ReturnType<typeof useGameExport>;

// The foot's sentence: what the export changes in the game's folder, or that nothing outside it is written.
function footOf({ plan, body }: Exporting): string {
  const counts = plan?.counts;
  return counts && body.folder
    ? t("{new} new · {update} to update · {changed} changed in the game; what is the same is not written again",
      { new: counts.new, update: counts.update, changed: counts.changed })
    : t("nothing outside the game's folder is written");
}

export function GameExport({ onClose }: GameExportProps): JSX.Element {
  const exporting = useGameExport(onClose);
  const { chosen, busy, body } = exporting;
  return (
    <Dialog size="tool" label={t("export game assets")} locked={busy} onClose={onClose}>
      <DialogHeader onClose={onClose} title={t("export game assets")} />
      <TwoPane label={t("what will be written")} main={<GameMain exporting={exporting} />} side={<GameSide exporting={exporting} />} />
      <DialogFoot outcome={footOf(exporting)} onCancel={onClose} commit={tn(chosen.length, "export {n} sheet", "export {n} sheets")}
        busy={busy} disabled={!body.folder || chosen.length === 0} onCommit={exporting.go} />
    </Dialog>
  );
}

// How many sheets the plan has ready and holds back, beside the filter that chooses them.
const readyLine = (plan: Plan | null): string => (plan
  ? t("{ready} ready · {held} held back", { ready: plan.rows.filter((r) => r.on).length, held: plan.rows.filter((r) => !r.on).length }) : "");

// Where and how, in the order it is decided: the engine, the folder, files changed in the game,
// what else goes, and the id pattern and the variations under *more*.
function GameSide({ exporting }: { exporting: Exporting }): JSX.Element {
  const { options, set, where } = exporting;
  const engines = useEngines("sheet", { first: FIRST_ENGINES, after: [PLAIN] });
  return (
    <>
      <Captioned label={t("engine")}>
        {/* a chip's value is one of the engines the server listed */}
        <ChipGroup className="handoff-choices" label={t("engine")} value={options.engine} options={inWords(engines)} onChange={(engine) => set({ engine: engine as Options["engine"] })} />
        <span class="hint">{sheetWrites(options.engine)}</span>
      </Captioned>
      <FolderField folder={where} label={t("game folder")} />
      <ChangedField exporting={exporting} />
      <Captioned label={t("also")}>
        <Check label={t("frame data: pivots, boxes, points")} checked={options.frame_data}
          onChange={(e) => set({ frame_data: checkedOf(e) })} />
        <Check label={t("assets.json manifest")} checked={options.manifest}
          onChange={(e) => set({ manifest: checkedOf(e) })} />
      </Captioned>
      <MoreFold summary={options.pattern}>
        <TextField label={t("id pattern")} value={options.pattern} placeholder={ID_PATTERN}
          onInput={(e) => set({ pattern: e.currentTarget.value })} />
        <span class="hint">{"{character} {variation} {animation} {direction} · " + t("the id the game loads a sheet by")}</span>
        <VariationsField options={options} set={set} />
      </MoreFold>
      <DialogError error={exporting.problem} />
    </>
  );
}

// Files changed in the game's folder since the workbench wrote them: keep the game's, or replace.
function ChangedField({ exporting }: { exporting: Exporting }): JSX.Element | null {
  const changed = exporting.plan?.counts ? exporting.plan.counts.changed : 0;
  if (changed === 0) return null;
  return (
    <div class="game-changed">
      <ConflictChoice keep={t("keep the game's")} value={exporting.conflicts} onChange={exporting.setConflicts} />
      <span class="hint warn">{tn(changed, "{n} file in the game's folder changed since the workbench wrote it, or was never written by it.",
        "{n} files in the game's folder changed since the workbench wrote them, or were never written by it.")}</span>
    </div>
  );
}

type VariationsFieldProps = { options: Options; set: (patch: Partial<Options>) => void };

// Each variation in a folder of its own, or the bases alone; and whether what one follows is copied.
function VariationsField({ options, set }: VariationsFieldProps): JSX.Element {
  return (
    <>
      <span class="field-cap">{tc("catalog", "variations")}</span>
      <Segmented wide label={tc("catalog", "variations")} value={options.variations} options={inWords(VARIATIONS)} onChange={(variations) => set({ variations })} />
      <Check label={t("write what one follows from the base too")} checked={!!options.write_followed} disabled={options.variations === "base_only"}
        onChange={(e) => set({ write_followed: checkedOf(e) })} />
      <span class="hint">{options.write_followed
        ? t("a copy of the base's sheet goes in each variation's folder, under the same animation names")
        : t("assets.json says which animations a variation takes from the base")}</span>
    </>
  );
}

// The left pane: what will be written (the list, its filter, what is held back) or the assets.json it keeps.
function GameMain({ exporting }: { exporting: Exporting }): JSX.Element {
  const [tab, setTab] = useState("rows");
  const panel = usePanelId();
  const { plan } = exporting;
  return (
    <>
      <Tabs label={t("what the export writes")} value={tab} onChange={setTab} panel={panel}
        tabs={[["rows", <>{t("what will be written")} <span class="mono">{plan ? plan.rows.length : ""}</span></>], ["manifest", t("assets.json")]]} />
      <TabPanel panel={panel} value={tab}>{tab === "manifest"
        ? <pre class="cat-preview game-manifest" aria-label={t("assets.json")}>{plan ? plan.manifest : ""}</pre>
        : <><WhichBar exporting={exporting} /><PlanList exporting={exporting} /></>}</TabPanel>
    </>
  );
}

// The "which sheets" choices, each with how many sheets it would list once the plan has said.
const counted = (words: string, n: number): JSX.Element => <>{words} <span class="mono">{n}</span></>;
const whichChoices = (plan: Plan | null): Segment[] => WHICH.map(([id, label]) => [id, plan
  ? counted(tw(label), plan.which_counts[id as keyof Plan["which_counts"]]) : tw(label)]);

// The list's filter: which sheets, with their counts, how many are ready and held back, and the drift hold.
function WhichBar({ exporting }: { exporting: Exporting }): JSX.Element {
  const { options, set, plan } = exporting;
  return (
    <PaneBar>
      <Segmented label={t("which sheets")} value={options.which} options={whichChoices(plan)} onChange={(which) => set({ which })} />
      <span class="hint">{plan && plan.rows.length > 0 ? readyLine(plan) : ""}</span>
      <span class="grow"></span>
      <Check label={t("hold back sets whose height drifts")} checked={options.hold_drift}
        onChange={(e) => set({ hold_drift: checkedOf(e) })} />
    </PaneBar>
  );
}

// The rows, or reading, or the empty state where the list would be; under them the first held back.
function PlanList({ exporting }: { exporting: Exporting }): JSX.Element {
  const { plan } = exporting;
  if (plan === null) return <div class="game-list-empty"><Loading inline>{t("reading the catalog…")}</Loading></div>;
  if (plan.rows.length === 0) {
    return <div class="game-list-empty"><EmptyState inline icon={IconChecklist} title={exporting.options.which === "all" ? t("nothing to export yet") : t("nothing at this status")}>
      {tw(EMPTY[exporting.options.which] || EMPTY.all)}</EmptyState></div>;
  }
  const held = plan.rows.filter((r) => !r.on && r.exportable && !(r.animation_id in exporting.ticks));
  return (
    <>
      <PlanTable rows={plan.rows} isTicked={exporting.isTicked} onTick={exporting.tick} />
      {held.length > 0 && <p class="hint game-held">{held[0].note
        ? t("{id} is held back: {why}.", { id: held[0].id, why: noteOf(held[0]) }) : t("{id} is held back.", { id: held[0].id })}{" "}
        {held.length > 1 ? t("Tick it to export it anyway ({n} more held back).", { n: held.length - 1 }) : t("Tick it to export it anyway.")}</p>}
    </>
  );
}

// What a sheet's files are in the game's folder, from the plan; nothing before a folder is chosen.
const IN_GAME: Record<string, string> = { new: w("new"), update: w("update"), changed: w("changed") };
const inGameOf = (row: PlanRow): string => (row.write && IN_GAME[row.write] ? tw(IN_GAME[row.write]) : "");

type PlanTableProps = { rows: PlanRow[]; isTicked: (row: PlanRow) => boolean; onTick: (row: PlanRow, isOn: boolean) => void };

function PlanTable({ rows, isTicked, onTick }: PlanTableProps): JSX.Element {
  return (
    <div class="game-table-wrap"><table class="game-table" aria-label={t("sheets to export")}>
      <thead><tr><th></th><th></th><th>{t("id")}</th><th>{t("files")}</th><th>{t("size")}</th><th>{t("in the game")}</th><th>{t("state")}</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.animation_id}>
            <td><Check ariaLabel={t("export {id}", { id: row.id })} checked={isTicked(row)} disabled={!row.exportable}
              onChange={(e) => onTick(row, checkedOf(e))} /></td>
            <td>{row.portrait && <Avatar size="s" name={row.owner || row.id} src={api.library.thumbUrl(row.portrait, 64)} />}</td>
            <td class="mono">{row.id}<FollowsNote row={row} /></td>
            <td class="mono dim">{row.files.join(" ")}</td>
            <td class="mono">{row.size}</td>
            <td class="dim game-in">{inGameOf(row)}</td>
            <td><span class={"badge " + row.tone} title={noteOf(row)}>{stateOf(row)}</span></td>
          </tr>
        ))}
      </tbody>
    </table></div>
  );
}

// A copy of the base's sheet, or the variations that take this one and get no copy.
// Which rows are the base's: a followed one written as a copy, a base row the variations follow.
function FollowsNote({ row }: { row: PlanRow }): JSX.Element | null {
  if (row.follows) return <FollowsMark label={t("the base's, copied")} />;
  if (!row.followed_by?.length) return null;
  const names = row.followed_by.map((one) => one.variation).join(", ");
  return <FollowsMark label={t("followed by {names}", { names })} />;
}

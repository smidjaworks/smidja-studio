// The build half's page: the pick, edit, sheet and compose pages beside this module
// (the sheet page packs the frames and makes the sheet's animations), each loaded the
// first time a build step is opened, so a session that only makes images never pays for it.
// They take a stage ({input, count, ...}), and call back when something is
// saved; this module supplies those from /build/state.json and keeps a row of what the place has
// open above them, the sets as tabs (set_tabs.tsx) or, on the sheet place, the sheets
// (sheet_tabs.tsx), then the set's bar (build_setbar.tsx); with nothing open, the sets open lately
// (recent_sets.tsx). What it hands the pages is build_host.tsx's, what the bar's menus do
// build_actions.ts's, and the sheets they open build_sheets.tsx's.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import * as api from "../../lib/api.js";
import { onConfirm, onExists } from "./api.js";
import type { Question } from "./api.js";
import { LikenessProvider, useLikeness } from "./likeness.js";
import { NormaliseDialog } from "./normalise.js";
import { usePref } from "../../lib/prefs.js";
import { ConfirmDialog } from "../../shared/confirm.js";
import { RemoveDialog, type UsedRow } from "../../shared/remove_dialog.js";
import { CouldNotLoad, EmptyState, Loading } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { useAnswer, useOpen } from "../../lib/hooks.js";
import { HostGallery, HostLikenessBar, HostMenuButton, HostOpenIn, sendOverwrite, usePage } from "./build_host.js";
import { ReplaceAsk, SetBar, thisSetRows } from "./build_setbar.js";
import { FoldBand } from "./fold_band.js";
import type { BuildState } from "./build_setbar.js";
import { setActions, useBuildCommands } from "./build_actions.js";
import { ImportFor, SetSheets, StartBuild } from "./build_sheets.js";
import { ClipPickBand } from "./clip_band.js";
import { holdClipPick, useClipPick } from "../../shared/clip_pick.js";
import { useSetCharacters } from "../../shared/set_characters.js";
import type { PlaceBack } from "../../shared/clip_pick.js";
import { t } from "../../lib/i18n.js";
import { SetTabs } from "./set_tabs.js";
import { SheetTabs } from "./sheet_tabs.js";
import { NothingOpen } from "./recent_sets.js";
import { useOpenSets } from "./use_open_sets.js";
import { readOpenSets, readOpenSheets, reopening } from "./open_tabs.js";
import { openSetOf } from "./build_state.js";
import { useOpeningSign } from "./use_opening_sign.js";

type BuildStageProps = {
  name: string; version: number; animationsAsk?: number; game?: string | null;
  onSaved?: (() => void) | null; onContinue?: (() => void) | null; onNewSet: () => void;
  onStart?: ((step: string) => void) | null; onManage: () => void; onFootage?: (() => void) | null;
  // To another place (the clip band's ways back, clip_band.tsx).
  onBack?: ((back: PlaceBack) => void) | null;
};

// With no set open (a restart forgets it): the place opens what it had open, the sheet place its
// sheet, the others their set; a game that never had tabs its newest set, as before tabs. Null
// when the game's tabs were all closed: the place says what was open lately.
function reopen(step: string, data: BuildState): Promise<unknown> | null {
  const names = data.sets.map((set) => set.name);
  const sheets = step === "pack" ? readOpenSheets() : null;
  if (sheets) {
    const sheet = sheets.sheets.includes(sheets.active ?? "") ? sheets.active : sheets.sheets[sheets.sheets.length - 1];
    return sheet ? api.build.openSheet(sheet).catch(() => (names.includes(sheet) ? api.build.open(sheet) : null)) : null;
  }
  const set = reopening(readOpenSets(), names);
  return set ? api.build.open(set) : null;
}

// The sets and the stages, read again on every tick. A set not seen yet is measured frame by
// frame on that read, so it is watched; reloads after a save find it held and would only flash
// the strip. `reread()` after a set is made or opened; `saved()` after a page saved.
function useBuildState({ name, version, onSaved }: BuildStageProps) {
  const showBanner = useBanner();
  const track = useProgress();
  const [state, setState] = useState<BuildState | null>(null);
  // With nothing on screen yet the place's own anvil says the read; with the last set there, a toast.
  const opening = useOpeningSign(showBanner, state !== null);
  // Why the frame sets could not be read, while nothing read is shown.
  const [failed, setFailed] = useState<unknown>(null);
  const [tick, setTick] = useState(0);
  const fresh = useRef(true);
  // Reopened once as the place opens; a set closed after that stays closed.
  const isReopened = useRef(false);
  const saved = () => { setTick((count: number) => count + 1); if (onSaved) onSaved(); };
  const reread = () => { fresh.current = true; saved(); };
  // The step page put away at once (edit's hand work sent as it goes), before the set is closed.
  const leave = () => setState((now) => now && { ...now, active: null });
  useEffect(() => {
    let isCurrent = true;
    const isWatched = fresh.current;
    fresh.current = false;
    (isWatched ? track(t("measuring frames"), (id: string) => api.build.state(id), { stage: "build", ...opening.watched }) : api.build.state())
      .then((data: BuildState) => {
        if (!isCurrent) return;
        const reopened = data.active === null && data.sets.length > 0 && !isReopened.current ? reopen(name, data) : null;
        if (reopened) {
          isReopened.current = true;
          reopened.then(() => { fresh.current = true; setTick((count: number) => count + 1); })
            .catch((error) => { showBanner.error(error); setState(data); });
          return;
        }
        setFailed(null);
        setState(data);
        if (isWatched) opening.end();
      })
      // With the sets shown, a failed read is a toast; with nothing shown yet, the place says it.
      .catch((error: unknown) => {
        if (!isCurrent) return;
        opening.end();
        if (state === null) setFailed(error); else showBanner.error(error as Error);
      });
    return () => { isCurrent = false; };
  }, [name, version, tick]);
  return { showBanner, state, failed, tick, reread, saved, fresh, leave, opening };
}

type Asking = { path: unknown; resolve: (yes: boolean) => void };
type Confirming = Question & { resolve: (yes: boolean) => void };

// The pages' api.ts asks this before giving up on a refused overwrite; the save it holds is
// sent again, allowed to replace, if the answer is yes. And this before a step it cannot undo,
// such as removing an animation from the sheet. The overwrite header follows the switch.
function useOverwriteAsks(replace: boolean) {
  const [asking, setAsking] = useState<Asking | null>(null);
  const [confirming, setConfirming] = useState<Confirming | null>(null);
  useEffect(() => {
    sendOverwrite(replace);
    return () => sendOverwrite(false);
  }, [replace]);
  useEffect(() => onExists((refusal) => new Promise((resolve) => setAsking({ path: refusal.params.path, resolve }))), []);
  useEffect(() => onConfirm((question) => new Promise((resolve) => setConfirming({ ...question, resolve }))), []);
  const confirmed = (yes: boolean) => {
    if (confirming) confirming.resolve(yes);
    setConfirming(null);
  };
  const answer = (yes: boolean) => {
    if (asking) asking.resolve(yes);
    setAsking(null);
  };
  return { asking, answer, confirming, confirmed };
}

// The kept renders the open set does not have; and the catalog character the open set belongs
// to with its standing height, for the pages that compare frames with it. Both read again when
// the set, or what they read, may have changed.
function useSetReads(name: string, version: number, tick: number, active: string | null) {
  const [newer] = useAnswer(() => api.build.newer().then((answer) => answer.ids), [name, version, tick, active],
    { initial: [] });
  const [standing] = useAnswer(
    () => (active
      ? api.catalog.standing().then((answer) => (answer.character ? { name: answer.character.name, height: answer.height } : null))
      : null),
    [active, tick], { empty: null });
  // The game's characters: the set bar groups its sets under theirs, and *belongs to…* offers them.
  const characters = useSetCharacters([version, tick]);
  return { newer: newer || [], standing, characters };
}

// The sheets the set bar opens, each on what it was opened for.
type SetBarSheets = {
  // The import sheet, open on a source ("folder" or "video").
  importing: string;
  mirroring: true;
  // The remove-set sheet and the rename-set dialog: the set each is for.
  removing: string;
  renaming: string;
  // The newest sheet or animation saved from the open set, offered to the catalog.
  assigning: Schema<"LibraryEntry">;
  // *Belongs to…*: the set whose character is asked.
  belonging: string;
  // Removing the open set's versions: all that can go, one (a version row's ×), or the ones edit's
  // versions tab ticked (`ticked`).
  versioning: { only: number | null; ticked?: number[] | null };
};

// The sheets the set bar opens, and what it asks of edit.
function useBuildSheets() {
  const sheets = useOpen<SetBarSheets>();
  // Raised to open the size dialog in edit from the set bar.
  const [sizeAsk, setSizeAsk] = useState(0);
  // Raised to show edit's colours tab from the set bar.
  const [recolourAsk, setRecolourAsk] = useState(0);
  return { ...sheets, sizeAsk, setSizeAsk, recolourAsk, setRecolourAsk };
}

export type BuildBase = ReturnType<typeof useBuildBase>;
type Build = ReturnType<typeof useBuild>;

// Everything the page reads: the state, the asks, the reads, the sheets, the page.
function useBuildBase(props: BuildStageProps) {
  const base = useBuildState(props);
  const { state, tick } = base;
  // Remembered like game export's replace (audit canvas 2026-10-23, 6A), not just for the session.
  const [replace, setReplace] = usePref("build.replace", false);
  const asks = useOverwriteAsks(replace);
  const active = state ? state.active : null;
  const reads = useSetReads(props.name, props.version, tick, active);
  const sheets = useBuildSheets();
  // The likeness check on pick, kept here so the page being made again does not lose it.
  const like = useLikeness(active);
  const Page = usePage(props.name).page;
  const track = useProgress();
  // The sets open as tabs; on the sheet place too, so the set open there has its tab in edit.
  const tabs = useOpenSets({ state, step: props.name, reread: base.reread, leave: base.leave, showBanner: base.showBanner, opening: base.opening, onStart: props.onStart });
  return { props, track, ...base, replace, setReplace, asks, ...reads, sheets, like, Page, tabs };
}

// ... and what it does, offered to the palette too.
function useBuild(props: BuildStageProps) {
  const build = useBuildBase(props);
  const actions = setActions(build);
  useBuildCommands(build, actions);
  return { ...build, actions };
}

export function BuildStage(props: BuildStageProps): JSX.Element {
  const build = useBuild(props);
  const { state, asks, actions } = build;
  if (state === null && build.failed) return <CouldNotLoad title={t("the frame sets could not be read")} error={build.failed} onRetry={build.reread} />;
  if (state === null) return <Loading {...build.opening.reading}>{t("reading the frame sets…")}</Loading>;
  if (state.sets.length === 0) return <StartBuild build={build} />;
  return (
    <div class="project">
      {props.name === "pack" || props.name === "animate" ? <SheetTabs build={build} state={state} /> : <SetTabs build={build} state={state} tabs={build.tabs} />}
      {state.active ? <>
        <SetBar step={props.name} state={state} replace={build.replace} onReplace={build.setReplace}
          onOpen={build.tabs.openSet} onNewSet={props.onNewSet} newer={build.newer} onAddNewer={actions.addNewer}
          onImport={actions.importFrom} onThisSet={actions.thisSet} onMode={props.onStart}
          onVersion={actions.makeCurrent} onRemoveVersion={actions.removeVersion} characters={build.characters} />
        <ClipBandFor build={build} state={state} />
        <FoldBandFor build={build} state={state} />
        {asks.asking && <ReplaceAsk path={asks.asking.path} onAnswer={asks.answer} />}
        {asks.confirming && <Asked question={asks.confirming} onAnswer={asks.confirmed} />}
        <div class="project build-scope">
          <StepPage build={build} state={state} />
        </div>
      </> : <NothingOpen build={build} state={state} tabs={build.tabs} />}
      <ImportFor build={build} />
      <SetSheets build={build} state={state} />
    </div>
  );
}

// The offer to fold the open set, made the old way, into the set it came from (A1).
function FoldBandFor({ build, state }: { build: Build; state: BuildState }): JSX.Element | null {
  const open = openSetOf(state);
  return open && open.fold ? <FoldBand key={open.name} set={open} onDone={build.reread} /> : null;
}

// The band on a set just made from a clip, while pick is open on it.
function ClipBandFor({ build, state }: { build: Build; state: BuildState }): JSX.Element | null {
  const note = useClipPick();
  const { onBack } = build.props;
  if (!note || !onBack || build.props.name !== "pick" || state.active !== note.set) return null;
  return <ClipPickBand note={note} onBack={onBack} onOpened={build.reread} />;
}

// A page's question before a step it cannot undo. A remove is asked as every remove is: who uses
// the thing is read as the question opens, and the button waits for it.
function Asked({ question, onAnswer }: { question: Question; onAnswer: (yes: boolean) => void }): JSX.Element {
  const title = question.title as string; // a question's title is a sentence
  const { remove } = question;
  const [used] = useAnswer(() => (remove ? remove.used() : null), [], { empty: [] });
  if (!remove) {
    return <ConfirmDialog title={title} body={question.body} action={question.action || t("remove")}
      danger={question.danger} onConfirm={() => onAnswer(true)} onClose={() => onAnswer(false)} />;
  }
  return <RemoveDialog title={title} action={question.action} goes={remove.goes}
    used={used && used.map((name): UsedRow => [name])} usedLead={remove.usedLead} stays={remove.stays}
    onConfirm={() => onAnswer(true)} onClose={() => onAnswer(false)} />;
}

type StageFolder = { input: string; count: number; revision?: unknown };

// The open set, its current version and the number its next takes, for edit's takes and save (a
// version, or one replacing the current, 3A); null for a set that keeps no versions.
function nextVersion(state: BuildState): { set: string; current: number; next: number } | null {
  const held = state.versions;
  if (!held || !state.active || !held.versions.length) return null;
  return { set: state.active, current: held.current, next: held.next ?? Math.max(...held.versions.map((each) => each.n)) + 1 };
}

// Whether "this set" offers "assign to catalog…" on this step: a page that offers it after a save
// goes through that row, so whatever takes the row out of the menu takes the offer out too.
function offersAssign(state: BuildState, step: string): boolean {
  const active = openSetOf(state);
  return thisSetRows(state.active, !!(active && active.external), step).some((row) => row !== "divider" && row.id === "assign" && !row.disabled);
}

// The open step's page on the set's stage for it, made again when the frames it reads change.
function StepPage({ build, state }: { build: Build; state: BuildState }): JSX.Element {
  const { props, Page, like, standing, sheets, actions, saved } = build;
  const { name } = props;
  const stages = state.stages;
  // A step's name is one of the stages the state holds.
  const stage = stages ? (stages as unknown as Record<string, StageFolder | undefined>)[name] : undefined;
  // The page is made again when the frames it reads change, not only when the folder does:
  // a set written over under its name, or picks saved again, leave the path as it was, and a
  // page left mounted would go on showing (and addressing by position) the frames it opened on.
  const pageKey = `${name}:${stage ? stage.input : ""}:${stage ? stage.revision : ""}` +
    (name === "pack" ? `:${props.animationsAsk || 0}:${state.sheet ?? ""}` : "");
  if (!stages || !(stages.pick.count || stages.pack.count)) {
    return <div class="host-ui"><EmptyState icon={IconFilm} title={t("no frames in this set")}>{t("Import frames into it, or open another set.")}</EmptyState></div>;
  }
  if (!Page) return <Loading>{t("reading the set…")}</Loading>;
  if (name === "pick") {
    return <LikenessProvider value={like}><Page key={pageKey} stage={stage}
      marks={like.marks} only={like.only} Toolbar={HostLikenessBar} CellAction={HostOpenIn} standing={standing} setName={state.active}
      onSaved={() => { holdClipPick(null); saved(); }} onContinue={props.onContinue} /></LikenessProvider>;
  }
  return <Page key={pageKey} stage={stage}
    onDerive={name === "edit" ? actions.derive : undefined}
    Normalise={name === "edit" ? NormaliseDialog : undefined}
    MenuButton={name === "edit" ? HostMenuButton : undefined}
    sizeAsk={name === "edit" ? sheets.sizeAsk : undefined}
    version={name === "edit" ? nextVersion(state) : undefined}
    versions={name === "edit" ? state.versions : undefined}
    onVersion={name === "edit" ? actions.makeCurrent : undefined}
    onRemoveVersions={name === "edit" ? (numbers: number[]) => sheets.open("versioning", { only: null, ticked: numbers }) : undefined}
    onRecolour={name === "edit" ? actions.recolour : undefined}
    recolourAsk={name === "edit" ? sheets.recolourAsk : undefined}
    Gallery={name === "compose" ? HostGallery : undefined}
    onStep={name === "compose" ? props.onStart : undefined}
    sheet={name === "pack" ? state.sheet ?? state.active : undefined}
    startView={name === "pack" && (props.animationsAsk || 0) > 0 ? "animations" : undefined}
    onAssign={offersAssign(state, name) ? () => actions.thisSet("assign") : undefined}
    standing={standing}
    onSaved={saved}
    onContinue={props.onContinue} />;
}

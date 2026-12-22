// The pick stage: the folder arrives measured; the selection leaves as a
// list of indices. It opens with the suggested frames picked, and while the
// person has not changed that by hand the picks follow the knobs.
//
// Its parts are pick_parts.tsx's (the head, the knobs, the size note, the grid); what it works
// out is pick_model.ts's.

import type { ComponentType, JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "./api.js";
import { FrameMenu, useFrameMenu } from "./pick_menu.js";
import { useBanner } from "../../ui/banner.js";
import { useAction } from "../../ui/action.js";
import { remember, remembered } from "./stage_hooks.js";
import { useHistory, useUndoKeys } from "../../lib/history.js";
import "./stage_keys.js";
import { DEFAULT_FLAG, percent } from "./sizes.js";
import { PicksTray } from "./pick_tray.js";
import { toggled } from "../../lib/collections.js";
import { setOfFolder } from "../../lib/format.js";
import { useClipPick } from "../../shared/clip_pick.js";
import { FrameLightbox } from "./frame_lightbox.js";
import { framesIn, sameSet, shownBy, sizeLineOf, suggestedOf } from "./pick_model.js";
import type { PickAnswer, PickFrame, Standing, Stretch } from "./pick_model.js";
import { usePickKnobs } from "./pick_knobs.js";
import { CountNote } from "./pick_count.js";
import { FrameGrid, PickHead, PickKnobsRow, SizeNote, nextDrawn, useFrameGrid } from "./pick_parts.js";
import { t, tn } from "../../lib/i18n.js";

export { EMPTY_KNOBS } from "./pick_model.js";

type Selection = Set<number>;
type Step = { selected: Selection; following: boolean };

// The picks, step by step: every change by hand is one undo step. The knobs are not in it: they
// regroup the frames the picks are made from, and are set again by hand just as easily.
function usePickSelection(selectionKey: string, frames: PickFrame[]) {
  const [selected, setSelected] = useState<Selection>(() => new Set());
  // True until the selection is changed by hand: each regroup then picks its suggestions.
  const following = useRef(true);
  const history = useHistory<Step>(selectionKey);
  useEffect(() => {
    if (following.current) setSelected(suggestedOf(frames));
  }, [frames]);
  // Only a selection made by hand is held; one that follows the suggestions is
  // worked out again, and the empty start before the frames arrive is no choice.
  useEffect(() => {
    if (!frames.length) return;
    try {
      if (following.current) sessionStorage.removeItem(selectionKey);
      else sessionStorage.setItem(selectionKey, JSON.stringify([...selected]));
    } catch (error) {
      /* a selection that will not persist is a disappointment, not a stop */
    }
  }, [selected, selectionKey]);
  const live = useRef({ selected, frames });
  live.current = { selected, frames };
  // Every change to the picks by hand comes through here, so each is one undo
  // step. `next` is a set or, as for setSelected, a function of the one held.
  // Loading and the regroups that follow the suggestions set the picks
  // directly: they are where the steps start from, not steps.
  const choose = (next: Selection | ((now: Selection) => Selection), follow = false) => {
    const now = live.current.selected;
    const set = typeof next === "function" ? next(now) : next;
    if (follow === following.current && sameSet(set, now)) return;
    history.record({ selected: now, following: following.current });
    following.current = follow;
    live.current.selected = set;
    setSelected(set);
  };
  useUndoSteps(history, following, live, setSelected);
  // Back to following the suggestions, before they arrive: what was picked by hand is one undo step.
  const follow = () => {
    if (following.current) return;
    history.record({ selected: live.current.selected, following: false });
    following.current = true;
  };
  // A selection held from an earlier look, set as it was: not a step.
  const hold = (set: Selection) => { following.current = false; setSelected(set); };
  return { selected, choose, hold, follow };
}

type Live = { current: { selected: Selection; frames: PickFrame[] } };

// Undo and redo through the picks. A step that followed the suggestions follows them as they
// are now: the knobs may have moved since.
function useUndoSteps(history: ReturnType<typeof useHistory<Step>>, following: { current: boolean }, live: Live, setSelected: (set: Selection) => void) {
  const restore = (state: Step) => {
    following.current = state.following;
    const set = state.following ? suggestedOf(live.current.frames) : state.selected;
    live.current.selected = set;
    setSelected(set);
  };
  const present = () => ({ selected: live.current.selected, following: following.current });
  useUndoKeys(
    () => { const state = history.undo(present()); if (state) restore(state); },
    () => { const state = history.redo(present()); if (state) restore(state); },
    "pick",
  );
}

// How things are looked at (the zoom, the grouping knobs unfolded), shared by every project.
function usePickView() {
  const [view, setViewNow] = useState(() => remembered("pick.view", { zoom: 120, grouping: false }, { global: true }));
  const setView = <N extends keyof typeof view>(name: N, value: (typeof view)[N]) =>
    setViewNow((now: typeof view) => {
      const next = { ...now, [name]: value };
      remember("pick.view", next, { global: true });
      return next;
    });
  return { view, setView };
}

// How tall the character is in each frame (size.py); the long part, so the grid does not wait for it.
function usePickSizes(revision: string) {
  const [sizes, setSizes] = useState<Schema<"PickSizes"> | null>(null);
  useEffect(() => {
    let isCurrent = true;
    // Unmeasured, the grid draws without the heights; the next revision measures again.
    api.pick.sizes(DEFAULT_FLAG).then((data) => isCurrent && setSizes(data)).catch(() => {});
    return () => { isCurrent = false; };
  }, [revision]);
  return sizes;
}

// The size line's own settings: only the off-size picks shown, and normalising when picks go to edit.
function useSizeSettings() {
  const [isOffOnly, setOffOnly] = useState(false);
  const [isNormalising, setNormalisingNow] = useState(() => !!remembered("pick.normalise", { on: false }).on);
  const setNormalising = (on: boolean) => {
    setNormalisingNow(on);
    remember("pick.normalise", { on });
  };
  return { isOffOnly, setOffOnly, isNormalising, setNormalising };
}

// A tag a host puts on a frame, by index.
export type Mark = { text: string; title?: string };
// The host's own action in a frame's corner.
export type CellActionProps = { index: number; frame: PickFrame };
// The host's piece at the end of the knob row, handed the frames and the selection.
export type ToolbarProps = { frames: PickFrame[]; revision: string; selected: Selection; setSelected: (change: (now: Selection) => Selection) => void };

// A host page that embeds this stage may add to it; none of these is set when
// this is the whole page. `marks` puts a tag on frames ({index: {text, title}}),
// `only` shows just the frames listed (an array of indices, or null for all),
// and `Toolbar` is drawn at the end of the knob row, handed the frames and the
// selection so it can change it. `CellAction` is drawn in the corner of each frame, handed
// its `index` and `frame`, for an action of the host's own on one frame. With `onContinue`,
// a save goes on to the next stage.
// `standing` ({name, height}) is the catalog height of the character this set belongs to: the picks are
// compared with it instead of with their own median.
type PickStageProps = {
  stage: { input: string; revision: string };
  onSaved?: (() => void) | null;
  onContinue?: (() => void) | null;
  marks?: Record<number, Mark> | null;
  only?: number[] | null;
  Toolbar?: ComponentType<ToolbarProps> | null;
  CellAction?: ComponentType<CellActionProps> | null;
  standing?: Standing | null;
  // The open set's name: a frame's right-click then offers the make list.
  setName?: string | null;
};

// The frames as last answered, and for a set number the stretch they came from: `answered` as the
// server said it, `stretch` as the band's ends stand, which a drag moves before the answer comes.
function usePickAnswer() {
  const [answer, setAnswer] = useState<PickAnswer | null>(null);
  const answered = answer?.stretch ? { stretch: answer.stretch, asked: answer.knobs.count ?? 0 } : null;
  const stretchAt = (within: [number, number] | null): Stretch | null =>
    (answered && within ? { first: within[0], last: within[1], source: "given" } : answered && answered.stretch);
  return { frames: answer ? answer.frames : NO_FRAMES, answered, stretchAt, setAnswer };
}
const NO_FRAMES: PickFrame[] = [];

// Everything the page shows: the frames and knobs, the picks, the size line and what it filters.
function usePick({ stage, only = null, standing = null, setName = null }: PickStageProps) {
  // A selection addresses frames by position, so it belongs to these frames and not to the folder.
  const selectionKey = "pick:" + stage.input + "@" + stage.revision;
  const { frames, answered, stretchAt, setAnswer } = usePickAnswer();
  const selection = usePickSelection(selectionKey, frames);
  const note = useClipPick();
  const name = setName || setOfFolder(stage.input).name;
  const isEvery = !!note && !!note.isEvery && note.set === name;
  const { knobs, isReading, counting } = usePickKnobs({ selectionKey, setName: name, revision: stage.revision, isEvery, onAnswer: setAnswer, hold: selection.hold, follow: selection.follow });
  const stretch = stretchAt(counting.within);
  const sizes = usePickSizes(stage.revision);
  const settings = useSizeSettings();
  const size = sizeLineOf(sizes, selection.selected, frames.length, standing);
  const filterOnly = settings.isOffOnly && size.offIndices.length ? size.offIndices : null;
  const shown = shownBy([only, filterOnly, framesIn(stretch, frames.length, selection.selected)]);
  const toggle = (i: number) => selection.choose((set) => toggled(set, i));
  const grid = useFrameGrid({ frames, shown, choose: selection.choose, toggle });
  return { frames, isReading, knobs, counting, answered, stretch, ...selection, size, settings, shown, toggle, grid, ...usePickView() };
}

export type PickPage = ReturnType<typeof usePick>;

export function PickStage(props: PickStageProps): JSX.Element {
  const { stage, onSaved = null, onContinue = null, standing = null } = props;
  const pick = usePick(props);
  const { frames, selected, size, settings, grid } = pick;
  const frameMenu = useFrameMenu(props.setName);
  const showBanner = useBanner();
  const saving = useAction();
  const save = () => saving.run(() => api.pick.save([...selected].sort((a, b) => a - b), stage.revision), {
    onDone: (data) => {
      showBanner.done(tn(data.written, "written to {output} ({n} frame)", "written to {output} ({n} frames)", { output: data.output }));
      // Edit opens on its normalise dialog once, for the picks just saved.
      remember("size.arm", { armed: settings.isNormalising && size.offIndices.length > 0 });
      if (onSaved) onSaved();
      if (onContinue) onContinue();
    },
  });
  const count = selected.size;
  const focused = frames[grid.focus];
  return (
    <div class="stage">
      <PickHead pick={pick} folder={stage.input} standing={standing} />
      <PickKnobsRow pick={pick} revision={stage.revision} Toolbar={props.Toolbar || null} />
      {size.survey && size.offIndices.length > 0 && <SizeNote pick={pick} standing={standing} />}
      <CountNote pick={pick} />
      <FrameGrid pick={pick} revision={stage.revision} marks={props.marks || null} CellAction={props.CellAction || null} onMenu={frameMenu.open} />
      {props.setName && <FrameMenu set={props.setName} menu={frameMenu} />}
      {frames.length > 0 && <PicksTray picks={[...selected].sort((a, b) => a - b)} frames={frames} revision={stage.revision}
        setName={props.setName || setOfFolder(stage.input).name} heights={size.heights}
        standsFor={Object.fromEntries(frames.filter((frame) => frame.stands_for).map((frame) => [frame.index, frame.stands_for!]))} // filtered just before
        viewAt={grid.viewing} onView={grid.setViewing} onFind={grid.find} onUnpick={(i) => pick.choose((set) => toggled(set, i, false))}
        onSave={save} isSaving={saving.busy}
        saveLabel={saving.busy ? t("saving…") : (count ? tn(count, "save {n} pick", "save {n} picks") : t("save picks")) + (onContinue ? " →" : "")}
        saveTitle={onContinue ? t("save the picks and go on to edit") : t("save the picks")}
        // an off-size index is in the size line's scope, so it has a drift
        drifts={Object.fromEntries(size.offIndices.filter((i) => selected.has(i)).map((i) => [i, percent(size.driftOf(i)!.drift)]))}
        next={onContinue ? settings.isNormalising && size.survey ? t("all picks at {n} px, then edit", { n: size.survey.target }) : t("then edit: cut them out") : ""} />}
      {grid.isEnlarged && focused
        ? <FrameLightbox src={api.pick.frameUrl(grid.focus, stage.revision)}
            caption={pick.knobs.knobs.by === "count"
              ? t("{name} - sharpness {sharpness}  (arrows step, space picks, esc closes)", { name: focused.name, sharpness: focused.sharpness })
              : t("{name} - run {group} of {size} - sharpness {sharpness}  (arrows step, space picks, esc closes)",
                { name: focused.name, group: focused.group, size: focused.group_size, sharpness: focused.sharpness })}
            step={(by) => grid.setFocus((at: number) => nextDrawn(at, by, frames.length, pick.shown))}
            onToggle={() => pick.toggle(grid.focus)} isPicked={selected.has(grid.focus)}
            onClose={() => grid.setEnlarged(false)} />
        : null}
    </div>
  );
}

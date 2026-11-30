// "normalise…" on edit's size strip, and "character size…" in the set bar: the open set's frames brought to one
// character height, as the set's next version (A1: the same road as resize and remove background; "…" beside the
// button saves it as a new set instead, under a name asked for).
// The dialog asks for the height and the line the frames stand on, shows every frame before and
// after with the feet aligned, and lists each frame's scale with a tick to force it either way:
// a crouch stays short by being unticked. The measuring and the maths are the server's
// (sprite_workbench.size); the pictures here are the frames themselves, moved with CSS by the
// scale and offset the server answered. The target "a frame" (TODO canvas 2026-11-18-b, S3) is one
// frame's own height, picked by its number in the table: the frames a zoom made big go back to it.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Loading } from "../../ui/empty.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { Check, Segmented } from "../../ui/toggles.js";
import { Select } from "../../ui/select.js";
import { NumberField } from "../../ui/fields.js";
import * as api from "../../lib/api.js";
import { pad } from "../../lib/format.js";
import { useAnswer } from "../../lib/hooks.js";
import { toggled } from "../../lib/collections.js";
import { percent } from "./sizes.js";
import { SaveSplitButton } from "./edit/new_set_menu.js";
import { replacesNow } from "./edit/save_choice.js";
import type { SaveChoice } from "./edit/save_choice.js";
import { MenuButton } from "../../ui/menus.js";
import { t, tn } from "../../lib/i18n.js";

const CELL = 96; // px: the height one frame is drawn at in the strips

type Anchor = Schema<"NormaliseKnobs">["anchor"];
type Resample = Schema<"NormaliseKnobs">["resample"];
type Which = "median" | "standing" | "custom" | "frame";
type View = "side" | "onion";
type SizeSurvey = Schema<"SizeSurvey">;
type SizeFrame = SizeSurvey["frames"][number];
// A survey asked with `normalise`, which always answers the line, the anchor and the scales,
// and that has a cell to draw on.
type Drawn = SizeSurvey & { cell: number[]; line: number; anchor: string; scales: (number | null)[] };

// Edit's saved character knobs: the dialog's starting point, and what it hands back.
export type CharacterKnobs = {
  target: Which; height: number | string; anchor: Anchor; flag: number | string; resample: Resample; grow?: boolean;
  reference?: number;
};
type Knobs = Omit<CharacterKnobs, "target" | "grow" | "reference"> & { which: Which; grow: boolean; reference: number };
type Standing = { name: string; height: number };

const anchors = (): [Anchor, string][] => [["feet", t("feet")], ["centre", t("centre")], ["top", t("top")]];
const resamples = (): Choice[] => [
  { value: "nearest", label: t("nearest (pixel art)") },
  { value: "smooth", label: t("smooth (Lanczos)") },
];

// Where the box's anchor line is in a frame, for the anchor in force.
function anchorY(frame: SizeFrame, anchor: string): number {
  const top = frame.top ?? 0; // a frame with no character is measured from its top
  const bottom = top + frame.height;
  return anchor === "feet" ? bottom : anchor === "centre" ? top + frame.height / 2 : top;
}

// The survey to draw, once it has a cell; asked with `normalise`, it holds the rest.
function drawnOf(survey: SizeSurvey | null): Drawn | null {
  return survey && survey.cell ? (survey as Drawn) : null; // `normalise` is always sent, see Drawn
}

type FigureProps = { index: number; frame: SizeFrame; survey: Drawn; revision: string; after: boolean; isBare?: boolean };

// One frame drawn at the strip's scale; an `after` frame is scaled about its anchor and moved
// onto the shared line, as the server places it.
function Figure({ index, frame, survey, revision, after, isBare = false }: FigureProps): JSX.Element {
  const ratio = CELL / survey.cell[1];
  const scale = after ? survey.scales[index] : null;
  const anchorAt = anchorY(frame, survey.anchor);
  const centre = (frame.left ?? 0) + frame.width / 2;
  const move = scale
    ? `transform-origin:${centre * ratio}px ${anchorAt * ratio}px;transform:translateY(${(survey.line - anchorAt) * ratio}px) scale(${scale});`
    : "";
  const src = api.build.editSourceUrl(index, Math.min(640, survey.cell[0]), revision);
  const img = <img src={src} alt={t("frame {n}, {height} px", { n: index + 1, height: frame.height })} draggable={false}
    style={`width:${survey.cell[0] * ratio}px;height:${CELL}px;${move}`} />;
  return isBare
    ? img
    : <div class="norm-fig" style={`width:${survey.cell[0] * ratio}px;height:${CELL}px`}>{img}</div>;
}

type StripProps = { label: string; survey: Drawn; revision: string; after: boolean; isOnion: boolean };

function Strip({ label, survey, revision, after, isOnion }: StripProps): JSX.Element {
  const width = survey.cell[0] * (CELL / survey.cell[1]);
  const figures = survey.frames.map((frame, i) => <Figure key={i} index={i} frame={frame}
    survey={survey} revision={revision} after={after} isBare={isOnion} />);
  return (
    <div class="norm-row">
      <span class="norm-label">{label}</span>
      <div class={"norm-strip" + (isOnion ? " onion" : "")} aria-label={t("{label}, feet aligned", { label })}>
        {isOnion ? <div class="norm-fig" style={`width:${width}px;height:${CELL}px`}>{figures}</div> : figures}
        <span class="norm-line" style={`top:${survey.line * (CELL / survey.cell[1])}px`}></span>
      </div>
    </div>
  );
}

// The knobs, from edit's saved character, and the body they send; the knobs go back to edit as
// they change, since the target, anchor and band also drive the strip behind the dialog.
function useNormaliseKnobs(character: CharacterKnobs, standing: Standing | null, onKnobs?: (knobs: CharacterKnobs) => void) {
  const [knobs, setKnobs] = useState<Knobs>(() => ({
    which: character.target === "standing" && !standing ? "median" : character.target,
    height: character.height,
    anchor: character.anchor,
    flag: character.flag,
    resample: character.resample,
    grow: !!character.grow,
    reference: character.reference || 0,
  }));
  const set = (patch: Partial<Knobs>) => setKnobs((now: Knobs) => ({ ...now, ...patch }));
  useEffect(() => {
    if (onKnobs) onKnobs({ target: knobs.which, height: knobs.height, anchor: knobs.anchor, flag: knobs.flag, resample: knobs.resample, grow: knobs.grow, reference: knobs.reference });
  }, [knobs]);
  const target = knobs.which === "custom" && Number(knobs.height) >= 1
    ? Number(knobs.height)
    : knobs.which === "standing" && standing
    ? standing.height
    : null;
  return { knobs, set, target };
}

// A tick says "this frame is rescaled": ticking one the band keeps forces it, unticking one
// the band flags keeps it as it is.
function useTicks() {
  const [forced, setForced] = useState<Set<number>>(() => new Set());
  const [kept, setKept] = useState<Set<number>>(() => new Set());
  // What a row shows at once, before the server has answered the tick: the tick itself wins.
  const isApplied = (survey: SizeSurvey, i: number): boolean =>
    survey.frames[i].height > 0 && (forced.has(i) || (!kept.has(i) && survey.scales != null && survey.scales[i] != null));
  const toggle = (survey: SizeSurvey, i: number) => {
    const isOn = isApplied(survey, i);
    setForced((was: Set<number>) => toggled(was, i, !isOn));
    setKept((was: Set<number>) => toggled(was, i, isOn));
  };
  return { forced, kept, isApplied, toggle };
}

type NormaliseDialogProps = {
  character: CharacterKnobs; standing: Standing | null; frames: unknown[]; revision: string;
  hands: () => BodyOf<"surveySize">["frames"]; busy: boolean; onClose: () => void;
  onNormalise: (knobs: Schema<"NormaliseKnobs">) => Promise<unknown>; onKnobs?: (knobs: CharacterKnobs) => void;
  // The number the set's next version takes (the button's words), and "save as a new set…": the knobs
  // and the height they bring the frames to, handed on for a name to be asked.
  next?: number | null; onNewSet?: ((knobs: Schema<"NormaliseKnobs">, goal: number | string) => void) | null;
};

// What the footer's button says: the frames changed, and the version they are saved as.
function normaliseLabel(changing: number, next: number | null | undefined, choice: SaveChoice | null): string {
  if (choice && replacesNow(choice)) {
    return tn(changing, "normalise {n} frame · replace v{v}", "normalise {n} frames · replace v{v}", { v: choice.current });
  }
  return next
    ? tn(changing, "normalise {n} frame · save v{v}", "normalise {n} frames · save v{v}", { v: next })
    : tn(changing, "normalise {n} frame · save a version", "normalise {n} frames · save a version");
}

// The knobs, the ticks and the survey they ask for.
function useNormalise({ character, standing, revision, hands, onKnobs }: NormaliseDialogProps) {
  const showBanner = useBanner();
  const { knobs, set, target } = useNormaliseKnobs(character, standing, onKnobs);
  const ticks = useTicks();
  const [view, setView] = useState<View>("side");
  const sent: Schema<"NormaliseKnobs"> = {
    target, anchor: knobs.anchor, flag: Number(knobs.flag) || 10, resample: knobs.resample, grow: knobs.grow,
    force: [...ticks.forced], keep: [...ticks.kept], reference: knobs.which === "frame" ? knobs.reference : null,
  };
  const [survey] = useAnswer(() => api.build.editSize({ frames: hands(), normalise: sent, revision }), [JSON.stringify(sent)],
    { delay: 200, onError: (error) => showBanner.error(error) });
  const isApplied = (i: number) => !!survey && ticks.isApplied(survey, i);
  const changing = survey ? survey.frames.filter((_, i) => isApplied(i)).length : 0;
  return { knobs, set, view, setView, sent, survey, isApplied, toggle: (i: number) => survey && ticks.toggle(survey, i), changing };
}

type Normalising = ReturnType<typeof useNormalise>;

// `character` is edit's saved character knobs, the starting point; `hands()` the page's hand work;
// `onNormalise(knobs)` makes the set (and closes the dialog when it is made).
export function NormaliseDialog(props: NormaliseDialogProps): JSX.Element {
  const { frames, onClose, onNormalise } = props;
  const state = useNormalise(props);
  const action = useAction({ inline: true });
  const busy = props.busy || action.busy;
  const { survey, changing } = state;
  const goal = survey ? survey.median : "?";
  return (
    <Dialog label={t("normalise character size")} size="large" wide locked={busy} onClose={onClose} className="norm-dialog">
      <DialogHeader onClose={onClose}
        title={<>{t("normalise character size")} <span class="hint norm-sub">{tn(frames.length, "{n} frame · opens from the size strip and from “this set”",
          "{n} frames · opens from the size strip and from “this set”")}</span></>} />
      <div class="dialog-body norm-body">
        <NormaliseSide state={state} standing={props.standing} goal={goal} />
        <NormaliseMain state={state} revision={props.revision} goal={goal} problem={action.problem} />
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{state.knobs.which === "frame"
          ? t("saves the set's next version at frame {n}'s {goal} px; the versions before it stay.", { n: pad(state.knobs.reference + 1, 3), goal })
          : t("saves the set's next version at {goal} px; the versions before it stay, as with resize and remove background.", { goal })}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <SaveSplitButton disabled={busy || !survey || !changing} onClick={() => action.run(() => onNormalise(state.sent))}
          label={(choice) => (busy ? t("normalising…") : normaliseLabel(changing, props.next, choice))}
          MenuButton={props.onNewSet ? MenuButton : null} onNewSet={props.onNewSet ? () => props.onNewSet!(state.sent, goal) : null} />
      </div>
    </Dialog>
  );
}

type NormaliseSideProps = { state: Normalising; standing: Standing | null; goal: number | string };

// The side: the target, where the frames stand, the band, the resample and the cell.
function NormaliseSide({ state, standing, goal }: NormaliseSideProps): JSX.Element {
  const { knobs, set, survey } = state;
  const cell = survey && survey.cell;
  const standingTarget: [Which, string][] = standing ? [["standing", `${standing.name} ${standing.height}`]] : [];
  const targets: [Which, string][] = [["median", t("set median")], ...standingTarget, ["custom", t("custom")], ["frame", t("a frame")]];
  return (
    <div class="norm-side">
      <div class="field-cap">{t("target")}</div>
      <Segmented label={t("target")} wide value={knobs.which} options={targets} onChange={(which: Which) => set({ which })} />
      {knobs.which === "custom"
        ? <NumberField label={t("height")} unit="px" min="1" max="4096" value={knobs.height}
            onInput={(e) => set({ height: e.currentTarget.value })} />
        : knobs.which === "standing"
        // "standing" is offered only when there is a standing height
        ? <p class="hint">{t("{name}'s standing height from the catalog. Every set of that character lands on the same number.", { name: standing!.name })}</p>
        : knobs.which === "frame"
        ? <p class="hint">{t("frame {n}, measured {goal} px tall. Click a frame's number in the table to make it the reference: the frames the camera zoomed in on are scaled back to it.", { n: pad(knobs.reference + 1, 3), goal })}</p>
        : <p class="hint">{t("the median of the frames that have a character in them: {goal} px", { goal })}</p>}
      <div class="field-cap">{t("place")}</div>
      <Segmented label={t("anchor")} wide value={knobs.anchor} options={anchors()} onChange={(anchor: Anchor) => set({ anchor })} />
      <NumberField label={t("flag past")} unit="%" min="1" max="100" value={knobs.flag}
        title={t("a frame this far from the target is rescaled")}
        onInput={(e) => set({ flag: e.currentTarget.value })} />
      <Select label={t("resample")} value={knobs.resample} options={resamples()}
        onChange={(e) => set({ resample: e.currentTarget.value as Resample })} /* the options are the Resample values */ />
      <Check label={cell ? t("grow the cell to fit the largest (now {width}×{height})", { width: cell[0], height: cell[1] }) : t("grow the cell to fit the largest")}
        checked={knobs.grow} onChange={(e) => set({ grow: (e.currentTarget as HTMLInputElement).checked })} /* its change comes from its checkbox */ />
      <p class="hint">{t("Frames inside the band keep their pixels. Ticking a row forces it either way, which is how a crouch stays short.")}</p>
    </div>
  );
}

type NormaliseMainProps = { state: Normalising; revision: string; goal: number | string; problem: string };

// Before and after, feet aligned, the frames' table, and why the new set was not made.
function NormaliseMain({ state, revision, goal, problem }: NormaliseMainProps): JSX.Element {
  const { view, setView, survey } = state;
  const drawn = drawnOf(survey);
  const isOnion = view === "onion";
  return (
    <div class="norm-main">
      <div class="norm-bar">
        <span class="field-cap">{t("before and after, feet aligned")}</span>
        <Segmented label={t("view")} value={view} options={[["side", t("side by side")], ["onion", t("onion skin")]]} onChange={setView} />
      </div>
      {drawn
        ? <div class="norm-strips">
            <Strip label={t("before")} survey={drawn} revision={revision} after={false} isOnion={isOnion} />
            <Strip label={t("after")} survey={drawn} revision={revision} after={true} isOnion={isOnion} />
          </div>
        : <Loading inline>{t("measuring the frames…")}</Loading>}
      {survey && <FrameTable state={state} survey={survey} goal={goal} />}
      <DialogError error={problem} />
    </div>
  );
}

type FrameTableProps = { state: Normalising; survey: SizeSurvey; goal: number | string };

type FrameNumberProps = { state: Normalising; index: number };

// A frame's number; with the target "a frame", a button that makes the frame the reference.
function FrameNumber({ state, index }: FrameNumberProps): JSX.Element {
  const { knobs, set } = state;
  const number = pad(index + 1, 3);
  if (knobs.which !== "frame") return <td class="mono">{number}</td>;
  const isReference = knobs.reference === index;
  return (
    <td class="mono">
      <button type="button" class="btn text small mono" aria-pressed={isReference}
        title={t("make frame {n} the reference", { n: number })} onClick={() => set({ reference: index })}>{number}</button>
      {isReference && <span class="norm-ref-tag">{t("reference")}</span>}
    </td>
  );
}

// Each frame's height, how far it is off, its scale, and the tick that forces it either way.
function FrameTable({ state, survey, goal }: FrameTableProps): JSX.Element {
  const { isApplied, toggle, knobs } = state;
  const goalPx = Number(goal); // the survey has answered, so the goal is its median
  return (
    <table class="norm-table" aria-label={t("frames")}>
      <thead><tr><th>{t("frame")}</th><th>{t("height")}</th><th>{t("vs {goal} px", { goal })}</th><th>{t("scale")}</th><th class="norm-apply">{t("apply")}</th></tr></thead>
      <tbody>
        {survey.frames.map((frame, i) => {
          const scale = survey.scales ? survey.scales[i] : null;
          return <tr key={i} class={knobs.which === "frame" && knobs.reference === i ? "is-reference" : undefined}>
            <FrameNumber state={state} index={i} />
            <td class="mono">{frame.height} px</td>
            <td><span class={"badge" + (frame.off ? " warn" : "")}>{percent((frame.height - goalPx) / goalPx)}</span></td>
            <td class="mono muted">{scale != null ? "×" + scale.toFixed(2) : isApplied(i) ? "…" : t("kept")}</td>
            <td class="norm-apply"><Check ariaLabel={t("rescale frame {n}", { n: i + 1 })}
              checked={isApplied(i)} onChange={() => toggle(i)} /></td>
          </tr>;
        })}
      </tbody>
    </table>
  );
}

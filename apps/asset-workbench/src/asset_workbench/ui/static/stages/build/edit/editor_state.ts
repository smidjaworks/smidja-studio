// Everything the edit stage holds, gathered (index.tsx's useEditor works on it): the frames and the
// batch, the settings, the view, the menus and dialogs up, the anchors' drafts, the refs the canvas
// work writes through, and `live`, what the handlers bound once read at the moment they run.

import type { ComponentType, RefObject } from "preact";
import { useRef, useState } from "../../../vendor/hooks.module.js";
import { useBanner } from "../../../ui/banner.js";
import { useCopy } from "../../../shared/use_copy.js";
import type { Toaster } from "../../../ui/banner.js";
import { storeFor } from "./store.js";
import type { EditStore } from "./store.js";
import { useAnchorDrafts, useCanvasRefs, useDocks, useEditSettings, useMeasure, useNewSetAsk, useSampler, useStripOpen } from "./state_parts.js";
import type { CanvasRefs, DocksState, DraftState, NewSetAskState, SamplerState, SettingsState } from "./state_parts.js";
import type { CharacterSettings, NormaliseKnobs } from "./settings.js";
import type { OnDerive } from "./actions.js";
import type { OnRecolour } from "./colour_acts.js";
import type { MenuAsk, TurnAsk } from "./frame_menus.js";
import type { CropAsk } from "./crop_model.js";
import type { MenuButtonType } from "./panel_anchors.js";
import type { SinglePicture } from "./single.js";
import { useSaveChoice } from "./save_choice.js";
import type { SaveChoice, SetVersionNumbers } from "./save_choice.js";
import { useRedrawSession } from "./redraw/session.js";
import type { RedrawSession } from "./redraw/session.js";
import { NO_SIDES } from "./model/canvas.js";
import type { Room, Sides } from "./model/canvas.js";
import type { ToolCtx } from "./tools/index.js";
import type { FrameEntry, Live, LiveState, Survey } from "./live.js";
import type { FrameWork, Point } from "./model/types.js";

// The host's normalise dialog (stages/build/normalise.tsx), behind the filmstrip's "normalise…".
type NormaliseProps = {
  character: CharacterSettings;
  standing: { name: string; height: number } | null;

  revision: string;
  pictureOf: (index: number, width: number) => string; // a frame as a save would write it
  hands: () => Record<number, FrameWork>;
  busy: boolean;
  onClose: () => void;
  onKnobs: (patch: Partial<CharacterSettings>) => void;
  onNormalise: (knobs: NormaliseKnobs) => Promise<void>;
  // The number the set's next version takes, for the button's words; null for a host without.
  next?: number | null;
  set?: string | null; // the set's name, for the title
  // "save as a new set…": the knobs go to a name asked for instead.
  onNewSet?: ((knobs: NormaliseKnobs, goal: number | string) => void) | null;
};

// `Normalise`, when the host passes one with `onDerive`, is the dialog behind the filmstrip's
// "normalise…"; it is handed the knobs, the hand work and what to derive with. `sizeAsk` is a count
// the host raises to open it from outside (the set bar's "character size…").
// `onRecolour(body)` lays a look on sets as new sets (the colours tab's "recolour · new set…");
// `recolourAsk` is a count the host raises to show the colours tab (the set bar's "recolour…").
// `standing` ({name, height}) is the catalog height of the character the set belongs to, offered as a target.
// `version` is the open set, its current version and the number its next will have, from a host that
// keeps versions: a removal, a resize or a normalise is saved as that version (A1), and "…" beside
// its button says whether it replaces the current (3A) or offers a new set instead. `versions` are
// the set's versions for the versions tab (3B), `onVersion(n)` makes one the current (the set bar's
// switch) and `onRemoveVersions(numbers)` asks to remove those (the host's RemoveVersionsDialog).
export type EditStageProps = {
  stage: { input: string; revision: string };
  onSaved?: (() => void) | null;
  onContinue?: (() => void) | null;
  onDerive?: OnDerive | null;
  onRecolour?: OnRecolour | null;
  recolourAsk?: number;
  Normalise?: ComponentType<NormaliseProps> | null;
  standing?: { name: string; height: number } | null;
  MenuButton?: MenuButtonType | null;
  sizeAsk?: number;
  version?: SetVersionNumbers | null;
  versions?: Answer<"getVersions"> | null;
  onVersion?: ((n: number) => Promise<unknown>) | null;
  onRemoveVersions?: ((numbers: number[]) => void) | null;
  // The edit page of one picture (single.tsx): the set is that picture alone, kept back into the assets.
  single?: SinglePicture | null;
};

type ViewState = ReturnType<typeof useViewState>;

// The view and what is up over it.
function useViewState() {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState<Point>({ x: 0, y: 0 });
  const [bgPreview, setBgPreview] = useState(false);
  // Where the background preview's split stands, 0 (all after) to 1 (all before).
  const [split, setSplit] = useState(0.5);
  // The layer shown on its own (alt+click its eye), and a layer whose name is asked for (F2, the
  // menu's rename).
  const [solo, setSolo] = useState<string | null>(null);
  const [nameAsk, setNameAsk] = useState<{ id: string; n: number } | null>(null);
  const [comparing, setComparing] = useState(false);
  // "saved" shows the frame at the size it will be saved at, when a size is set.
  const [sizeView, setSizeView] = useState("source");
  const [spaceHeld, setSpaceHeld] = useState(false);
  const [altHeld, setAltHeld] = useState(false);
  const [hovering, setHovering] = useState(false);
  const [hover, setHover] = useState<Point | null>(null); // the pixel the picker last read, for its nearby shades
  const [selLoop, setSelLoop] = useState<number[][] | null>(null); // the lasso's loop while it is drawn, in frame pixels
  // The right-click menu up (menus.tsx).
  const [menu, setMenu] = useState<MenuAsk | null>(null);
  // The transform tool's free turn as typed or dragged ("" when none is waiting), and the "turn by…"
  // dialog when a menu asked for it.
  const [turnText, setTurnText] = useState("");
  const [turnAsk, setTurnAsk] = useState<TurnAsk | null>(null);
  // The canvas tool's sides waiting, and what new room holds when it was picked (canvas_sizing.ts).
  const [sides, setSides] = useState<Sides>(NO_SIDES);
  const [room, setRoom] = useState<Room | null>(null);
  const [normalising, setNormalising] = useState(false);
  // "recolour · new set…" is up (recolour_dialog.tsx).
  const [recolouring, setRecolouring] = useState(false);
  // "crop…" is up (crop_dialog.tsx), on the frame it shows first.
  const [cropAsk, setCropAsk] = useState<CropAsk | null>(null);
  // The frames "remove this frame…" (a tile's menu, Del on the filmstrip) asks about.
  const [removeAsk, setRemoveAsk] = useState<number[] | null>(null);
  return {
    zoom, setZoom, pan, setPan, bgPreview, setBgPreview, split, setSplit, solo, setSolo, nameAsk, setNameAsk, comparing, setComparing,
    sizeView, setSizeView, spaceHeld, setSpaceHeld, altHeld, setAltHeld, hovering, setHovering, hover, setHover,
    selLoop, setSelLoop, menu, setMenu, turnText, setTurnText, turnAsk, setTurnAsk, sides, setSides, room, setRoom, normalising, setNormalising,
    recolouring, setRecolouring, cropAsk, setCropAsk, removeAsk, setRemoveAsk,
  };
}

type SetState = ReturnType<typeof useSetState>;

// The set: its frames, the one on the canvas, the batch, what is saved, busy, and a tick that
// draws again.
function useSetState(store: EditStore) {
  const [frames, setFrames] = useState<FrameEntry[]>([]);
  const [active, setActive] = useState(0);
  const [checked, setChecked] = useState<Set<number>>(() => new Set());
  // The last batch checked that was not every frame, for the scope row's "checked" after "this frame".
  const lastChecked = useRef<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(store.saved);
  const [tick, setTick] = useState(0);
  // How tall the character is in each frame (size.py).
  const [survey, setSurvey] = useState<Survey | null>(null);
  return {
    frames, setFrames, active, setActive, checked, setChecked, lastChecked, busy, setBusy, saved, setSaved,
    tick, bump: () => setTick((was) => was + 1), survey, setSurvey,
  };
}

export type EditorState = EditStageProps & ViewState & SetState & SettingsState & DocksState & SamplerState & DraftState & CanvasRefs & NewSetAskState & {
  folder: string;
  store: EditStore;
  showBanner: Toaster;
  copy: ReturnType<typeof useCopy>;
  stripOpen: boolean;
  setStripOpen: (open: boolean) => void;
  measure: boolean;
  setMeasure: (on: boolean) => void;
  live: Live;
  // What a save makes of the current version (3A), null for a host that keeps none.
  saveChoice: SaveChoice | null;
  // What the set remembers of *with AI* (redraw/), and whether that way is on.
  redraw: RedrawSession;
  isAi: boolean;
  ctxRef: RefObject<ToolCtx | null>;
  surveyRef: { current: Survey | null };
};

// Whether the frames can be redrawn with AI here: a set kept in versions, not one picture.
export const canRedraw = (props: EditStageProps): boolean => !!(props.version && props.onDerive && !props.single);

export function useEditorState(props: EditStageProps): EditorState {
  const folder = props.stage.input;
  const store = storeFor(folder, props.stage.revision);
  const set = useSetState(store);
  const view = useViewState();
  const docks = useDocks();
  const live = useRef({} as LiveState); // written on every render (useEditor), before any handler reads it
  const surveyRef = useRef<Survey | null>(null);
  const redraw = useRedrawSession(canRedraw(props) ? props.version!.set : null); // canRedraw asks for the version
  return {
    ...props, folder, store, ...set, ...view, ...docks,
    ...useEditSettings(store, !!props.onDerive, set.setSaved),
    ...useStripOpen(),
    ...useNewSetAsk(),
    ...useMeasure(folder, () => set.setSurvey(null)),
    ...useSampler(),
    ...useAnchorDrafts(),
    ...useCanvasRefs(),
    showBanner: useBanner(),
    copy: useCopy(),
    live,
    saveChoice: useSaveChoice(props.version),
    redraw,
    isAi: redraw.state.way === "ai",
    ctxRef: useRef<ToolCtx | null>(null),
    surveyRef,
  };
}

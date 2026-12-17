// The dialogs whose renders outlive them, drawn over whatever place is shown (make from canvas
// 2026-11-15, 4A): edit… (an instruction, or a picture's prompt rewritten), change view, make moves and a cell's missing directions;
// and recolour (5A), which renders nothing and is drawn here only so any place can open it.
// So are the dialogs that wait for a model (state/dialog_tasks.ts: steps from writing, prompts
// from the board, and split a picture into layers and describe an image, which wait their turn on
// the render line): closed while it works, the pill opens them again.
// A place opens one through state/dialog_sessions.ts (`openRotate`, `openMoves`, `openEdit`,
// `openDirections`); the jobs pill's strip and the toasts open it again, from any place and after
// a reload. A dialog that renders registers here: its words for the pill (`registerDialogWords`)
// and how it is drawn from its session (`DRAWN`).

import type { JSX } from "preact";
import { useEffect } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { closeDialog, forgetSession, keepSessions, loadSessions, registerDialogWords, sessionOf, useDialogSessions } from "../state/dialog_sessions.js";
import type { DialogSession } from "../state/dialog_sessions.js";
import { undoCut } from "../state/dialog_tasks.js";
import { useDialogWatch, useTaskEndings } from "../state/dialog_watch.js";
import { EDIT, EditPicturesDialog, LOOK, VARIANT, isVariantSession } from "../shared/edit_pictures.js";
import type { EditOpen } from "../shared/edit_pictures.js";
import { LOOK_MODE, variantOf } from "../shared/edit_modes.js";
import { sendVariant } from "./variant_generate.js";
import { RotateDialog } from "../shared/rotate_dialog.js";
import { ROTATE } from "../shared/rotate_model.js";
import type { RotateLive, RotateOpen, RotateSession } from "../shared/rotate_model.js";
import { RECOLOUR } from "../shared/recolour_open.js";
import type { RecolourLive, RecolourOpen } from "../shared/recolour_open.js";
import { RecolourPictureDialog } from "../shared/recolour_picture.js";
import { MOVES, MovesDialog } from "../stages/build/moves.js";
import type { MovesLive, MovesOpen } from "../stages/build/moves.js";
import { cellOf } from "../stages/catalog/cell_drawer.js";
import { DIRECTIONS } from "../stages/catalog/directions.js";
import { NewVariationDialog, VARIATION, variationTitle } from "../stages/catalog/new_variation.js";
import type { VariationLive, VariationOpen } from "../stages/catalog/new_variation.js";
import type { DirectionsOpen, Session as DirectionsSession } from "../stages/catalog/directions.js";
import { DirectionsDialog } from "../stages/catalog/directions_dialog.js";
import { STEPS, StepsDialog } from "../panels/story/sentence.js";
import type { StepsLive, StepsOpen } from "../panels/story/sentence.js";
import { FrameEditSheet } from "../stages/build/frame_edit.js";
import { FRAME_EDIT } from "../shared/set_make.js";
import type { FrameEditLive, FrameEditOpen } from "../shared/set_make.js";
import { REDRAW, showRedraw } from "../stages/build/edit/redraw/session.js";
import type { RedrawOpen } from "../stages/build/edit/redraw/session.js";
import { useBanner } from "../ui/banner.js";
import { LevelSplitDialog, SPLIT } from "../panels/level/split.js";
import type { SplitLive, SplitOpen } from "../panels/level/split.js";
import { BOARD_PROMPTS, PromptsDialog } from "../panels/board/prompts_dialog.js";
import type { PromptsLive, PromptsOpen } from "../panels/board/prompts_dialog.js";
import { DESCRIBE, DescribeDialog } from "../stages/prompts/describe_dialog.js";
import type { DescribeLive, DescribeOpen } from "../stages/prompts/describe_dialog.js";
import type { Shell } from "./shell.js";

type DrawnProps = { session: DialogSession; live: unknown; shell: Shell };

const nameOf = (session: DialogSession): string => (session.props as RotateOpen).source.name;

registerDialogWords(ROTATE, {
  title: (session) => t("change view · {name}", { name: nameOf(session) }),
  reopen: (session) => ((session.state as RotateSession | null)?.phase === "clipping" ? t("see the clips…") : t("pick the views…")),
});
registerDialogWords(MOVES, {
  title: (session) => t("make moves · {name}", { name: nameOf(session) }),
  reopen: () => t("pick the clips…"),
});
// One session for the pictures, an edit or a variant by what was asked (TODO canvas 2026-11-18,
// E1); a variant session from before (`variant:<key>`) still says so by its kind.
const isVariantOf = (session: DialogSession): boolean => isVariantSession(session.kind, session.state, session.props);
const EDIT_WORDS = {
  title: (session: DialogSession) => (isVariantOf(session) ? variantOf((session.props as EditOpen).pictures)
    : t("edit with a pipeline · {what}", { what: tn((session.props as EditOpen).pictures.length, "{n} picture", "{n} pictures") })),
  reopen: (session: DialogSession) => (isVariantOf(session) ? t("see the variants…") : t("see the edits…")),
  isReviewed: true,
};
registerDialogWords(EDIT, EDIT_WORDS);
registerDialogWords(VARIANT, EDIT_WORDS);
registerDialogWords(LOOK, {
  title: (session) => LOOK_MODE.title((session.props as EditOpen).pictures),
  reopen: () => t("see the pictures…"),
  isReviewed: true,
});
registerDialogWords(VARIATION, {
  title: (session) => variationTitle((session.props as VariationOpen).base.name),
  reopen: () => t("see the pictures…"),
  isReviewed: true,
});
registerDialogWords(DIRECTIONS, {
  title: (session) => t("missing directions · {name}", { name: (session.props as DirectionsOpen).name }),
  reopen: (session) => ((session.state as DirectionsSession | null)?.phase === "clips" ? t("see the clips…") : t("pick the views…")),
});

registerDialogWords(STEPS, {
  title: (session) => t("steps from writing · {name}", { name: (session.props as StepsOpen).quest.name }),
  reopen: () => t("see the steps…"),
});

registerDialogWords(FRAME_EDIT, {
  title: (session) => t("edit with a pipeline · {what}", { what: (session.props as FrameEditOpen).set }),
  reopen: () => t("make the set…"),
});
registerDialogWords(REDRAW, {
  title: (session) => t("redraw · {set}", { set: (session.props as RedrawOpen).set }),
  reopen: () => t("choose the frames…"),
});
// The picture a describe or a split reads, once one is chosen: its strip and its row on the line say it.
const pickedOf = (session: DialogSession): string | null =>
  (session.state as { picked?: { name?: string } | null } | null)?.picked?.name || null;

registerDialogWords(SPLIT, {
  title: (session) => {
    const picked = pickedOf(session);
    return picked ? t("split · {name}", { name: picked }) : t("split into layers · {name}", { name: (session.props as SplitOpen).area.name });
  },
  reopen: () => t("place the layers…"),
});
registerDialogWords(BOARD_PROMPTS, {
  title: (session) => {
    const open = session.props as PromptsOpen;
    return t("prompts from {what}", { what: open.name || tn(open.things, "{n} thing", "{n} things") });
  },
  reopen: () => t("see the prompts…"),
});

registerDialogWords(DESCRIBE, {
  title: (session) => {
    const picked = pickedOf(session);
    return picked ? t("describe · {name}", { name: picked }) : t("describe an image");
  },
  reopen: () => t("see what it saw…"),
});

function RotateDrawn({ session, live }: DrawnProps): JSX.Element {
  const open = session.props as RotateOpen;
  return <RotateDialog source={open.source} character={open.character} onClose={closeDialog}
    onAdded={(live as RotateLive | null)?.onAdded} />;
}

// The sheet a move set made opens the build half: the place's own way, else the shell's.
function MovesDrawn({ session, live, shell }: DrawnProps): JSX.Element {
  const open = session.props as MovesOpen;
  const callbacks = (live || {}) as MovesLive;
  const onOpen = callbacks.onOpen || shell.actions.built;
  return <MovesDialog source={open.source} character={open.character} onOpen={onOpen}
    onClose={() => { closeDialog(); callbacks.onClosed?.(); }} />;
}

// Where an edit's or a variant's results wait (gaps canvas 6B): assets, to review, those tagged so;
// by run, each under the band that names its picture.
const toResults = (shell: Shell, tag: string): void => shell.actions.visitAssets({ state: "to_review", q: "tag:" + tag });

// Edit…, an edit or a variant (and a variant session from before, by its kind): a prompt's "open in
// generate" hands the picture and its prompt to the prompts step as a row.
function EditDrawn({ session, shell }: DrawnProps): JSX.Element {
  const open = session.props as EditOpen;
  return <EditPicturesDialog kind={session.kind} pictures={open.pictures} variant={session.kind === VARIANT || open.variant} text={open.text}
    onResults={(isVariant) => toResults(shell, isVariant ? "variant" : "edited")}
    onGenerate={(row) => { sendVariant(shell, row); }} onClose={closeDialog} />;
}

// A look's picture: its first result is the look's, the rest wait in assets with it.
function LookDrawn({ session, shell }: DrawnProps): JSX.Element {
  const open = session.props as EditOpen;
  return <EditPicturesDialog pictures={open.pictures} look={open.look} text={open.text} onResults={() => toResults(shell, "look")} onClose={closeDialog} />;
}

// Recolour renders nothing on the line, so nothing is kept of it: closed, its session is forgotten.
function RecolourDrawn({ session, live }: DrawnProps): JSX.Element {
  const open = session.props as RecolourOpen;
  return <RecolourPictureDialog source={open.source} variant={!!open.variant} onMade={(live as RecolourLive | null)?.onMade}
    onClose={() => forgetSession(session.id)} />;
}

// A new variation of a base, from the catalog as it is now: what it makes is read again, and the
// place that opened it hears (the characters list chooses it).
function VariationDrawn({ session, live, shell }: DrawnProps): JSX.Element | null {
  const { catalog } = shell.core;
  const open = session.props as VariationOpen;
  useEffect(() => { if (!catalog.data) catalog.reload(); }, []);
  const base = catalog.data?.characters.find((character) => character.id === open.base.id);
  if (!catalog.data || !base) return null;
  const onMade: VariationLive["onMade"] = (made) => { catalog.reload(); (live as VariationLive | null)?.onMade?.(made); };
  return <NewVariationDialog base={base} data={catalog.data} onMade={onMade} onResults={() => toResults(shell, "variation")} onClose={closeDialog} />;
}

// A cell's missing directions, from the catalog as it is now (read when the catalog was never shown).
function DirectionsDrawn({ session, shell }: DrawnProps): JSX.Element | null {
  const { catalog } = shell.core;
  const open = session.props as DirectionsOpen;
  useEffect(() => { if (!catalog.data) catalog.reload(); }, []);
  if (!catalog.data) return null;
  const { owner, type, rows, directions } = cellOf(catalog.data, open);
  if (!owner || !type) return null;
  return <DirectionsDialog owner={owner} type={type} rows={rows} directions={directions}
    view={catalog.data.game ? catalog.data.game.view : null}
    act={catalog.act} reload={catalog.reload} onUseProject={shell.actions.openProjectAt} onClose={closeDialog} />;
}

// Steps from writing: the writer is a task (state/dialog_tasks.ts); once its steps are added, done.
function StepsDrawn({ session, live }: DrawnProps): JSX.Element {
  const onAdded = (count: number): void => { forgetSession(session.id); (live as StepsLive | null)?.onAdded(count); };
  return <StepsDialog sessionId={session.id} quest={(session.props as StepsOpen).quest} onAdded={onAdded} onClose={closeDialog} />;
}

// A frame set's edit: the set it makes is said here, so every place that opens it hears the same.
function FrameEditDrawn({ session, live }: DrawnProps): JSX.Element {
  const showBanner = useBanner();
  const open = session.props as FrameEditOpen;
  const onMade: FrameEditLive["onMade"] = (built) => {
    closeDialog();
    showBanner.done(tn(built.frames.length, "made {name}: {n} frame edited from {from}; {from} is unchanged",
      "made {name}: {n} frames edited from {from}; {from} is unchanged", { name: built.name, from: open.set }));
    (live as FrameEditLive | null)?.onMade(built);
  };
  return <FrameEditSheet {...open} onMade={onMade} onClose={closeDialog} />;
}

// A set redrawn with AI has no dialog: its new frames are chosen in the editor, which opens on it.
function RedrawDrawn({ session, shell }: DrawnProps): null {
  const { set } = session.props as RedrawOpen;
  const { core } = shell;
  useEffect(() => {
    closeDialog();
    showRedraw(set);
    api.build.open(set).then(() => {
      core.projects.bump();
      core.place.setPlace("projects");
      core.steps.setStage(core.activeId, "edit");
    }).catch((error) => core.showBanner.error(error));
  }, []);
  return null;
}

// Split a picture into layers: the split is a task; once its layers are placed, done. The editor
// that opened it hears, when it is still there.
function SplitDrawn({ session, live }: DrawnProps): JSX.Element {
  const onPlaced = (): void => { forgetSession(session.id); (live as SplitLive | null)?.onPlaced(); };
  // Closed on its results, it is over (they stay in assets); closed before, it is kept as it was.
  const onClose = (): void => ((session.state as { results?: unknown } | null)?.results ? forgetSession(session.id) : closeDialog());
  return <LevelSplitDialog sessionId={session.id} open={session.props as SplitOpen} onPlaced={onPlaced} onClose={onClose} />;
}

// Prompts from the board: the writer is a task; seen once written, the session is done.
function BoardPromptsDrawn({ session, live }: DrawnProps): JSX.Element {
  return <PromptsDialog sessionId={session.id} open={session.props as PromptsOpen} live={live as PromptsLive | null}
    onDone={() => forgetSession(session.id)} onClose={closeDialog} />;
}

// Describe an image: describing is a task; inserted, or closed while nothing runs, it is forgotten.
function DescribeDrawn({ session, live }: DrawnProps): JSX.Element {
  return <DescribeDialog sessionId={session.id} initial={(session.props as DescribeOpen).initial} live={live as DescribeLive | null}
    onDone={() => forgetSession(session.id)} onClose={closeDialog} />;
}

// How each kind's dialog is drawn from its session.
const DRAWN: Record<string, (props: DrawnProps) => JSX.Element | null> = {
  [ROTATE]: RotateDrawn, [MOVES]: MovesDrawn, [EDIT]: EditDrawn, [VARIANT]: EditDrawn, [LOOK]: LookDrawn, [VARIATION]: VariationDrawn, [DIRECTIONS]: DirectionsDrawn,
  [RECOLOUR]: RecolourDrawn, [STEPS]: StepsDrawn, [FRAME_EDIT]: FrameEditDrawn, [REDRAW]: RedrawDrawn,
  [SPLIT]: SplitDrawn,
  [BOARD_PROMPTS]: BoardPromptsDrawn, [DESCRIBE]: DescribeDrawn,
};

// The sessions are the open project's: read once its preferences are, and not written in between.
// A task of the project before is stopped, and said, before its session goes.
function useProjectSessions(shell: Shell): boolean {
  const isReady = shell.prefsFor === shell.prefsKey;
  const stopTasks = useTaskEndings();
  keepSessions(isReady);
  useEffect(() => {
    if (!isReady) return;
    stopTasks();
    loadSessions();
    // What a task cut off by a reload had made for nothing (a tab for prompts never written) goes.
    undoCut(api.projects.opened()).then((undone) => { if (undone) shell.core.projects.bump(); });
  }, [shell.prefsKey, isReady]);
  return isReady;
}

export function SessionDialogs({ shell }: { shell: Shell }): JSX.Element | null {
  const isReady = useProjectSessions(shell);
  useDialogWatch(isReady);
  const { opened } = useDialogSessions();
  const session = opened && sessionOf(opened.id);
  const Drawn = session && DRAWN[session.kind];
  if (!session || !Drawn) return null;
  return <Drawn key={session.id} session={session} live={opened.live} shell={shell} />;
}

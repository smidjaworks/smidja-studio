// "Make N more ▸" in a cell's drawer (feature ideas canvas, 4A·3): the directions an animation
// lacks, made from one it has. Each is a mirror of its opposite (at once, linked into the slot
// for review), or "edit + clip": one frame of the set it has, seen from the new side through an
// edit pipeline (you pick one of its seeds), then a clip from that view through an image-to-video
// pipeline, which the build steps make into sprites by hand. Asking for a step's renders closes the
// dialog (make from canvas 2026-11-15, 4A): the title bar's jobs pill follows them, and its
// strip's button opens the dialog again where it was, after a reload too (the session is
// state/dialog_sessions.ts's; the shell draws the dialog, app/session_dialogs.tsx).
//
// This holds what the dialog asks and does (its words for the views and the clips, its session,
// the runs it starts); directions_dialog.tsx draws it.

import { modelPrompt } from "../../lib/model_prompts.js";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useProgress } from "../../state/progress.js";
import { forgetSession, openDialog, sessionId, useSessionState } from "../../state/dialog_sessions.js";
import { useLaunch } from "../../state/dialog_watch.js";
import { startEdit } from "../../shared/edit_render.js";
import { directionLabel, directionText } from "../../shared/catalog_status.js";
import { stillText, viewOf, viewText } from "../../shared/views.js";
import { cameraOf } from "../../shared/game_view.js";
import type { View } from "../../shared/game_view.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import type { Act, AnimType, CatalogAnimation, CatalogLink, UseProject } from "./state.js";

// The character (or asset) whose cell it is.
export type DirectionsOwner = { id: string; name: string; description?: string };
export type MadeBy = "mirror" | "edit" | "skip";
// What one missing direction is made by, its view's and its clip's words, and the view picked.
export type DirectionRow = { choice: MadeBy; instruction: string; motion: string; pick: string | null };
export type Phase = "ask" | "views" | "clips";
export type Session = { phase: Phase; rows: Record<string, DirectionRow> };
export type SlotRows = Record<string, CatalogAnimation | undefined>;
export type DirectionsDialogProps = {
  owner: DirectionsOwner;
  type: AnimType;
  rows: SlotRows;
  directions: string[];
  view?: View | null;
  act: Act;
  reload: () => unknown;
  onUseProject: UseProject;
  onClose: () => void;
};
type Workflow = Schema<"Workflow">;

export const OPPOSITE: Record<string, string> = { left: "right", right: "left", up_left: "up_right", up_right: "up_left", down_left: "down_right", down_right: "down_left" };
// Which way the character moves in the clip (model prompts move.way.*).
const MOVES: Record<string, string> = {
  up: "move.way.up", down: "move.way.down", left: "move.way.left", right: "move.way.right",
  up_left: "move.way.up_left", up_right: "move.way.up_right",
  down_left: "move.way.down_left", down_right: "move.way.down_right",
};
export const SEEDS = 4;
const SNAP_COLOURS = 16;
const viewFor = (d: string, camera: string): string => viewText(viewOf(d), modelPrompt("view.keep_pixels"), camera);
const moveNote = (type: AnimType, d: string): string =>
  modelPrompt("move.note", { name: type.name, way: modelPrompt(MOVES[d]) }, type.loops ? "loop" : null);

// The dialog's kind among the dialog sessions; a cell's session is `dirs:<owner id>:<type id>`.
export const DIRECTIONS = "dirs";
// What the dialog is opened with (kept with its session): the cell, and its name for the jobs pill.
export type DirectionsOpen = { kind: "cell" | "assetAnim" | "lookAnim"; ownerId: string; typeId: string; name: string };

// The missing directions of a cell, opened from any place: the shell draws the dialog from the
// catalog as it is then (app/session_dialogs.tsx).
export const openDirections = (open: DirectionsOpen): void => openDialog(DIRECTIONS, `${open.ownerId}:${open.typeId}`, open);

const usable = (kind: string) => (workflow: Workflow): boolean => workflow.type === kind && (workflow.needs || []).length > 0;
const pipelineOptions = (list: ReadonlyArray<Workflow>): Array<{ value: string; label: string }> =>
  list.map((workflow) => ({ value: workflow.ref, label: `${workflow.name.replace(/\.json$/, "")} · ${workflow.scope}` }));
// The mirror's new frame set: its source's name and the direction.
export const mirrorName = (from: CatalogLink, d: string): string => `${from.ref}-${d.replace(/_/g, "-")}`;

// The frame set a direction is linked to, if any.
export const linkedOf = (rows: SlotRows) => (d: string | undefined): CatalogLink | null => {
  const source = d === undefined ? null : rows[d]?.source;
  return source && source.kind === "frameset" ? source : null;
};

// The directions linked, the set the others are made from (a side one first), and those missing.
function planOf(rows: SlotRows, directions: string[]) {
  const linked = linkedOf(rows);
  const have = directions.filter(linked);
  const base = linked(have.find((d) => d === "left" || d === "right") || have[0]);
  const missing = directions.filter((d) => !linked(d) && !(rows[d] && rows[d]?.status === "approved"));
  return { linked, have, base, missing };
}

// The session of this cell's dialog: where it had reached, or a fresh ask with every missing
// direction mirrored where its opposite has a set, else edited.
function useSession(id: string, missing: string[], start: (d: string) => DirectionRow) {
  const { state: session, update } = useSessionState<Session>(id, () => ({
    phase: "ask", rows: Object.fromEntries(missing.map((d) => [d, start(d)])),
  }));
  const setRow = (d: string, change: Partial<DirectionRow>) => update((now) => ({ ...now, rows: { ...now.rows, [d]: { ...now.rows[d], ...change } } }));
  // The session goes, and its runs with it.
  const forget = () => forgetSession(id);
  return { session, update, setRow, forget, launch: useLaunch(id) };
}

// The open project's folder (null for none; undefined while asked), and the pipelines once it is
// the set's, with the ones the dialog remembers.
function usePlace(base: CatalogLink | null, setProblem: (problem: string) => void) {
  const [open, setOpen] = useState<string | null | undefined>(undefined);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [editWf, setEditWf] = usePref("frame_edit.workflow", "");
  const [clipWf, setClipWf] = usePref("directions.clip_workflow", "");
  const look = () => api.state().then((state) => setOpen(state.folder)).catch(() => setOpen(null));
  useEffect(() => { look(); }, []);
  const isHere = !!base && open === base.project;
  useEffect(() => {
    if (!isHere) return;
    api.generate.workflows().then((answer) => {
      setWorkflows(answer.workflows);
      const edits = answer.workflows.filter(usable("image"));
      const clips = answer.workflows.filter(usable("video"));
      if (edits.length && !edits.some((w) => w.ref === editWf)) setEditWf(edits[0].ref);
      if (clips.length && !clips.some((w) => w.ref === clipWf)) setClipWf(clips[0].ref);
    }).catch((e) => setProblem(errorText(e)));
  }, [isHere]);
  const editOptions = pipelineOptions(workflows.filter(usable("image")));
  const clipOptions = pipelineOptions(workflows.filter(usable("video")));
  return { open, look, isHere, editWf, setEditWf, clipWf, setClipWf, editOptions, clipOptions };
}

// The knobs under the table: the start frame, snapping the views, tagging the clips.
function useKnobs() {
  const [start, setStart] = useState("1");
  const [snap, setSnap] = usePref("frame_edit.snap", true);
  const [tag, setTag] = usePref("directions.tag", true);
  return { start, setStart, snap, setSnap, tag, setTag };
}

// Everything the dialog shows and does: the set it makes from, the session, the place and its
// pipelines, the knobs, and the runs.
export function useDirections(props: DirectionsDialogProps) {
  const { owner, type, rows, directions, view = null } = props;
  const camera = cameraOf(view);
  const sessionKey = `${owner.id}:${type.id}`;
  const plan = planOf(rows, directions);
  const id = sessionId(DIRECTIONS, sessionKey);
  const kept = useSession(id, plan.missing, (d) => ({
    choice: OPPOSITE[d] && plan.linked(OPPOSITE[d]) ? "mirror" : "edit",
    instruction: viewFor(d, camera), motion: `${owner.description || owner.name}, ${moveNote(type, d)}`, pick: null,
  }));
  const [busy, setBusy] = useState(false);
  const [drafting, setDrafting] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const place = usePlace(plan.base, setProblem);
  const knobs = useKnobs();
  const order = plan.missing.filter((d) => kept.session.rows[d]);
  const mirrors = order.filter((d) => kept.session.rows[d].choice === "mirror");
  const edits = order.filter((d) => kept.session.rows[d].choice === "edit");
  const viewKey = (d: string) => `${id}:${d}:view`;
  const clipKey = (d: string) => `${id}:${d}:clip`;
  const state = { ...plan, ...kept, ...place, ...knobs, order, mirrors, edits, viewKey, clipKey, camera, busy, setBusy, drafting, setDrafting, problem, setProblem };
  return { ...state, ...useRuns(props, state) };
}

type DirectionsState = ReturnType<typeof planOf> & ReturnType<typeof useSession> & ReturnType<typeof usePlace> & ReturnType<typeof useKnobs> & {
  order: string[]; mirrors: string[]; edits: string[]; viewKey: (d: string) => string; clipKey: (d: string) => string; camera: string;
  setBusy: (busy: boolean) => void; setDrafting: (d: string | null) => void; setProblem: (problem: string | null) => void;
};

// The runs: the mirrors at once and the views on the render line, then a clip from each view picked.
function useRuns({ owner, type, act, reload, onClose }: DirectionsDialogProps, state: DirectionsState) {
  const track = useProgress();
  const { base, session, edits, viewKey, clipKey } = state;
  const slot = (d: string, change: Partial<BodyOf<"saveCatalogAnimation">>) =>
    api.catalog.animations.save({ character_id: owner.id, anim_type_id: type.id, directions: [d], ...change });
  const label = (d: string) => `${owner.name} · ${type.name} · ${directionLabel(d)}`;
  const mirror = async (d: string) => {
    const from = state.linked(OPPOSITE[d]) as CatalogLink; // a mirror is offered only where its opposite is linked
    const built = await api.build.mirror({ name: mirrorName(from, d), source: from.ref } as BodyOf<"mirrorFrameSet">); // flip is left to the server's default, horizontal
    await slot(d, { status: "needs_review", source: { kind: "frameset", ref: built.name, project: base?.project } });
  };
  const renderView = (d: string) => startEdit(track, viewKey(d), {
    workflow: state.editWf, set: base?.ref, frames: [Math.max(0, (Number(state.start) || 1) - 1)],
    instruction: session.rows[d].instruction.trim(), seeds: SEEDS, ...(state.snap ? { snap: SNAP_COLOURS } : {}),
    label: `${label(d)} · view`,
  }, t("{name} · {side} view", { name: `${owner.name} ${type.name}`, side: directionText(d) }), SEEDS);
  // Step 1: the mirrors at once, and the views on the render line.
  const begin = async () => {
    state.setBusy(true);
    state.setProblem(null);
    try {
      for (const d of state.mirrors) await mirror(d);
      for (const d of edits) renderView(d);
      if (state.mirrors.length) reload();
      if (edits.length) {
        state.update({ phase: "views" });
        state.launch(tn(edits.length * SEEDS, "rendering {n} view of {name}. Carry on; it is followed in the title bar.",
          "rendering {n} views of {name}. Carry on; they are followed in the title bar.", { name: `${owner.name} ${type.name}` }));
      } else { state.forget(); onClose(); }
    } catch (e) {
      state.setProblem(errorText(e));
    } finally {
      state.setBusy(false);
    }
  };
  // Step 2: a clip from each picked view.
  const clips = () => {
    for (const d of edits) {
      const row = session.rows[d];
      if (!row.pick) continue;
      startEdit(track, clipKey(d), {
        workflow: state.clipWf, images: [row.pick], instruction: row.motion.trim(), seeds: 1,
        label: label(d),
        ...(state.tag ? { tags: [owner.name, type.name, directionLabel(d)] } : {}),
      }, t("{name} · {side} clip", { name: `${owner.name} ${type.name}`, side: directionText(d) }), 1);
      act(slot(d, { status: "in_progress" }), null);
    }
    state.update({ phase: "clips" });
    const asked = edits.filter((d) => session.rows[d].pick).length;
    state.launch(tn(asked, "rendering {n} clip of {name}. Carry on; it is followed in the title bar.",
      "rendering {n} clips of {name}. Carry on; they are followed in the title bar.", { name: `${owner.name} ${type.name}` }));
  };
  return { begin, clips, ...useWriter(owner, type, state) };
}

// Drafting a clip's words with the writer, and done.
function useWriter(owner: DirectionsOwner, type: AnimType, state: DirectionsState) {
  const draft = (d: string) => {
    state.setDrafting(d);
    api.prompts.motion({ still: stillText(owner.description || owner.name, viewOf(d), state.camera), note: moveNote(type, d) })
      .then((made) => state.setRow(d, { motion: made.prompt }))
      .catch((e) => state.setProblem(errorText(e)))
      .finally(() => state.setDrafting(null));
  };
  const finish = (onClose: () => void) => {
    state.forget();
    onClose();
  };
  return { draft, finish };
}

export type Directions = ReturnType<typeof useDirections>;

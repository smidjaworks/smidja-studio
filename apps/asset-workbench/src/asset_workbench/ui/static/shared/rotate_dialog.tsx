// Change view, "rotate" in the code (rotate character canvas 2026-10-27, 2A): one picture of a character seen from the sides
// chosen on a pad around it (change view canvas 2026-11-17, C2a). Each side is an `edit` render of the picture through an image
// pipeline that takes one (Qwen-Image edit), with a few seeds; you pick one view per side, and
// the picks are kept in the library, or added to a character's references. A clip of each side
// may follow (rotate pick canvas 2026-10-30, H): every side is animated on its own, so the views
// never make one frame set. Asking for the renders closes the dialog (make from canvas 2026-11-15,
// 4A): they wait on the render line, the title bar's jobs pill follows them, and its strip's
// button opens the dialog again where it was, after a reload too (state/dialog_sessions.ts holds
// the session). It is "change view…" of the make list (shared/make_list.tsx), drawn by the shell
// over any place (app/session_dialogs.tsx).
//
// The steps are rotate_ask.tsx (the picture, the direction pad and each side's words) and rotate_pick.tsx (the picks, the clips and where
// they land); what they work out is rotate_model.ts's.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { forgetSession, sessionId, useSessionState } from "../state/dialog_sessions.js";
import { useLaunch } from "../state/dialog_watch.js";
import { canEdit, canClip } from "./edit_render.js";
import { cameraOf, useGameView } from "./game_view.js";
import { usePref } from "../lib/prefs.js";
import { isSeedChoice } from "./render_options.js";
import { t } from "../lib/i18n.js";
import { ComfyNotice } from "./comfy_status.js";
import { useWorkflowPref, useWorkflows } from "./edit_workflows.js";
import { useEditKnobs } from "./edit_knobs.js";
import { useBackdrop } from "./backdrop.js";
import { fullPictureUrl } from "./send_side.js";
import { ROTATE, newSession } from "./rotate_model.js";
import type { RotateCharacter, RotateSession, RotateSource } from "./rotate_model.js";
import { AskBody, AskFoot } from "./rotate_ask.js";
import { ClipsBody, ClipsFoot, LandingBody, LandingFoot, PickBody, PickFoot } from "./rotate_pick.js";


// The pipelines and the remembered knobs: how many seeds, from the picture's own, the enhancer,
// snap, generate's knobs (the longest side sent said of `source`).
function useRotateKnobs(source: RotateSource) {
  const workflows = useWorkflows();
  const [workflow, setWorkflow] = useWorkflowPref("rotate.workflow", workflows, canEdit);
  const [seeds, setSeeds] = usePref("rotate.seeds", 4, { valid: isSeedChoice });
  const [snap, setSnap] = usePref("rotate.snap", false);
  // The picture's own seed first, the others after it: the closest a view is likely to come.
  const [sameSeed, setSameSeed] = usePref("rotate.same_seed", true);
  // A prompt enhancer (an LLM rewriting the instruction before every picture) is the slow part
  // of a Qwen edit; skipped, the instruction goes to the model as written.
  const [skipEnhancer, setSkipEnhancer] = usePref("rotate.skip_enhancer", true);
  // Generate's knobs, as a variant has them: the size, the seed strategy (`rotate.strategy`) and
  // the pipeline's optional parameters.
  const editKnobs = useEditKnobs(workflow, "rotate", { pipelines: workflows, src: fullPictureUrl(source) });
  const backdrop = useBackdrop();
  const [clipWorkflow, setClipWorkflow] = useWorkflowPref("rotate.clip_workflow", workflows, canClip);
  return {
    workflows, workflow, setWorkflow, seeds, setSeeds, snap, setSnap, sameSeed, setSameSeed, skipEnhancer, setSkipEnhancer,
    editKnobs, backdrop, clipWorkflow, setClipWorkflow,
  };
}

type RotateDialogProps = {
  source: RotateSource;
  character?: RotateCharacter | null;
  onClose: () => void;
  onAdded?: ((answer: Answer<"addCharacterReferences">) => void) | null;
};

// Everything a step reads: the picture, the session, the knobs, the request running, and the way out.
function useRotate({ source, character = null, onClose, onAdded = null }: RotateDialogProps) {
  const id = sessionId(ROTATE, source.key);
  const { state: session, update } = useSessionState<RotateSession>(id, newSession);
  const runKey = (side: string) => `${id}:${side}`;
  // The session goes, and its runs with it.
  const finish = () => { forgetSession(id); onClose(); };
  return {
    source, character, onClose, onAdded, session, update, runKey, finish, launch: useLaunch(id),
    // How the game is seen goes into every view's words (the camera), unless one was written by hand.
    camera: cameraOf(useGameView()) as string,
    track: useProgress(), showBanner: useBanner(), knobs: useRotateKnobs(source), action: useAction({ inline: true }), drafting: useState<string | null>(null),
  };
}

export type Rotate = ReturnType<typeof useRotate>;

type RotateShellProps = { rotate: Rotate; className: string; foot: ComponentChildren; children: ComponentChildren };

// The dialog every step draws in: the title, the step's body with the problem under it, its foot
// (each step's own `DialogFoot`).
function RotateShell({ rotate, className, foot, children }: RotateShellProps): JSX.Element {
  const { source, onClose, action, knobs, session } = rotate;
  const pipeline = session.phase === "clips" ? knobs.clipWorkflow : knobs.workflow;
  return (
    <Dialog label={t("change view")} size="tool" wide className={"rot " + className} locked={action.busy} onClose={onClose}>
      <DialogHeader title={t("change the view of {name}", { name: source.name })} onClose={onClose} />
      <div class="dialog-body"><ComfyNotice compact pipeline={pipeline} />{children}<DialogError error={action.problem} /></div>
      {foot}
    </Dialog>
  );
}

// `source`: {key, name, thumb, seed, render?, library?} (rotate_model.ts). `character` ({id, name})
// offers the picks as its references; `onAdded(answer)` hears they were added. Every step draws in
// the one shell, so the dialog stays open (and keeps the focus) from one step to the next.
export function RotateDialog(props: RotateDialogProps): JSX.Element {
  const rotate = useRotate(props);
  const { phase } = rotate.session;
  if (phase === "ask") return <RotateShell rotate={rotate} className="rot-asking" foot={<AskFoot rotate={rotate} />}><AskBody rotate={rotate} /></RotateShell>;
  if (phase === "pick") return <RotateShell rotate={rotate} className="rot-pick" foot={<PickFoot rotate={rotate} />}><PickBody rotate={rotate} /></RotateShell>;
  if (phase === "clips") return <RotateShell rotate={rotate} className="rot-pick" foot={<ClipsFoot rotate={rotate} />}><ClipsBody rotate={rotate} /></RotateShell>;
  return <RotateShell rotate={rotate} className="rot-pick" foot={<LandingFoot rotate={rotate} />}><LandingBody rotate={rotate} /></RotateShell>;
}

// Change view, "rotate" in the code (rotate character canvas 2026-10-27, 2A): one picture of a character seen from the sides
// chosen on a compass around it. Each side is an `edit` render of the picture through an image
// pipeline that takes one (Qwen-Image edit), with a few seeds; you pick one view per side, and
// the picks are kept in the library, or added to a character's references. A clip of each side
// may follow (rotate pick canvas 2026-10-30, H): every side is animated on its own, so the views
// never make one frame set. The renders wait on the render line with the dialog closed; opened
// again, it carries on where it was. Opened from a render in the gallery or the library, or from
// a character's portrait in the catalog.
//
// The steps are rotate_ask.tsx (the compass) and rotate_pick.tsx (the picks, the clips and where
// they land); what they work out is rotate_model.ts's.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { canEdit, forgetEdit } from "./edit_render.js";
import { cameraOf, useGameView } from "./game_view.js";
import { usePref } from "../lib/prefs.js";
import { t } from "../lib/i18n.js";
import { useWorkflowPref, useWorkflows } from "./edit_workflows.js";
import { SEEDS, canClip, newSession } from "./rotate_model.js";
import type { RotateCharacter, RotateSession, RotateSource } from "./rotate_model.js";
import { AskBody, AskFoot } from "./rotate_ask.js";
import { ClipsBody, ClipsFoot, LandingBody, LandingFoot, PickBody, PickFoot } from "./rotate_pick.js";

// What the dialog had reached, by picture: it outlives the dialog, not a reload (deliberately
// module state, so closing it while the renders run loses nothing).
const sessions = new Map<string, RotateSession>();

// The session of this picture, and a change to it that is remembered for the next opening.
function useRotateSession(sourceKey: string) {
  const [session, setSession] = useState<RotateSession>(() => sessions.get(sourceKey) || newSession());
  const update = (change: Partial<RotateSession> | ((now: RotateSession) => Partial<RotateSession>)) => setSession((now) => {
    const next = { ...now, ...(typeof change === "function" ? change(now) : change) };
    sessions.set(sourceKey, next);
    return next;
  });
  return { session, update };
}

// The pipelines and the remembered knobs: how many seeds, from the picture's own, the enhancer, snap.
function useRotateKnobs() {
  const workflows = useWorkflows();
  const [workflow, setWorkflow] = useWorkflowPref("rotate.workflow", workflows, canEdit);
  const [seeds, setSeeds] = usePref("rotate.seeds", 4, { valid: (count: unknown) => SEEDS.includes(count as number) });
  const [snap, setSnap] = usePref("rotate.snap", false);
  // The picture's own seed first, the others after it: the closest a view is likely to come.
  const [sameSeed, setSameSeed] = usePref("rotate.same_seed", true);
  // A prompt enhancer (an LLM rewriting the instruction before every picture) is the slow part
  // of a Qwen edit; skipped, the instruction goes to the model as written.
  const [skipEnhancer, setSkipEnhancer] = usePref("rotate.skip_enhancer", true);
  const [clipWorkflow, setClipWorkflow] = useWorkflowPref("rotate.clip_workflow", workflows, canClip);
  return {
    workflows, workflow, setWorkflow, seeds, setSeeds, snap, setSnap, sameSeed, setSameSeed, skipEnhancer, setSkipEnhancer,
    clipWorkflow, setClipWorkflow,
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
  const { session, update } = useRotateSession(source.key);
  const runKey = (id: string) => `rotate:${source.key}:${id}`;
  const finish = () => {
    for (const side of session.asked) forgetEdit(runKey(side.id));
    for (const id of session.clipped) forgetEdit(`${runKey(id)}:clip`);
    sessions.delete(source.key);
    onClose();
  };
  return {
    source, character, onClose, onAdded, session, update, runKey, finish,
    // How the game is seen goes into every view's words (the camera), unless one was written by hand.
    camera: cameraOf(useGameView()) as string,
    track: useProgress(), showBanner: useBanner(), knobs: useRotateKnobs(), action: useAction({ inline: true }), drafting: useState<string | null>(null),
  };
}

export type Rotate = ReturnType<typeof useRotate>;

type RotateShellProps = { rotate: Rotate; className: string; foot: ComponentChildren; children: ComponentChildren };

// The dialog every step draws in: the title, the step's body with the problem under it, its foot.
export function RotateShell({ rotate, className, foot, children }: RotateShellProps): JSX.Element {
  const { source, onClose, action } = rotate;
  return (
    <Dialog label={t("change view")} size="large" className={"rot " + className} locked={action.busy} onClose={onClose}>
      <DialogHeader title={t("change the view of {name}", { name: source.name })} step={source.step || ""} onClose={onClose} />
      <div class="dialog-body">{children}{action.problem && <p class="rot-err" role="alert">{action.problem}</p>}</div>
      <div class="dialog-footer">{foot}</div>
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

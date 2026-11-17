// The missing-directions dialog (directions.ts says what it does): no linked direction, the set
// in another project, then its three phases: ask what makes each direction, pick the views, and
// where the clips land.

import type { ComponentChildren, JSX } from "preact";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { EmptyState, GoTo, Loading } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { Check, Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Captioned, NumberField, TextField } from "../../ui/fields.js";
import { directionText, statusMeta } from "../../shared/catalog_status.js";
import { folderName } from "../../lib/format.js";
import { t, tn, tw, w, errorText } from "../../lib/i18n.js";
import { OPPOSITE, SEEDS, mirrorName, useDirections } from "./directions.js";
import type { DirectionRow, Directions, DirectionsDialogProps, Phase } from "./directions.js";
import { ClipLanding, ViewPick } from "./directions_runs.js";
import type { CatalogLink } from "./state.js";

export type { DirectionsOwner } from "./directions.js";

const STEPS = [w("views"), w("you pick"), w("clips"), w("build sprites"), w("review")];
// What a Check's box says now.
const checkedOf = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked; // a Check is a checkbox

type ShellProps = { title: string; step: string; isBusy: boolean; problem: string | null; foot: ComponentChildren; onClose: () => void; children?: ComponentChildren };

function Shell({ title, step, isBusy, problem, foot, onClose, children }: ShellProps): JSX.Element {
  return (
    <Dialog label={t("missing directions")} size="large" wide className="dirs" locked={isBusy} onClose={onClose}>
      <DialogHeader title={title} step={step} onClose={onClose} />
      <div class="dialog-body dirs-body">{children}<DialogError error={problem} /></div>
      <div class="dialog-footer">{foot}</div>
    </Dialog>
  );
}

// `owner` and `type` are the cell's; `rows` its slots by direction, `directions` all it should have;
// `view` how the game is seen, whose camera goes into each view's words.
export function DirectionsDialog(props: DirectionsDialogProps): JSX.Element {
  const { owner, type, onClose } = props;
  const dirs = useDirections(props);
  const { base } = dirs;
  const shell = (body: ComponentChildren, foot: ComponentChildren) => (
    <Shell title={t("{owner}'s {type}: the missing directions", { owner: owner.name, type: type.name })} step={base ? t("has {these} ({ref})", { these: dirs.have.map(directionText).join(", "), ref: base.ref }) : ""}
      isBusy={dirs.busy} problem={dirs.problem} foot={foot} onClose={onClose}>{body}</Shell>
  );
  if (!base) {
    return shell(<EmptyState inline icon={IconFilm} title={t("no direction linked")}>{t("Link one direction of {type} to a frame set in this drawer's source first; the others are made from it.", { type: type.name })}</EmptyState>, <button type="button" class="btn text" onClick={onClose}>{t("close")}</button>);
  }
  if (dirs.open === undefined) return shell(<Loading inline>{t("looking at the open project…")}</Loading>, null);
  if (!dirs.isHere) return shell(<Elsewhere base={base} />, <ElsewhereFoot dirs={dirs} base={base} props={props} />);
  const phase = dirs.session.phase;
  const steps = <Steps phase={phase} />;
  if (phase === "ask") return shell(<>{steps}<AskBody dirs={dirs} props={props} base={base} /></>, <AskFoot dirs={dirs} onClose={onClose} />);
  if (phase === "views") return shell(<>{steps}<ViewsBody dirs={dirs} /></>, <ViewsFoot dirs={dirs} onClose={onClose} />);
  return shell(<>{steps}<ClipsBody dirs={dirs} props={props} /></>, <button type="button" class="btn filled" onClick={() => dirs.finish(onClose)}>{t("done")}</button>);
}

type BaseProps = { base: CatalogLink };

// The set is in another project: its renders go on that project's line.
function Elsewhere({ base }: BaseProps): JSX.Element {
  return (
    <p class="hint">{t("{ref} is in {project}, and its renders go on that project's render line. Open it here; the catalog stays where it is.",
      { ref: base.ref, project: folderName(base.project) })}</p>
  );
}

type ElsewhereFootProps = BaseProps & { dirs: Directions; props: DirectionsDialogProps };

function ElsewhereFoot({ dirs, base, props }: ElsewhereFootProps): JSX.Element {
  const handleOpen = () => {
    dirs.setBusy(true);
    props.onUseProject(base.project).then(dirs.look).catch((e) => dirs.setProblem(errorText(e))).finally(() => dirs.setBusy(false));
  };
  return (
    <>
      <button type="button" class="btn text" onClick={props.onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={dirs.busy} onClick={handleOpen}>
        {t("open {project}", { project: folderName(base.project) })}</button>
    </>
  );
}

type StepsProps = { phase: Phase };

function Steps({ phase }: StepsProps): JSX.Element {
  const onAt = { ask: 0, views: 1, clips: 2 }[phase];
  return (
    <ol class="dirs-steps">{STEPS.map((name, i) => (
      <li key={name} class={i === onAt ? "on" : ""}>
        <span>{i + 1}</span>{tw(name)}</li>
    ))}</ol>
  );
}

type AskBodyProps = { dirs: Directions; props: DirectionsDialogProps; base: CatalogLink };

// Phase 1: the pipelines, what makes each direction, and the knobs.
function AskBody({ dirs, props, base }: AskBodyProps): JSX.Element {
  const { owner, type, rows, directions } = props;
  return (
    <>
      <Pipelines dirs={dirs} />
      <div class="dirs-table" role="table" aria-label={t("directions")}>
        <div class="dirs-row head" role="row"><span>{t("direction")}</span><span>{t("made by")}</span><span>{t("start frame and view")}</span><span>{t("the clip")}</span></div>
        {directions.filter(dirs.linked).map((d) => (
          <div key={d} class="dirs-row has" role="row">
            <b>{directionText(d)}</b><span class="hint">{t("has it")}</span><span>{dirs.linked(d)?.ref}</span><span class="hint">{rows[d] && statusMeta(rows[d].status).label}</span></div>
        ))}
        {dirs.order.map((d) => <AskRow key={d} direction={d} row={dirs.session.rows[d]} dirs={dirs} />)}
        {dirs.order.length === 0 && <p class="hint">{t("Every direction is linked or approved.")}</p>}
      </div>
      <div class="dirs-opts">
        <NumberField label={t("start frame")} value={dirs.start} min={1} onInput={(e) => dirs.setStart(e.currentTarget.value)} />
        <Check label={t("snap the views to {ref}'s colours", { ref: base.ref })} checked={dirs.snap} onChange={(e) => dirs.setSnap(checkedOf(e))} />
        <Check label={t("tag the clips {owner} · {type} · their direction", { owner: owner.name, type: type.name })} checked={dirs.tag} onChange={(e) => dirs.setTag(checkedOf(e))} />
      </div>
    </>
  );
}

type DirsProps = { dirs: Directions };

// The edit and clip pipelines, or what to import first.
function Pipelines({ dirs }: DirsProps): JSX.Element {
  return (
    <div class="dirs-pipes">
      {dirs.editOptions.length
        ? <Captioned label={t("edit pipeline")}>
          <SelectBox label={t("edit pipeline")} value={dirs.editWf} options={dirs.editOptions} onChange={(e) => dirs.setEditWf(e.currentTarget.value)} /></Captioned>
        : <EmptyState inline needs title={t("needs a pipeline that takes a picture")}
            action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an edit workflow, one with a Load Image node.")}</EmptyState>}
      {dirs.clipOptions.length
        ? <Captioned label={t("clip pipeline")}>
          <SelectBox label={t("clip pipeline")} value={dirs.clipWf} options={dirs.clipOptions} onChange={(e) => dirs.setClipWf(e.currentTarget.value)} /></Captioned>
        : <EmptyState inline needs title={t("needs a video pipeline that starts from a picture")}
            action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an image-to-video workflow.")}</EmptyState>}
    </div>
  );
}

type AskRowProps = { direction: string; row: DirectionRow; dirs: Directions };

// One missing direction: mirror, edit + clip (its view's and clip's words) or skip.
function AskRow({ direction: d, row, dirs }: AskRowProps): JSX.Element {
  const opposite = dirs.linked(OPPOSITE[d]);
  const canMirror = !!(OPPOSITE[d] && opposite);
  return (
    <div class="dirs-row" role="row">
      <b>{directionText(d)}</b>
      <Segmented label={t("{direction} made by", { direction: directionText(d) })} value={row.choice} onChange={(choice) => dirs.setRow(d, { choice })}
        options={[{ value: "mirror", label: t("mirror"), disabled: !canMirror, title: canMirror ? t("{ref}, flipped", { ref: opposite?.ref }) : t("no {direction} to flip", { direction: directionText(OPPOSITE[d] || "opposite") }) },
          ["edit", "edit + clip"], ["skip", "skip"]]} />
      {row.choice === "mirror"
        ? <span class="dirs-span hint">{opposite?.ref}, flipped: the same frames, no clip; at once, for review</span>
        : row.choice === "skip" ? <span class="dirs-span hint">{t("left as it is")}</span>
        : (
          <>
            <TextField label={t("{side} view", { side: directionText(d) })} value={row.instruction}
              onInput={(e) => dirs.setRow(d, { instruction: e.currentTarget.value })} />
            <div class="dirs-clip">
              <TextField label={t("{side} clip", { side: directionText(d) })} value={row.motion} onInput={(e) => dirs.setRow(d, { motion: e.currentTarget.value })} />
              <button type="button" class="btn text small" disabled={dirs.drafting !== null}
                title={t("ask the writer for the clip's prompt")} onClick={() => dirs.draft(d)}>{dirs.drafting === d ? t("drafting…") : t("draft with the writer")}</button>
            </div>
          </>
        )}
    </div>
  );
}

type FootProps = { dirs: Directions; onClose: () => void };

// What starting does now, and the button that starts it.
function AskFoot({ dirs, onClose }: FootProps): JSX.Element {
  const { mirrors, edits, session } = dirs;
  const isReady = dirs.order.length > 0 && (!edits.length || (!!dirs.editWf && !!dirs.clipWf
    && edits.every((d) => session.rows[d].instruction.trim() && session.rows[d].motion.trim())));
  const now = (d: string) => mirrorName(dirs.linked(OPPOSITE[d]) as CatalogLink, d); // a mirror is offered only where its opposite is linked
  return (
    <>
      <span class="hint grow">{[
        mirrors.length && t("now: {what}", { what: mirrors.map(now).join(", ") }),
        edits.length && tn(edits.length, "{renders} renders ({n} view × {seeds} seeds); {n} clip after your picks",
          "{renders} renders ({n} views × {seeds} seeds); {n} clips after your picks", { renders: edits.length * SEEDS, seeds: SEEDS }),
      ].filter(Boolean).join(" · ")}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={dirs.busy || !isReady} onClick={dirs.begin}>{dirs.busy ? t("starting…")
        : [mirrors.length && t("make {what}", { what: mirrors.map(directionText).join(", ") }), edits.length && t("render the views")].filter(Boolean).join(", ")}</button>
    </>
  );
}

// Phase 2: each view's seeds, one to pick.
function ViewsBody({ dirs }: DirsProps): JSX.Element {
  return (
    <>
      {dirs.edits.map((d) => <ViewPick key={d} direction={d} runKey={dirs.viewKey(d)} row={dirs.session.rows[d]}
        onPick={(pick) => dirs.setRow(d, { pick })} />)}
      <p class="hint">{t("The views are on the render line; close this and they go on. The ones not picked stay in assets.")}</p>
    </>
  );
}

function ViewsFoot({ dirs, onClose }: FootProps): JSX.Element {
  const pickedCount = dirs.edits.filter((d) => dirs.session.rows[d].pick).length;
  return (
    <>
      <span class="hint grow">{t("{n} of {count} picked", { n: pickedCount, count: dirs.edits.length })}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("close")}</button>
      <button type="button" class="btn filled" disabled={!dirs.edits.some((d) => dirs.session.rows[d].pick)} onClick={dirs.clips}>
        {tn(pickedCount, "render {n} clip", "render {n} clips")}</button>
    </>
  );
}

type ClipsBodyProps = { dirs: Directions; props: DirectionsDialogProps };

// Phase 3: where each clip lands, and what comes after.
function ClipsBody({ dirs, props }: ClipsBodyProps): JSX.Element {
  return (
    <>
      {dirs.edits.filter((d) => dirs.session.rows[d].pick).map((d) => <ClipLanding key={d} direction={d}
        runKey={dirs.clipKey(d)} />)}
      <p class="hint">{t("From here it is the usual build steps: open the clip in assets, build sprites from it, pick, cut out and save the sheet onto {owner}'s {type}. The slot is set to in progress.",
        { owner: props.owner.name, type: props.type.name })}</p>
    </>
  );
}

// "recolour…" on a picture, from anywhere one is shown (make from canvas 2026-11-15, 5A): the
// picture big on the left (recolour_view.tsx), the colour work edit's colours tab does on the
// right (colour_panel.tsx: the groups by hue, the picked group's knobs, the looks). What it makes
// is a new picture beside the old one, kept in assets and linked to what it was made from; the
// source is never changed. For a catalog character's picture the side offers its variant, and
// the look laid on its frame sets too. It renders nothing on the line: the dialog stays open
// while the server writes, then closes with a toast that shows what was made.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import type { PictureRef } from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { useAction } from "../ui/action.js";
import type { Action } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { Check } from "../ui/toggles.js";
import { ColourPanel } from "./colour_panel.js";
import { useColourWork } from "./colour_work.js";
import type { ColourSource, ColourWork } from "./colour_work.js";
import { openHistoryItem } from "./history.js";
import type { RecolourMade } from "./recolour_open.js";
import { RecolourView } from "./recolour_view.js";
import type { ViewMode } from "./recolour_view.js";
import type { RotateSource } from "./rotate_model.js";
import { t, tn } from "../lib/i18n.js";

type Plan = Answer<"pictureRecolourPlan">;
type Options = { variant: boolean; sets: boolean };

const refOf = (source: RotateSource): PictureRef => (source.library ? { library_id: source.library } : { render_id: source.render as string });
const urlOf = (source: RotateSource): string => (source.library ? api.library.imageUrl(source.library) : api.generate.imageUrl(source.render as string));

// The picture's groups and looks, on the server: the groups are found as the dialog opens and
// kept nowhere, so one changed by hand is only read again.
function usePictureSource(picture: PictureRef): ColourSource {
  const showBanner = useBanner();
  const groups = () => api.recolourPicture.groups(picture).then((found) => found.table);
  return {
    groups,
    find: groups,
    change: (table) => api.recolourPicture.read(table).then((read) => read.table),
    looks: () => api.recolourPicture.plan(picture).then((plan) => plan.looks),
    keepLook: (look) => api.recolourPicture.keepLook({ ...picture, ...look }),
    forgetLook: (name) => api.recolourPicture.forgetLook(name, picture).then((left) => left.looks),
    failed: (error) => showBanner.error(error as Error), // what an api call throws
  };
}

// What was made, as the done toast says it.
function madeLine(made: RecolourMade): string {
  const parts = [t("kept {name} in assets", { name: made.picture.label })];
  if (made.sets.length) parts.push(tn(made.sets.length, "{n} new set", "{n} new sets"));
  if (made.variant) parts.push(t("variation {name}", { name: made.variant.name }));
  return parts.join(" · ");
}

type KeepOptionsProps = { plan: Plan | null; options: Options; onOptions: (options: Options) => void; busy: boolean };

// The two things a character's picture can take with it, under the colour work; nothing for another picture.
function KeepOptions({ plan, options, onOptions, busy }: KeepOptionsProps): JSX.Element | null {
  const character = plan?.character;
  const sets = plan?.sets || [];
  if (!character && !sets.length) return null;
  return (
    <div class="rcp-keep">
      {character && <Check label={t("a variation in the catalog")} checked={options.variant} disabled={busy}
        title={t("a character made as a variation of {name}, the new picture its portrait", { name: character.name })}
        onChange={() => onOptions({ ...options, variant: !options.variant })} />}
      {sets.length > 0 && <Check label={t("also its sets ({n})", { n: sets.length })} checked={options.sets} disabled={busy}
        title={t("the look laid on {sets} too, each as a new set; the originals stay", { sets: sets.map((set) => set.name).join(", ") })}
        onChange={() => onOptions({ ...options, sets: !options.sets })} />}
    </div>
  );
}

type FootProps = { action: Action; isReady: boolean; onClose: () => void; onKeep: () => void };

// What it makes, and the two ends.
function RecolourFoot({ action, isReady, onClose, onKeep }: FootProps): JSX.Element {
  return (
    <div class="dialog-footer">
      <span class="hint grow">{t("a new picture beside this one, kept in assets and linked to what it was made from")}</span>
      <button type="button" class="btn text" disabled={action.busy} onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={!isReady || action.busy} aria-busy={action.busy} onClick={onKeep}>{action.busy ? t("recolouring…") : t("keep the recolour")}</button>
    </div>
  );
}

type SideProps = { colours: ColourWork; busy: boolean; children?: ComponentChildren };

// The colour work beside the picture, and what it makes too under it; until the groups are found
// it says what is going on.
function RecolourSide({ colours, busy, children }: SideProps): JSX.Element {
  const { table } = colours;
  const palette = () => (table ? table.groups.map((group) => group.colour) : []);
  return (
    <div class="rcp-side colours-section">
      {table === undefined && <p class="panel-hint" role="status">{t("finding the colours…")}</p>}
      {table && !table.groups.length && <p class="panel-hint">{t("no colours in this picture")}</p>}
      {table && table.groups.length > 0 && <ColourPanel colours={colours} busy={busy || colours.isFinding} palette={palette}
        words={{ refind: t("find the colours again"), noLooks: t("none kept yet. A look is what happens to each group, kept by name for this picture and what was made from the same source.") }} />}
      {children}
    </div>
  );
}

type MakeRecolour = { source: RotateSource; variant?: boolean; onMade: (made: RecolourMade) => void };

// The work on one picture's colours and keeping it, for the dialog and for the colours view of a
// picture's page (stages/assets/picture_colours.tsx).
export function useRecolour({ source, variant = false, onMade }: MakeRecolour) {
  const picture = refOf(source);
  const showBanner = useBanner();
  const colours = useColourWork(usePictureSource(picture), [source.key]);
  const [plan] = useAnswer(() => api.recolourPicture.plan(picture), [source.key], { onError: (error) => showBanner.error(error) });
  const [options, setOptions] = useState<Options>({ variant, sets: false });
  const action = useAction({ inline: true });
  const keep = () => action.run(
    () => api.recolourPicture.make({ ...picture, name: colours.worn, groups: colours.moved, table: colours.table!, ...options }), // kept only with groups
    {
      onDone: (made) => {
        showBanner.done(madeLine(made), { ms: 15000, action: { label: t("show it"), onClick: () => openHistoryItem({ kind: "library", id: made.picture.id }) } });
        onMade(made);
      },
    },
  );
  return { url: urlOf(source), colours, plan, options, setOptions, action, keep, isReady: !!colours.paint };
}

type Recolour = ReturnType<typeof useRecolour>;

// The colour work, and for a character's picture what it makes too.
export function RecolourPane({ recolour }: { recolour: Recolour }): JSX.Element {
  const { colours, plan, options, setOptions, action } = recolour;
  return (
    <RecolourSide colours={colours} busy={action.busy}>
      <KeepOptions plan={plan} options={options} onOptions={setOptions} busy={action.busy} />
      <DialogError error={action.problem} />
    </RecolourSide>
  );
}

type RecolourPictureProps = { source: RotateSource; variant?: boolean; onClose: () => void; onMade?: ((made: RecolourMade) => void) | null };

export function RecolourPictureDialog({ source, variant = false, onClose, onMade = null }: RecolourPictureProps): JSX.Element {
  const recolour = useRecolour({ source, variant, onMade: (made) => { onMade?.(made); onClose(); } });
  const { colours, plan, action } = recolour;
  const [mode, setMode] = useState<ViewMode>("after");
  const facts = plan ? `${plan.character ? plan.character.name + " · " : ""}${plan.picture.width}×${plan.picture.height}` : source.step || "";
  return (
    <Dialog label={t("recolour a picture")} size="large" locked={action.busy} onClose={onClose} className="rcp-dialog">
      <DialogHeader title={t("recolour {name}", { name: source.name })} step={facts} onClose={onClose} />
      <div class="dialog-body rcp-body">
        <RecolourView url={recolour.url} colours={colours} mode={mode} onMode={setMode} />
        <RecolourPane recolour={recolour} />
      </div>
      <RecolourFoot action={action} isReady={recolour.isReady} onClose={onClose} onKeep={recolour.keep} />
    </Dialog>
  );
}

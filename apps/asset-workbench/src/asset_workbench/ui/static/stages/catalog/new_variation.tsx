// catalog › make › a variation… (variations canvas 2026-11-17, N1): the variant dialog
// (shared/edit_pictures.tsx) aimed at a new variation of a base. It starts from one of four:
// - her picture: her portrait through the edit pipeline, her own prompt changed where the
//   variation differs (a variant's box), with presets that say a form;
// - a picture I have: a picture already kept becomes its portrait; nothing is rendered;
// - items: her portrait and an item's picture, as one set, with an instruction (a look's
//   picture once was);
// - a recolour: recolour on her portrait, its "a variant in the catalog" ticked (that makes the
//   variation, named by the look).
// A name and the types it owns from the start (ticked ones get planned rows in every direction;
// the rest follow the base) go with the first three. Rendering, the variation is made first
// (`POST /catalog/characters/variation`), then the edit goes on the line with `portrait_of` = its
// id: the server gives it the first picture as the render lands, whether this page is open or not.
// Like every dialog that renders, it is a session (state/dialog_sessions.ts) drawn by the shell
// (app/session_dialogs.tsx): it closes as the render goes on the line and the jobs pill follows it.
// Asked again after a failure, the variation it made is used again, not made twice. Closed before
// it is asked, what was chosen and typed stays with the base (`variationDrafts`) for the next time.
// A tool (approved 2026-12-19, D24): *start from* heads the left and the pictures that go in stand
// on the stage under it; name and prompt lead the column, the pipeline and its options close it.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { DialogStage, TwoPane } from "../../ui/two_pane.js";
import { EmptyState } from "../../ui/empty.js";
import { useProgress } from "../../state/progress.js";
import { forgetSession, openDialog, sessionId, useSessionState } from "../../state/dialog_sessions.js";
import { useLaunch } from "../../state/dialog_watch.js";
import { useEditRun, startEdit } from "../../shared/edit_render.js";
import { heldIds } from "../../shared/held_picture.js";
import { EditFields, EditInput, EditSent, EditText, PipelineField, bodyOf, lookBody, useEditForm } from "../../shared/edit_pictures.js";
import type { EditForm, KeptWords } from "../../shared/edit_pictures.js";
import type { EditPicture } from "../../shared/edit_modes.js";
import { openRecolour } from "../../shared/recolour_open.js";
import { SlotFigure, SlotStage, lookSlots } from "../../shared/edit_slots.js";
import { Thumb } from "../../shared/thumb.js";
import * as api from "../../lib/api.js";
import { t, tw } from "../../lib/i18n.js";
import { createDrafts, useDraft } from "../../lib/unsaved.js";
import { useLibrary } from "./portrait.js";
import { LinkField } from "./link_field.js";
import type { FieldLink } from "./link_field.js";
import { HER_MODE, ITEMS_MODE, VARIATION, VARIATION_PRESETS, asPicture, askedAgain, itemPictures, itemsText, renders, variationTitle, wordsKeyOf } from "./new_variation_model.js";
import type { Asked, ItemPicture, Start } from "./new_variation_model.js";
import { ItemField, NameField, OwnTypes, StartBar } from "./new_variation_fields.js";
import type { CatalogData, Character } from "./state.js";

export { VARIATION };

// The variation made: by the route, or by recolour (`variant`).
export type MadeVariation = { id: string; name: string };
// What the session is opened with (JSON), and the callbacks of the place that opened it.
export type VariationOpen = { base: { id: string; name: string } };
export type VariationLive = { onMade?: ((made: MadeVariation) => void) | null };

// What the session reached: the render asked, and the variation it made for it.
type VariationSession = { asked: Asked | null; made: MadeVariation | null };

// The dialog opened on a base, from any place: the shell draws it.
export const openNewVariation = (base: Character, live: VariationLive | null = null): void =>
  openDialog(VARIATION, base.id, { base: { id: base.id, name: base.name } } satisfies VariationOpen, live);

type NewVariationDialogProps = {
  base: Character; data: CatalogData; onMade: (made: MadeVariation) => void; onResults?: (() => void) | null; onClose: () => void;
};

export function NewVariationDialog({ base, data, onMade, onResults = null, onClose }: NewVariationDialogProps): JSX.Element {
  const id = sessionId(VARIATION, base.id);
  const session = useSessionState<VariationSession>(id, () => ({ asked: null, made: null }));
  const run = useEditRun(`${id}:run`);
  const failed = session.state.asked && run?.failed ? run.failed : null;
  if (session.state.asked && !failed) return <EditSent id={id} onResults={onResults} onClose={onClose} />;
  return <VariationAsk id={id} base={base} data={data} session={session} problem={failed ? HER_MODE.failed(failed) : null}
    onMade={onMade} onClose={onClose} />;
}

// What was chosen for a base's variation and not made yet: how it starts, its name, the types it
// owns, the item, a picture of its own, and the words by what they were typed for (`wordsKey`).
type VariationDraft = { start: Start; name: string; own: string[]; itemId: string; picked: FieldLink | null; words: Record<string, string> };
const variationDrafts = createDrafts<VariationDraft>({ asks: (kept) => !!(kept.name || kept.picked || kept.words) });
const NOT_CHOSEN: VariationDraft = { start: "her", name: "", own: [], itemId: "", picked: null, words: {} };

// A base removed: nothing is made of it any more.
export const forgetNewVariation = (baseId: string): void => variationDrafts.forget(baseId);

// What the form starts on: nothing chosen; or, after a render that failed, what it was asked with
// and the variation made for it.
const startOf = ({ asked, made }: VariationSession): VariationDraft =>
  ({ ...NOT_CHOSEN, name: made?.name ?? "", ...(asked ? askedAgain(asked) : {}) });

function withWords(words: Record<string, string>, key: string, value: string): Record<string, string> {
  const next = { ...words, [key]: value };
  if (!value) delete next[key];
  return next;
}

// The words of *her picture* for the bar that asks the same in one sentence (variation_bar.tsx): a
// sentence typed there and left is in the bar the next time, and in the dialog.
export function herWords(baseId: string): KeptWords {
  const held = { ...NOT_CHOSEN, ...variationDrafts.of(baseId, NOT_CHOSEN) };
  const key = wordsKeyOf("her", "");
  return {
    typed: held.words[key] ? { edit: held.words[key] } : {},
    keep: (_way, value) => {
      const now = { ...NOT_CHOSEN, ...variationDrafts.of(baseId, NOT_CHOSEN) };
      variationDrafts.keep(baseId, { ...now, words: withWords(now.words, key, value) }, NOT_CHOSEN);
    },
  };
}

function useChoices(baseId: string, data: CatalogData, session: VariationSession) {
  const { byId } = useLibrary();
  const { draft, set, forget } = useDraft(variationDrafts, baseId, startOf(session));
  const items = itemPictures(data, byId);
  const item = items.find((one) => one.asset.id === draft.itemId) ?? items[0] ?? null;
  const wordsKey = wordsKeyOf(draft.start, item?.asset.id ?? "");
  const words: KeptWords = {
    typed: draft.words[wordsKey] ? { edit: draft.words[wordsKey] } : {},
    keep: (_way, value) => set((now) => ({ words: withWords(now.words, wordsKey, value) })),
  };
  return { byId, start: draft.start, name: draft.name, own: draft.own, picked: draft.picked, items, item, words, forget,
    setStart: (start: Start) => set({ start }), setName: (name: string) => set({ name }), setOwn: (own: string[]) => set({ own }),
    setItemId: (itemId: string) => set({ itemId }), setPicked: (picked: FieldLink | null) => set({ picked }) };
}

export type Choices = ReturnType<typeof useChoices>;

type AskProps = {
  id: string; base: Character; data: CatalogData; session: ReturnType<typeof useSessionState<VariationSession>>;
  problem: string | null; onMade: (made: MadeVariation) => void; onClose: () => void;
};

function VariationAsk(props: AskProps): JSX.Element {
  const { base, onClose } = props;
  const choices = useChoices(base.id, props.data, props.session.state);
  const her = asPicture(base.portrait, choices.byId, base.name);
  const title = variationTitle(base.name);
  const [isBusy, setBusy] = useState(false);
  const shared = { ...props, choices, her, onBusy: setBusy };
  return (
    <Dialog label={title} size="tool" className="fedit nv" locked={isBusy} onClose={onClose}>
      <DialogHeader title={t("new variation of {name}", { name: base.name })} onClose={onClose} />
      {her && renders(choices.start)
        ? <RenderAsk key={choices.start + (choices.item?.asset.id ?? "")} {...shared} her={her} />
        : <PlainAsk {...shared} />}
    </Dialog>
  );
}

type PartProps = AskProps & { choices: Choices; her: EditPicture | null; onBusy: (busy: boolean) => void };

// The dialog is locked while a part's request runs: the part tells it.
function useLockWhile(busy: boolean, onBusy: (busy: boolean) => void): void {
  useEffect(() => {
    onBusy(busy);
    return () => onBusy(false);
  }, [busy]);
}

// The pictures a render takes: her alone, or her and the item.
const picturesOf = (her: EditPicture, start: Start, item: ItemPicture | null): EditPicture[] =>
  start === "items" && item ? [her, item.picture] : [her];

// her picture or items: the edit dialog's form beside the variation's own fields.
function RenderAsk(props: PartProps & { her: EditPicture }): JSX.Element {
  const { base, data, choices, her } = props;
  const isItems = choices.start === "items";
  const pictures = picturesOf(her, choices.start, choices.item);
  const form = useEditForm(pictures, isItems ? ITEMS_MODE : HER_MODE, isItems ? itemsText(choices.name || base.name, choices.item?.slot ?? "") : "", { kept: choices.words });
  const { begin, action } = useBegin(props, pictures, form);
  useLockWhile(action.busy, props.onBusy);
  const isReady = form.isReady && !!choices.name.trim() && (!isItems || !!choices.item);
  const onPreset = (preset: { name: string }) => { if (!choices.name.trim()) choices.setName(tw(preset.name)); };
  // The column in the order it is decided: name and prompt lead it, the pipeline and its options close it.
  const side = <div class="fedit-form">
    <NameField base={base} choices={choices} />
    <ItemField choices={choices} />
    <EditText form={form} presets={isItems ? null : VARIATION_PRESETS} onPreset={isItems ? null : onPreset} />
    <OwnTypes base={base} data={data} choices={choices} />
    <PipelineField form={form} rows={isItems} />
    <EditFields form={form} />
    <DialogError error={action.problem || props.problem} />
  </div>;
  return (
    <>
      <TwoPane main={<><StartBar choices={choices} />{isItems
        ? <ItemsStage form={form} her={her} item={choices.item} />
        : <HerStage form={form} her={her} />}</>} side={side} />
      <DialogFoot outcome={form.mode.kept()} onCancel={props.onClose} commit={form.mode.go(form.total)} onCommit={begin}
        disabled={!isReady} busy={action.busy} title={isReady ? "" : form.mode.notReady()} />
    </>
  );
}

// Her picture through a pipeline: the pictures it takes stand on the stage with their node names,
// a reference a slot with its switch under it (D22's SlotStage).
function HerStage({ form, her }: { form: EditForm; her: EditPicture | null }): JSX.Element {
  return (
    <>
      <SlotStage state={form.pictureSlots} picture={() => <div class="fedit-pic">
        {her && <Thumb className="fedit-big" src={her.thumb} alt={her.label || t("her picture")} lazy={false} />}</div>} />
      <span class="hint">{t("the renders stay as they are; what comes back is new")}</span>
    </>
  );
}

// Her and the item through a pipeline (D24 from items): each picture with what it is and, under
// it, the node it goes into, as the board shows ("picture 2 · the item, lantern / Load Image · 475").
function ItemsStage({ form, her, item }: { form: EditForm; her: EditPicture; item: ItemPicture | null }): JSX.Element {
  const slots = lookSlots(form.pictureSlots);
  return (
    <>
      <DialogStage>
        <SlotFigure main slot={slots.main} caption={t("picture {n} · {what}", { n: 1, what: t("her picture") })}>
          <div class="fedit-pic"><Thumb className="fedit-big" src={her.thumb} alt={her.label || t("her picture")} lazy={false} /></div>
        </SlotFigure>
        {item && <SlotFigure main={false} slot={slots.item} caption={t("picture {n} · the item, {name}", { n: 2, name: item.asset.name })}>
          <div class="fedit-pic"><Thumb className="fedit-big" src={item.picture.thumb} alt={item.asset.name} lazy={false} /></div>
        </SlotFigure>}
      </DialogStage>
      <span class="hint">{t("the renders stay as they are; what comes back is new")}</span>
    </>
  );
}

// The variation the render is for: the one made before a failed render, else a new one.
async function variationFor({ base, session, onMade }: PartProps, choices: Choices): Promise<MadeVariation> {
  const before = session.state.made;
  if (before) return before;
  const made = await api.catalog.characters.variation({ base_id: base.id, name: choices.name.trim(), own: choices.own });
  session.update({ made });
  onMade(made);
  return made;
}

// The pictures kept as the line loads them, the variation made, then the edit aimed at it.
function useBegin(props: PartProps, pictures: EditPicture[], form: EditForm) {
  const { id, choices } = props;
  const track = useProgress();
  const launch = useLaunch(id);
  const action = useAction({ inline: true });
  const begin = () => action.run(async () => {
    const images = await heldIds(pictures);
    const made = await variationFor(props, choices);
    const body = choices.start === "items"
      ? lookBody(form, images, { id: made.id, name: made.name, slots: [choices.item?.slot ?? ""] })
      : { ...bodyOf(form, images), portrait_of: made.id };
    startEdit(track, `${id}:run`, { ...body, maker: "variation" }, form.mode.job(pictures), form.total);
    choices.forget();
    props.session.update({ asked: { instruction: form.instruction.trim(), total: form.total, start: choices.start, itemId: choices.item?.asset.id ?? "" } });
    launch(form.mode.launched(form.total));
  });
  return { begin, action };
}

// a picture I have, a recolour, or a way that needs her picture when she has none: no render.
function PlainAsk(props: PartProps): JSX.Element {
  const { base, data, choices, her } = props;
  const made = useMake(props);
  useLockWhile(made.busy, props.onBusy);
  const isHave = choices.start === "have";
  const shown = isHave
    ? <div class="fedit-in"><LinkField portrait label={t("its picture")} subject={choices.name.trim() || base.name} value={choices.picked} onChange={choices.setPicked} /></div>
    : her ? <EditInput picture={her} />
    : <EmptyState inline needs title={t("{name} has no picture yet", { name: base.name })}
      action={<button type="button" class="btn tonal small" onClick={() => choices.setStart("have")}>{t("a picture I have")}</button>}>
      {t("Give her a portrait in details, or start from a picture you have.")}</EmptyState>;
  return (
    <>
      <TwoPane main={<><StartBar choices={choices} /><DialogStage>{shown}</DialogStage></>}
        side={<div class="fedit-form">
          <NameField base={base} choices={choices} />
          <OwnTypes base={base} data={data} choices={choices} />
          <DialogError error={made.problem || props.problem} />
        </div>} />
      <PlainFoot {...props} made={made} isHave={isHave} isReady={isHave ? !!choices.name.trim() : !!her} />
    </>
  );
}

// "make the variation" (its picture, if one was chosen, is its portrait), or recolour handed over.
function useMake({ base, choices, her, onMade, onClose, id }: PartProps) {
  const showBanner = useBanner();
  const action = useAction({ inline: true });
  const make = () => action.run(async () => {
    const made = await api.catalog.characters.variation({ base_id: base.id, name: choices.name.trim(), own: choices.own, portrait: choices.picked });
    showBanner.done(t("made the variation {name}", { name: made.name }));
    onMade(made);
    choices.forget();
    forgetSession(id);
    onClose();
  });
  const recolour = () => {
    if (!her) return;
    forgetSession(id);
    onClose();
    openRecolour({ source: { key: her.key, name: base.name, thumb: her.thumb, seed: null, library: her.library }, variant: true },
      { onMade: (made) => { if (made.variant) { choices.forget(); onMade(made.variant); } } });
  };
  return { make, recolour, busy: action.busy, problem: action.problem };
}

type PlainFootProps = PartProps & { made: ReturnType<typeof useMake>; isHave: boolean; isReady: boolean };

function PlainFoot({ choices, made, isHave, isReady, onClose }: PlainFootProps): JSX.Element {
  if (choices.start === "recolour") {
    return <DialogFoot outcome={t("recolour makes the variation, named by the look")} onCancel={onClose}
      commit={t("recolour her picture…")} disabled={!isReady} onCommit={made.recolour} />;
  }
  return <DialogFoot outcome={isHave ? t("the picture becomes its portrait; nothing is rendered") : ""} onCancel={onClose}
    commit={t("make the variation")} disabled={!isReady || !isHave} busy={made.busy} onCommit={made.make} />;
}

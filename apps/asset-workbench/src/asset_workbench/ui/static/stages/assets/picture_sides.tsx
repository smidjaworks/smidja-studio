// A character's portrait from every side (in the window canvas 2026-12-16, row p; on the
// character's page since sides and moves belong to a character, 2026-12-18): the eight around it,
// each in its place, and a view in one's own words. An empty place is asked for with a click and
// filled where it stands; one that has pictures shows the take chosen, and the pane beside lists
// them all. The places the character's directions need are marked. The catalog's sides tab
// (stages/catalog/sides_tab.tsx) holds it.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { useComfyDown } from "../../state/comfy.js";
import { Loading } from "../../ui/empty.js";
import { TextArea } from "../../ui/fields.js";
import { IconPlus } from "../../ui/icons.js";
import { Select } from "../../ui/select.js";
import { AskFrame, AskGo, AskHowChip } from "../../shared/ask_bar.js";
import { AskHow } from "../../shared/ask_how.js";
import { EDIT_MODE } from "../../shared/edit_modes.js";
import type { EditPicture } from "../../shared/edit_modes.js";
import { useEditForm } from "../../shared/edit_pictures.js";
import type { EditForm } from "../../shared/edit_pictures.js";
import { editPicture } from "../../shared/make_list.js";
import { OTHER, sideText } from "../../shared/rotate_model.js";
import { Thumb } from "../../shared/thumb.js";
import { PageBody } from "../../shared/viewer_page.js";
import type { PageParts } from "../../shared/viewer_page.js";
import { SIDES, viewOf } from "../../shared/views.js";
import { makeSubject } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { PLACES, mirrorOf, sideState, toggled } from "./picture_sides_model.js";
import type { PicturePageData, SideId, SideState, SidesDraft } from "./picture_sides_model.js";
import { useAskSides, useSideActs, useSidesDraft } from "./use_picture_page.js";
import type { AskSides, PictureHost, PicturePage, SideActs } from "./use_picture_page.js";

const SHOWN_AT = 480; // a place of the grid is never wider
const nameOf = (id: SideId): string => (id === OTHER ? t("your own words") : sideText(id));

// What a place says of its takes: which of them is shown, or how many are back.
function countOf({ takes, shown, coming }: SideState): string {
  if (coming.length) return t("{n} on the way", { n: coming.length });
  return takes.length > 1 ? t("{n} of {count}", { n: takes.findIndex((take) => take.id === shown?.id) + 1, count: takes.length }) : "";
}

type CellProps = { side: SideState; isAsked: boolean; isShown: boolean; isNeeded: boolean; onClick: () => void };

function SideCell({ side, isAsked, isShown, isNeeded, onClick }: CellProps): JSX.Element {
  const { id, isOwn, shown, coming } = side;
  const name = isOwn ? t("{side} · this one", { side: nameOf(id) }) : nameOf(id);
  const count = countOf(side);
  const kind = shown ? "" : coming.length ? " wait" : " empty";
  const needed = isNeeded && !shown && t("the game needs it");
  return (
    <button type="button" class={"side-cell" + kind + (isAsked || isShown ? " on" : "") + (needed ? " needed" : "")} aria-pressed={isAsked || isShown} data-side={id}
      aria-label={[name, count, needed].filter(Boolean).join(", ")} onClick={onClick}>
      {shown ? <><Thumb src={api.library.thumbUrl(shown.id, SHOWN_AT)} alt="" lazy={false} /><span class="side-name">{name}</span></>
        : <>{!coming.length && <IconPlus size="md" />}<span>{name}</span>{needed && <span class="side-need">{needed}</span>}</>}
      {count && <span class="side-n">{count}</span>}
    </button>
  );
}

type GridProps = { data: PicturePageData; page: PicturePage; draft: SidesDraft; shown: SideId | null; needs: ReadonlySet<SideId>; onPick: (side: SideState) => void };

const SidesGrid = ({ data, page, draft, shown, needs, onPick }: GridProps): JSX.Element => (
  <div class="side-grid" role="group" aria-label={t("sides")}>
    {PLACES.map((id) => sideState(data, id, page.coming)).map((side) => <SideCell key={side.id} side={side}
      isAsked={draft.chosen.includes(side.id)} isShown={shown === side.id} isNeeded={needs.has(side.id)} onClick={() => onPick(side)} />)}
  </div>
);

type PaneProps = { data: PicturePageData; page: PicturePage; side: SideState; draft: SidesDraft; change: (next: (now: SidesDraft) => SidesDraft) => void; acts: SideActs; asks: AskSides; each: number; onOpen: (entry: Entry) => void };

// Every take of a side; a click makes it the one the side shows.
function Takes({ side, acts }: { side: SideState; acts: SideActs }): JSX.Element {
  return (
    <div class="src-row">
      {side.takes.map((take, at) => <button type="button" key={take.id} class={"pic-take" + (take.id === side.shown?.id ? " on" : "")} aria-pressed={take.id === side.shown?.id}
        aria-label={t("take {n}", { n: at + 1 })} disabled={acts.isBusy || side.id === OTHER} onClick={() => { acts.choose(side.id, take.id); }}>
        <Thumb src={api.library.thumbUrl(take.id, 160)} alt="" /></button>)}
    </div>
  );
}

// The words asked for this side alone; a view in one's own words has nothing else.
function SideWords({ side, draft, change }: Pick<PaneProps, "side" | "draft" | "change">): JSX.Element {
  const isOther = side.id === OTHER;
  return <TextArea rows={3} label={isOther ? t("how it is seen") : t("words only for this side")} value={draft.words[side.id] ?? ""}
    placeholder={isOther ? t("from above, looking down") : viewOf(side.id)}
    onInput={(event) => { const words = event.currentTarget.value; change((now) => ({ ...now, words: { ...now.words, [side.id]: words } })); }} />;
}

function SidePane({ data, page, side, draft, change, acts, asks, each, onOpen }: PaneProps): JSX.Element {
  const { id, shown, takes } = side;
  const canFlip = !!mirrorOf(data, id);
  if (side.isOwn) return <>
    <h3>{nameOf(id)}</h3>
    <Select label={t("this picture faces")} value={id} options={SIDES.map((one) => ({ value: one.id, label: one.text }))} disabled={acts.isBusy}
      onChange={(event) => { acts.choose(event.currentTarget.value as SideId, page.item.id); }} /></>;
  return <>
    <h3>{nameOf(id)}</h3>
    <span class="hint">{takes.length === 0 ? t("nothing yet") : id === OTHER ? tn(takes.length, "{n} take", "{n} takes")
      : tn(takes.length, "{n} take · click the one to use", "{n} takes · click the one to use")}</span>
    {takes.length > 0 && <Takes side={side} acts={acts} />}
    <SideWords side={side} draft={draft} change={change} />
    <div class="pic-acts">
      {takes.length > 0 && <button type="button" class="btn tonal small" disabled={asks.isBusy || !asks.asked([id]).length} onClick={() => { asks.ask([id]); }}>{tn(each, "{n} more", "{n} more")}</button>}
      {canFlip && <button type="button" class="btn text small" disabled={acts.isBusy} onClick={() => acts.flip(id)}>{takes.length ? t("flip the opposite instead") : t("flip the opposite")}</button>}
      {shown && <button type="button" class="btn text small" onClick={() => onOpen(shown)}>{t("open it")}</button>}
    </div>
  </>;
}

type BarProps = { picture: EditPicture; form: EditForm; draft: SidesDraft; change: PaneProps["change"]; asks: AskSides };

// The bar: which sides, what to add to them all, how it renders, and render.
function SidesBar({ picture, form, draft, change, asks }: BarProps): JSX.Element {
  const [isHowOpen, setHowOpen] = useState(false);
  const isDown = useComfyDown({ pipeline: form.workflow });
  const asked = asks.asked(draft.chosen);
  const go = () => { setHowOpen(false); asks.ask(draft.chosen); change((now) => ({ ...now, chosen: [] })); };
  const names = draft.chosen.map(nameOf).join(", ");
  return (
    <>
      {isHowOpen && !isDown && <AskHow form={form} />}
      <AskFrame pictures={[picture]} onBack={null} label={t("sides to render")} words={
        <label class="writer-idea"><TextArea bare rows={1} ariaLabel={t("anything to add?")} placeholder={t("anything to add? not needed")} value={draft.extra}
          onInput={(event) => { const extra = event.currentTarget.value; change((now) => ({ ...now, extra })); }} /></label>}>
        <span class="ask-on"><span class="ask-name wide" title={names}>{names || t("click the empty places")}</span></span>
        <span class="grow"></span>
        {!isDown && <AskHowChip form={form} isOpen={isHowOpen} onToggle={() => setHowOpen(!isHowOpen)} />}
        <AskGo total={asked.length * form.seeds} isReady={asked.length > 0 && !asks.isBusy} isDown={isDown} pipeline={form.workflow} onGo={go} />
      </AskFrame>
    </>
  );
}

const NO_NEEDS: ReadonlySet<SideId> = new Set();

type SidesFrom = { host: PictureHost; page: PicturePage; onOpen: (entry: Entry) => void; onFlipped: () => void; needs?: ReadonlySet<SideId> };

// The grid, the pane of the side looked into, and the bar.
function useSidesParts({ host, page, onOpen, onFlipped, needs = NO_NEEDS }: SidesFrom): Omit<PageParts, "label"> {
  const { item, data } = page;
  const picture = editPicture(makeSubject(item, host.isHere(item)));
  const [draft, change] = useSidesDraft(item.id);
  const [shownId, setShown] = useState<SideId | null>(null);
  const form = useEditForm([picture], EDIT_MODE, "");
  const asks = useAskSides(host, item, form, draft);
  const acts = useSideActs(page, onFlipped);
  // An empty place is asked for; one with a picture is looked into.
  const pick = (side: SideState) => {
    setShown(side.id);
    if (!side.shown && !side.coming.length) change((now) => toggled(now, side.id));
  };
  const side = data && shownId ? sideState(data, shownId, page.coming) : null;
  return { sideLabel: t("this side"),
    main: data ? <SidesGrid data={data} page={page} draft={draft} shown={shownId} needs={needs} onPick={pick} /> : <Loading>{t("reading its sides…")}</Loading>,
    side: data && side ? <SidePane data={data} page={page} side={side} draft={draft} change={change} acts={acts} asks={asks} each={form.seeds} onOpen={onOpen} />
      : <p class="hint">{data && t("Click an empty place to ask for that side, or a picture to see its takes.")}</p>,
    foot: <SidesBar picture={picture} form={form} draft={draft} change={change} asks={asks} /> };
}

export function CharacterSides({ name, ...props }: SidesFrom & { name: string }): JSX.Element {
  return <PageBody label={t("{name}'s sides", { name })} {...useSidesParts(props)} />;
}

// A field that points at a file the workbench already holds: a library entry (a sheet, an
// animation, a still) or a frame set in any known project. It stores only the pointer; nothing is
// copied, and a pointer whose target has gone is shown as broken rather than dropped. A portrait
// shows as a picture with its star and a full-size button; other links show a small thumbnail and the
// name. Choosing happens in a grid of large pictures, starred ones first, and nothing is linked until
// "use" is pressed.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { PickerBody, PickerDialog } from "../../shared/picker.js";
import { IconAlert, IconExpand, IconImage, IconStar } from "../../ui/icons.js";
import { EmptySlot, Loading } from "../../ui/empty.js";
import { Lightbox } from "../../shared/lightbox.js";
import type { LightboxItem, MarkChange } from "../../shared/lightbox_details.js";
import * as api from "../../lib/api.js";
import { entrySize, linkLabel, linkThumb, markLibrary, useLibrary } from "./portrait.js";
import type { LibraryEntry } from "./portrait.js";
import { fromKey, keyOf, sourceOf } from "../../shared/sources.js";
import { Thumb } from "../../shared/thumb.js";
import { folderName } from "../../lib/format.js";
import { Field } from "./fields.js";
import { t } from "../../lib/i18n.js";

// A link as a field holds it, and as it hands one back; `ok` false once its target is gone,
// `removed` once the frame set it names by id was removed.
export type FieldLink = Omit<Schema<"LinkInput">, "ref"> & { ref: string; ok?: boolean; removed?: boolean };
type FrameSet = { id?: string | null; name: string; project: string; projectLabel: string };
// A picture in the viewer; a library entry's id rides along so its star can be changed.
type ViewedItem = LightboxItem & { entryId?: string };

export function describeLink(link: FieldLink | null | undefined): string {
  if (!link) return "";
  const source = sourceOf(link);
  return `${source.home || source.word(link)} · ${link.ref}${link.project ? " · " + link.project : ""}`;
}

type StarProps = { isOn: boolean; isSmall?: boolean };

function Star({ isOn, isSmall = false }: StarProps): JSX.Element {
  return (
    <span class={"bd " + (isOn ? "star" : "star off") + (isSmall ? " sm dot" : "")} title={isOn ? t("starred in assets") : t("not starred")}>
      <IconStar size={isSmall ? "xs" : "sm"} filled={isOn} />{!isSmall && " " + (isOn ? t("starred") : t("not starred"))}</span>
  );
}

type ViewerProps = { items: ViewedItem[]; heading: string; onClose: () => void };

// The viewer for one picture at full size. A library entry's star can be toggled in it.
function Viewer({ items, heading, onClose }: ViewerProps): JSX.Element {
  const handleMark = (item: LightboxItem, change: MarkChange) => {
    const { entryId } = item as ViewedItem; // the items given are ViewedItems
    if (entryId) markLibrary([entryId], change);
  };
  return (
    <Lightbox items={items} index={0} onIndex={() => {}} onClose={onClose}
      onMark={items.every((item) => item.entryId) ? handleMark : undefined} heading={heading} />
  );
}

// A library entry's `created` is the server's string where the lightbox's is a moment; both are
// read by dayText, so the entry goes as it is.
const itemOf = (entry: LibraryEntry): ViewedItem =>
  ({ ...entry, entryId: entry.id, src: api.library.imageUrl(entry.id) }) as unknown as ViewedItem;

// Every known project's frame sets, for the dialog's footer; none while read, or when they cannot be.
function useFrameSets(): FrameSet[] {
  const [sets] = useAnswer(() => api.catalog.framesets()
    .then((answer): FrameSet[] => answer.projects.flatMap((p) => p.sets.map((set) => ({ ...set, project: p.path, projectLabel: p.label })))),
  [], { initial: [] });
  return sets ?? [];
}

type LinkDialogProps = {
  current: FieldLink | null;
  title: string;
  useLabel: string;
  kinds?: string[];
  onPick: (link: FieldLink) => void;
  onClose: () => void;
};

function LinkDialog({ current, title, useLabel, onPick, onClose, kinds }: LinkDialogProps): JSX.Element {
  const { entries } = useLibrary();
  const [chosen, setChosen] = useState(current ? keyOf(current) : "");
  const sets = useFrameSets();
  const every = (entries || []).filter((entry) => entry.exists !== false && (kinds ? kinds.includes(entry.kind) : entry.kind !== "track"));
  const use = (key: string) => { if (key) onPick(linkOfKey(key, sets)); };
  const footer = (
    <>
      {chosen ? <Chosen chosen={chosen} every={every} sets={sets} /> : <span class="hint">{t("choose a picture")}</span>}
      <span class="grow"></span>
      <span class="hint pk-keys">{t("space shows it full size · enter uses it · double-click uses it")}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={!chosen} onClick={() => use(chosen)}>{useLabel}</button>
    </>
  );
  return (
    <PickerDialog title={title} label={t("choose a file to link")} scrimClass="cat-scrim" onClose={onClose} footer={footer}>
      <PickerBody places={kinds ? ["library"] : current?.kind === "frameset" ? ["frameset", "library"] : ["library", "frameset"]}
        given={entries === null ? undefined : { library: every }} starredFirst={true} chosen={chosen ? [chosen] : []}
        heading={title} useLabel={useLabel}
        onMark={(item, change) => markLibrary([(item as ViewedItem).entryId as string], change)} // the picker marks only library items, which carry it
        onClick={(img) => setChosen(img.key)} onUse={(img) => use(img.key)}
        empty={{ library: t("nothing in assets matches; save sheets and animations to it from the build steps"),
          frameset: t("no project has frame sets yet; build one from the assets or import frames") }} />
    </PickerDialog>
  );
}

// The picked key as the link to keep: a frame set of the game's by its id (the picker offers library
// entries and frame sets only).
function linkOfKey(key: string, sets: FrameSet[]): FieldLink {
  const link = fromKey(key) as FieldLink;
  const set = link.kind === "frameset" ? sets.find((each) => each.name === link.ref && each.project === link.project) : undefined;
  return set && set.id ? { ...link, set_id: set.id } : link;
}

type ChosenProps = { chosen: string; every: LibraryEntry[]; sets: FrameSet[] };

// The footer's picture chosen: its thumbnail, its name and where it is.
function Chosen({ chosen, every, sets }: ChosenProps): JSX.Element {
  const chosenEntry = chosen.startsWith("library:") ? every.find((entry) => entry.id === chosen.slice(8)) : null;
  const chosenLink = fromKey(chosen);
  const chosenSet = chosenLink.kind === "frameset"
    ? sets.find((set) => set.name === chosenLink.ref && set.project === chosenLink.project) || null : null;
  return (
    <>
      <span class="pk-th"><Thumb className="pic" item={chosenLink} w={96} lazy={false} /></span>
      <span class="pk-chosen"><b>{chosenEntry ? chosenEntry.label || chosenEntry.prompt || chosenEntry.id : chosenSet ? chosenSet.name : chosen}</b>
        <small class="hint">{chosenEntry ? (chosenEntry.starred ? t("starred") + " · " : "") + t("assets") : chosenSet ? t("frame set") + " · " + chosenSet.projectLabel : t("frame set")}</small></span>
    </>
  );
}

type LinkFieldProps = {
  label: string;
  value: FieldLink | null;
  onChange: (link: FieldLink | null) => void;
  portrait?: boolean;
  subject?: string;
  kinds?: string[];
  hint?: string;
  title?: string;
  actions?: ComponentChildren;
};

// The link as it is now: its library entry, whether it is gone, its thumbnail and name.
function useLinkLook(value: FieldLink | null, isPortrait: boolean) {
  const { entries, byId } = useLibrary();
  const entry = value && value.kind === "library" ? byId.get(value.ref) : undefined;
  const isKnown = entries !== null;
  const isGone = !!value && (value.ok === false || (value.kind === "library" && isKnown && (!entry || entry.exists === false)));
  const thumb = value && !isGone ? linkThumb(value, byId, isPortrait ? 480 : 96) : "";
  return { entry, isGone, isRemoved: !!value && !!value.removed, thumb, name: linkLabel(value, byId) };
}

// What a gone link says after its name: a removed frame set, or a file that is missing.
const goneWord = (look: { isGone: boolean; isRemoved: boolean }): string =>
  (look.isGone ? ` (${look.isRemoved ? t("removed") : t("missing")})` : "");

// What a link looks like in the form. `portrait` draws the large tile, the rest a one-line field.
// `kinds` keeps the choice to library entries of those kinds (a slot's sheet, its animation).
export function LinkField({ label, value, onChange, portrait = false, subject = "", kinds, hint, title: asked, actions = null }: LinkFieldProps): JSX.Element {
  const [isChoosing, setChoosing] = useState(false);
  const [isViewing, setViewing] = useState(false);
  const look = useLinkLook(value, portrait);
  const title = asked || (portrait ? (subject ? t("choose a portrait for {name}", { name: subject }) : t("choose a portrait")) : t("link a file"));
  const dialog = isChoosing && <LinkDialog current={value} title={title} useLabel={portrait ? t("use as portrait") : t("link this")} kinds={kinds}
    onClose={() => setChoosing(false)} onPick={(link) => { setChoosing(false); onChange(link); }} />;
  const viewer = isViewing && value && !look.isGone && <Viewer heading={portrait ? (subject ? t("portrait of {name}", { name: subject }) : t("portrait")) : ""}
    items={[value.kind === "library" && look.entry ? itemOf(look.entry) : { id: value.ref, src: sourceOf(value).imageUrl(value), prompt: value.ref, kind: "still" }]}
    onClose={() => setViewing(false)} />;
  if (!portrait) {
    return (
      <Field label={label} hint={hint}>
        <div class="cat-link">
          <LinkLine value={value} look={look} />
          <button type="button" class="btn tonal small" onClick={() => setChoosing(true)}>{value ? t("change") : t("link a file")}</button>
          {value && <button type="button" class="btn text small" onClick={() => onChange(null)}>{t("clear")}</button>}
        </div>
        {dialog}
      </Field>
    );
  }
  return (
    <div class="pt-col">
      <PortraitTile value={value} look={look} subject={subject} onChoose={() => setChoosing(true)} onView={() => setViewing(true)} />
      {value && <PortraitCaption value={value} look={look} actions={actions} onChoose={() => setChoosing(true)} onClear={() => onChange(null)} />}
      {dialog}{viewer}
    </div>
  );
}

type LinkLook = ReturnType<typeof useLinkLook>;
type LinkLineProps = { value: FieldLink | null; look: LinkLook };

// The one-line field's thumbnail and name, or "nothing linked".
function LinkLine({ value, look }: LinkLineProps): JSX.Element {
  if (!value) return <EmptySlot small>{t("nothing linked")}</EmptySlot>;
  return (
    <>
      {look.thumb && <span class="cat-linkthumb"><Thumb className="pic" src={look.thumb} lazy={false} /></span>}
      <span class={"cat-linkname" + (look.isGone ? " broken" : "")} title={look.isGone ? t("the file this points at is gone") : describeLink(value)}>
        {look.name}{goneWord(look)}</span>
    </>
  );
}

type PortraitTileProps = { value: FieldLink | null; look: LinkLook; subject: string; onChoose: () => void; onView: () => void };

// The large tile: choose one, the file gone, or the picture with its star and full size.
function PortraitTile({ value, look, subject, onChoose, onView }: PortraitTileProps): JSX.Element {
  if (!value) {
    return (
      <button type="button" class="pt none" onClick={onChoose}>
        <span class="pt-glyph"><IconImage size={28} /></span>
        <span>{t("no portrait yet")}</span><span class="btn filled small">{t("choose a portrait…")}</span></button>
    );
  }
  if (look.isGone) {
    return (
      <div class="pt broken"><span class="pt-glyph"><IconAlert size={26} /></span>
        <b>{look.isRemoved ? t("the frame set was removed") : t("the file is gone")}</b>
        <span class="hint">{t("It was removed. The link is kept so you can see what it was.")}</span></div>
    );
  }
  return (
    <div class="pt">
      {look.thumb ? <Thumb className="pic" src={look.thumb} alt={subject ? t("portrait of {name}", { name: subject }) : t("portrait")} lazy={false} /> : <Loading slot className="pt-reading">{t("reading the picture…")}</Loading>}
      {value.kind === "library" ? <Star isOn={!!(look.entry && look.entry.starred)} /> : <span class="bd kind">{t("frame set")}</span>}
      <button type="button" class="bd big" title={t("view at full size")} aria-label={t("view the portrait at full size")}
        onClick={onView}><IconExpand size="md" /></button>
    </div>
  );
}

type PortraitCaptionProps = { value: FieldLink; look: LinkLook; actions: ComponentChildren; onChoose: () => void; onClear: () => void };

function PortraitCaption({ value, look, actions, onChoose, onClear }: PortraitCaptionProps): JSX.Element {
  const { entry, isGone } = look;
  const where = isGone ? t("choose another, or clear it")
    : value.kind === "frameset" ? t("frame set in {project} · shows its first frame", { project: folderName(value.project) })
    : `assets · ${entry ? entry.kind : ""}${entrySize(entry) ? " · " + entrySize(entry) : ""}`;
  return (
    <>
      <div class="pt-cap"><b class={isGone ? "broken" : ""}>{look.name}{goneWord(look)}</b>
        <small>{where}</small></div>
      <div class="cat-row"><button type="button" class="btn tonal small grow" onClick={onChoose}>{t("change")}</button>
        {!isGone && actions}
        <button type="button" class="btn text small" onClick={onClear}>{t("clear")}</button></div>
    </>
  );
}

// "Add references…" (catalog canvas 2026-10-28, B2): pictures a character is drawn from, several at
// once. Three columns: where to look on the left (for the character: its board and the references it
// has; then everything: renders, library, frame sets, the game's boards, a file from disk), the
// pictures in the middle, and what is picked on the right, in order, one of them starred as the
// portrait if the person wants a new one. A click picks or unpicks, shift-click picks a range; a
// reference it already has is greyed. Only pictures are offered: a clip, a track or a sheet is
// not something a character is drawn from. Renders and board pictures are kept in the library on the way
// (`POST /catalog/characters/add-references`, `pictures`).

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { rangeBetween } from "../../lib/collections.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { IconStar, IconX } from "../../ui/icons.js";
import { PickerBody, PickerDialog, nameOf, readImageFile } from "../../shared/picker.js";
import { DialogError } from "../../ui/dialog_error.js";
import type { PickerItem } from "../../shared/picker.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { keyOf } from "../../shared/sources.js";
import { Thumb, thumbRef } from "../../shared/thumb.js";
import type { Act, CatalogLink, Character } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type BoardDoc = Schema<"Board">;
type BoardSource = Schema<"BoardSource">;
type PictureLink = NonNullable<BodyOf<"addCharacterReferences">["pictures"]>[number];
type CharacterBoard = Schema<"CharacterBoard">;

// A board picture as a picker item: a library picture is the library's, the rest the board's own.
const boardItem = (picture: { source: BoardSource; name?: string }): PickerItem => (picture.source.kind === "library"
  ? { from: "library", id: picture.source.ref, key: keyOf({ kind: "library", id: picture.source.ref }), label: picture.name || "", prompt: "", starred: false }
  : { from: "board", id: picture.source.ref, key: keyOf({ kind: "board", id: picture.source.ref }), label: picture.name || "", prompt: "", starred: false });

// Each item once, the first of a key kept.
function once(items: PickerItem[]): PickerItem[] {
  const seen = new Set<string>();
  return items.filter((item) => !seen.has(item.key) && !!seen.add(item.key));
}

// The pictures among a board's things: those named, the ones in a group named, or all of them.
function picturesOf(doc: BoardDoc, ids: ReadonlyArray<string>): PickerItem[] {
  const named = new Set(ids);
  const isInside = (it: BoardDoc["items"][number]) => named.size === 0 || named.has(it.id) || (!!it.group && named.has(it.group));
  return once(doc.items.flatMap((it) => (it.kind === "picture" && it.source && isInside(it) ? [boardItem({ source: it.source, name: it.name })] : [])));
}

// A picked item as the body's link.
const linkOf = (item: PickerItem): PictureLink => (item.from === "frameset" ? { kind: "frameset", ref: item.id, project: item.project }
  : { kind: (item.from === "render" ? "render" : item.from) as PictureLink["kind"], ref: item.id }); // a picker item comes from one of the link's kinds

const itemOfLink = (link: CatalogLink): PickerItem => (link.kind === "frameset"
  ? { from: "frameset", id: link.ref, project: link.project ?? undefined, key: keyOf(link), label: link.ref, prompt: "", starred: false }
  : { from: link.kind, id: link.ref, key: keyOf({ kind: link.kind, id: link.ref }), label: "", prompt: "", starred: false });

// The pictures of its own board and of every board, null while they load.
function useBoardPictures(board: CharacterBoard | undefined) {
  const [own, setOwn] = useState<PickerItem[] | null>(null);
  const [boards, setBoards] = useState<PickerItem[] | null>(null);
  useEffect(() => {
    if (board) api.board.read(board.board_id).then((doc) => setOwn(picturesOf(doc, board.item_ids))).catch(() => setOwn([]));
    api.board.boards()
      .then((list) => Promise.all(list.boards.map((b) => api.board.read(b.id).then((doc) => picturesOf(doc, [])))))
      .then((all) => setBoards(once(all.flat())))
      .catch(() => setBoards([]));
  }, []);
  return { own, boards };
}

// What is picked, in order, and which of them becomes the portrait; a click picks or unpicks, a
// shift-click a range of what is shown, and what it has already is refused.
function usePicks(have: Set<string>) {
  const [picked, setPicked] = useState<PickerItem[]>([]);
  const [portrait, setPortrait] = useState<string | null>(null); // a picked key, or null to keep the portrait
  const last = useRef<string | null>(null);
  const toggle = (item: PickerItem) => setPicked((now) => (now.some((p) => p.key === item.key) ? now.filter((p) => p.key !== item.key) : [...now, item]));
  const pickRange = (item: PickerItem, flat: PickerItem[]): boolean => {
    const between = rangeBetween(flat, (one) => one.key, last.current, item.key);
    if (!between) return false;
    const range = between.filter((one) => !have.has(one.key));
    setPicked((now) => [...now, ...range.filter((one) => !now.some((p) => p.key === one.key))]);
    return true;
  };
  const click = (item: PickerItem, event: MouseEvent | undefined, flat: PickerItem[] | undefined) => {
    if (have.has(item.key)) return;
    if (!(event?.shiftKey && last.current && flat && pickRange(item, flat))) toggle(item);
    last.current = item.key;
  };
  const add = (item: PickerItem) => setPicked((now) => [...now, item]);
  const leave = (key: string) => { setPicked((now) => now.filter((p) => p.key !== key)); if (portrait === key) setPortrait(null); };
  return { picked, portrait, setPortrait, click, add, leave };
}

// `role` is what the pictures added are (the gallery's filter); a reference unless said.
type ReferencesDialogProps = { character: Character; act: Act; role?: Schema<"RefRole">; onClose: () => void };

export function ReferencesDialog({ character, act, role, onClose }: ReferencesDialogProps): JSX.Element {
  const board = (character.boards || []).find((b) => b.here && b.name != null && !b.removed);
  const showBanner = useBanner();
  const have = new Set((character.references || []).map(keyOf));
  const { own, boards } = useBoardPictures(board);
  const picks = usePicks(have);
  const { picked, portrait } = picks;
  const { busy, problem, run } = useAction({ inline: true });
  const custom = {
    ...(board ? { mine: { label: t("its board: {name}", { name: board.name }), items: own } } : {}),
    refs: { label: t("its references"), items: (character.references || []).map(itemOfLink) },
    boards: { label: t("boards"), items: boards },
  };
  const side = [{ head: t("for {name}", { name: character.name }) }, ...(board ? ["mine"] : []), "refs",
    { head: t("everything") }, "renders", "library", "frameset", "boards", "disk"];
  const take = (file: File) => readImageFile(file)
    .then((read) => api.board.picture({ upload: { name: read.name, data: read.data } }))
    .then((kept) => picks.add(boardItem({ source: kept.source, name: kept.name })))
    .catch((error: Error) => showBanner.error(error));
  // Refused, it says so here and stays open; added, the catalog is read again and it closes.
  const submit = () => run(() => api.catalog.characters.addReferences({
    id: character.id, pictures: picked.map(linkOf), ...(role ? { role } : {}),
    portrait: portrait ? picked.findIndex((p) => p.key === portrait) : null,
  }), { onDone: () => { act(Promise.resolve(), tn(picked.length, "added {n} reference", "added {n} references")); onClose(); } });
  const footer = (
    <>
      <span class="hint pk-keys">{t("click picks · shift-click a range · space shows it big")}</span>
      <span class="grow"></span>
      <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
      <button type="button" class="btn filled" disabled={busy || picked.length === 0} onClick={submit}>{busy ? "adding…"
        : picked.length ? tn(picked.length, "add {n} reference", "add {n} references") : t("add references")}</button>
    </>
  );
  return (
    <PickerDialog title={t("choose references for {name}", { name: character.name })} label={t("choose references")} scrimClass="cat-scrim" onClose={onClose} footer={footer}>
      <PickerBody places={["renders", "library", "frameset", "disk", ...Object.keys(custom)]} side={side} custom={custom}
        first={board ? "mine" : "renders"} chosen={picked.map((p) => p.key)} multi={true} detail={false}
        aside={<PickedAside picked={picked} portrait={portrait} problem={problem} onPortrait={picks.setPortrait} onLeave={picks.leave} />}
        refuse={(item) => (have.has(item.key) ? "already a reference" : null)} starredFirst={true}
        keep={(item) => isPicture(item) && (item.from !== "library" || !item.kind || item.kind === "still")}
        onClick={picks.click} onTake={take} heading={t("references for {name}", { name: character.name })}
        empty={{ mine: t("no pictures among the things it was made of"), refs: t("no references yet"), boards: t("no pictures on the boards"),
          library: t("nothing kept in assets yet"), frameset: t("no project has frame sets yet") }} />
    </PickerDialog>
  );
}

type PickedAsideProps = {
  picked: PickerItem[];
  portrait: string | null;
  problem: string;
  onPortrait: (key: string | null) => void;
  onLeave: (key: string) => void;
};

// The right column: what is picked, in order, each one starrable as the portrait.
function PickedAside({ picked, portrait, problem, onPortrait, onLeave }: PickedAsideProps): JSX.Element {
  return (
    <aside class="pkr-picked" aria-label={t("picked")}>
      <div class="pkr-picked-head"><b>{t("picked")}</b> <span class="mono hint">{picked.length}</span></div>
      {picked.length === 0 ? <p class="hint">{t("click pictures to pick them; they are added in this order")}</p>
        : <ol class="pkr-picked-list">{picked.map((item) => <PickedRow key={item.key} item={item} isPortrait={item.key === portrait}
            onPortrait={onPortrait} onLeave={onLeave} />)}</ol>}
      <DialogError error={problem} />
    </aside>
  );
}

type PickedRowProps = { item: PickerItem; isPortrait: boolean; onPortrait: (key: string | null) => void; onLeave: (key: string) => void };

function PickedRow({ item, isPortrait, onPortrait, onLeave }: PickedRowProps): JSX.Element {
  const starTitle = isPortrait ? t("keep the portrait it has") : t("make it the portrait");
  return (
    <li class={isPortrait ? "portrait" : ""}>
      <Thumb item={thumbRef(item)} w={96} lazy={false} alt="" />
      <span class="grow">{isPortrait ? t("portrait") : t("reference")}<small class="hint">{nameOf(item)}</small></span>
      <button type="button" class={"icon-btn" + (isPortrait ? " on" : "")} aria-pressed={isPortrait}
        aria-label={starTitle} title={starTitle}
        onClick={() => onPortrait(isPortrait ? null : item.key)}><IconStar size="sm" filled={isPortrait} /></button>
      <button type="button" class="icon-btn" aria-label={"unpick " + nameOf(item)} title={t("unpick")} onClick={() => onLeave(item.key)}><IconX size="sm" /></button>
    </li>
  );
}

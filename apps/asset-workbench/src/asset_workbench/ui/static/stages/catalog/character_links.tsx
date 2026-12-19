// Two parts of a character's details: the pictures it is drawn from (References) and the boards it
// came from (FromBoard). Both lists are written at once.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { SelectBox } from "../../ui/select.js";
import { IconBoard, IconMore, IconTrash } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { Chip } from "../../ui/chip.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { Thumb } from "../../shared/thumb.js";
import * as api from "../../lib/api.js";
import { ReferencesDialog } from "./references_dialog.js";
import { CatFold } from "./cat_fold.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { drawnFrom } from "../../shared/character_refs.js";
import type { Act, CatalogLink, Character, OpenBoard } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type CharacterBoard = Schema<"CharacterBoard">;
type BoardSummary = Answer<"listBoards">["boards"][number];

const sameLink = (a: CatalogLink, b: CatalogLink): boolean => a.kind === b.kind && a.ref === b.ref && (a.project || null) === (b.project || null);

type ReferencesProps = { character: Character; act: Act; onGallery?: () => void };

// The pictures a character is drawn from: its gallery's references (promotional and concept art is
// the gallery view's alone). One can be removed (it asks, since the list is written at once), or
// more added, several at once (ReferencesDialog). The ringed one is the portrait.
export function References({ character, act, onGallery }: ReferencesProps): JSX.Element {
  const { byId } = useLibrary();
  const [removing, setRemoving] = useState<CatalogLink | null>(null);
  const [isAdding, setAdding] = useState(false);
  const all = character.references || [];
  const refs = drawnFrom(all);
  const write = (next: CatalogLink[], message: string) =>
    act(api.catalog.characters.save({ id: character.id, references: next.map(({ kind, ref, project }) => ({ kind, ref, project })) }), message);
  const classOf = (link: CatalogLink) =>
    "cat-ref" + (character.portrait && sameLink(link, character.portrait) ? " portrait" : "") + (link.ok === false ? " broken" : "");
  return (
    <CatFold id="references" isOpenAtFirst={false} title={t("references")} summary={refs.length ? tn(refs.length, "{n} picture", "{n} pictures") : t("none yet")}>
      <div class="cat-row">
        <span class="hint">{refs.length === 0 ? t("none yet") : t("the pictures it is drawn from, in order")}</span>
        <span class="grow"></span>
        {onGallery && <button type="button" class="btn text small" onClick={onGallery}>{t("gallery →")}</button>}</div>
      <div class="cat-refs">
        {refs.map((link) => <span key={link.kind + link.ref + (link.project || "")} class={classOf(link)}>
          {linkThumb(link, byId, 160)
            ? <Thumb className="pic" src={linkThumb(link, byId, 160)} lazy={false} /> : <span class="hint">{t("missing")}</span>}
          <button type="button" class="icon-btn" aria-label={t("remove this reference…")} title={t("remove this reference…")}
            onClick={() => setRemoving(link)}><IconTrash size="sm" /></button>
        </span>)}
      </div>
      <div class="cat-row"><button type="button" class="btn tonal small" onClick={() => setAdding(true)}>{t("+ pictures")}</button></div>
      {isAdding && <ReferencesDialog character={character} act={act} onClose={() => setAdding(false)} />}
      {removing && <RemoveDialog what={t("this reference")} kind={t("reference")}
        stays={t("The picture stays where it is; only its link to this character goes.")}
        onConfirm={() => write(all.filter((other) => other !== removing), t("removed a reference"))} onClose={() => setRemoving(null)} />}
    </CatFold>
  );
}

type FromBoardProps = { character: Character; act: Act; onOpenBoard?: OpenBoard };

// The boards a character came from (catalog canvas 2026-10-28, A1): each board's name, the things on
// it the character was made of (a group, pictures, notes) as chips, *open on the board* (the board
// with those things selected), and its ⋯ with *remove…* to unlink it. A character made on the board is linked to it
// at once; *link a board…* links one of the game's boards by hand, whole.
export function FromBoard({ character, act, onOpenBoard }: FromBoardProps): JSX.Element {
  const showBanner = useBanner();
  // A failed read offers no board to link, and says why.
  const [boards] = useAnswer(() => api.board.boards().then((list): BoardSummary[] => list.boards), [], { onError: (e) => showBanner.error(e), empty: [] });
  const links = character.boards || [];
  const write = (next: Array<{ project: string | null; board_id: string; item_ids: string[] }>, message: string) =>
    act(api.catalog.characters.save({ id: character.id, boards: next.map(({ project, board_id, item_ids }) => ({ project, board_id, item_ids })) }), message);
  const linkable = (boards || []).filter((b) => !links.some((l) => l.here && l.board_id === b.id));
  return (
    <CatFold id="boards" className="cat-boards" title={t("from the board")}
      summary={links.length ? tn(links.length, "{n} board", "{n} boards") : t("not linked to a board")}>
      <div class="cat-row">
        <span class="hint">{links.length === 0 ? t("not linked to a board") : t("the board it was made on, and its things there")}</span></div>
      {links.map((link) => <BoardLink key={link.project + link.board_id} link={link} onOpenBoard={onOpenBoard}
        onUnlink={() => write(links.filter((other) => other !== link), t("unlinked the board"))} />)}
      {linkable.length > 0 && <SelectBox label={t("link a board")} placeholder={t("link a board…")} value=""
        options={linkable.map((b) => ({ value: b.id, label: b.name, detail: tn(b.things, "{n} thing", "{n} things") }))}
        onChange={(e) => write([...links, { project: null, board_id: e.currentTarget.value, item_ids: [] }], t("linked the board"))} />}
    </CatFold>
  );
}

type BoardLinkProps = { link: CharacterBoard; onOpenBoard?: OpenBoard; onUnlink: () => void };

// One board the character came from: its name, its things as chips, and the ways on.
function BoardLink({ link, onOpenBoard, onUnlink }: BoardLinkProps): JSX.Element {
  const isThere = link.here && link.name != null;
  const things = link.things || [];
  return (
    <div class={"cat-board" + (isThere ? "" : " gone")}>
      <IconBoard size="md" />
      <b>{isThere ? link.name : link.here ? t("a board no longer there") : t("a board of another game")}</b>
      {link.removed && <span class="hint">{t("removed")}</span>}
      <span class="cat-chips">
        {link.item_ids.length === 0 ? <span class="hint">{t("the whole board")}</span>
          : things.map((thing) => <Chip key={thing.id} className="cat-board-thing" title={thing.kind}>{thing.label}</Chip>)}
        {isThere && things.length < link.item_ids.length && <span class="hint">{tn(link.item_ids.length - things.length, "{n} thing gone", "{n} things gone")}</span>}
      </span>
      <span class="grow"></span>
      {isThere && !link.removed && onOpenBoard && <button type="button" class="btn text small"
        onClick={() => onOpenBoard(link.board_id, link.item_ids)}>{t("open on the board →")}</button>}
      <BoardLinkMore name={link.name ?? t("board")} onUnlink={onUnlink} />
    </div>
  );
}

// The link's ⋯: "remove…" asks first; the board itself stays (RemoveInMore's way, fields.tsx).
function BoardLinkMore({ name, onUnlink }: { name: string; onUnlink: () => unknown }): JSX.Element {
  const [isAsking, setAsking] = useState(false);
  return (
    <>
      <MenuButton icon={<IconMore size="md" />} label={t("more for {name}", { name })} title={t("more")}
        items={[{ id: "remove", label: t("remove…"), danger: true, icon: <IconTrash size="md" /> }]} onPick={() => setAsking(true)} />
      {isAsking && <RemoveDialog what={t("the link to this board")} kind={t("board")}
        stays={t("The board stays as it is; only its link to this character goes.")} onConfirm={onUnlink} onClose={() => setAsking(false)} />}
    </>
  );
}

// The dock's *character…* (board fixes canvas 2026-11-14, H1b): the catalog's characters as a
// grid of tiles, each showing what its card will show (portrait, name, role, how much is made,
// the made animations: still, playing while the tile is hovered or focused). A click picks one,
// a double-click or Enter puts it on; one already on this board is marked and cannot be picked.
// The dialog is as big as what it holds.
//
//   <CharacterAddDialog at things onPut onClose />   // kinds.tsx, the character kind's add

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { EmptyState, GoTo, Loading, NoMatch } from "../../ui/empty.js";
import { TextField } from "../../ui/fields.js";
import { Sprite, usePlayback } from "../../shared/anim_play.js";
import type { Clock } from "../../shared/anim_play.js";
import { Portrait } from "./character.js";
import { CARD_W, cardHeight, cardsOf, createCharacter, madeOf, reelOf } from "./cast.js";
import type { Cast, CatalogData, Character, Coverage, ReelSlot } from "./cast.js";
import type { AddDialogProps } from "./kinds.js";

type Read = { data: CatalogData; matrix: Coverage };

// The board's catalog (cast.ts), read again as the dialog opens: what the board holds meanwhile,
// null while nothing is read, false when it cannot be. The board's cards follow the same read.
function useCatalogRead(cast: Cast): Read | null | false {
  const [isFailed, setFailed] = useState(false);
  useEffect(() => { cast.reload().then((isRead) => setFailed(!isRead)); }, []);
  if (cast.data && cast.matrix) return { data: cast.data, matrix: cast.matrix };
  return isFailed ? false : null;
}

// "player · 2 of 3 made", or "player · nothing made".
function tileFacts(character: Character, reel: ReelSlot[]): string {
  const made = madeOf(reel).length;
  return [character.role, made ? t("{made} of {all} made", { made, all: reel.length }) : t("nothing made")].filter(Boolean).join(" · ");
}

type TileProps = {
  character: Character;
  reel: ReelSlot[];
  clock: Clock;
  isOn: boolean;
  isThere: boolean;
  onPick: () => void;
  onPut: () => void;
};

// What a tile holds: its head, and under it the made animations or the mark of one already here.
function TileParts({ character, reel, clock, isThere, isLive }: Pick<TileProps, "character" | "reel" | "clock" | "isThere"> & { isLive: boolean }): JSX.Element {
  const made = madeOf(reel);
  return (
    <>
      <span class="bd-cast-head">
        <Portrait character={character} />
        <span class="bd-cast-who"><b class="bd-cast-name">{character.name}</b><span class="hint">{tileFacts(character, reel)}</span></span>
      </span>
      <span class="bd-cast-anims">
        {isThere && <span class="badge info mini">{t("on this board")}</span>}
        {!isThere && made.map(({ type, url }) => <Sprite key={type.id} url={url} clock={isLive ? clock : null} index={isLive ? null : 0} alt={type.name} />)}
        {!isThere && !made.length && <span class="hint">{t("nothing made yet")}</span>}
      </span>
    </>
  );
}

// A character tile: a button that picks it (Enter or a double-click puts it on); one already on
// the board is no button.
function CharacterTile(props: TileProps): JSX.Element {
  const { character, isOn, isThere, onPick, onPut } = props;
  const [isLive, setLive] = useState(false);
  if (isThere) return <span class="bd-cast-tile there" aria-disabled="true"><TileParts {...props} isLive={false} /></span>;
  const handleKey = (e: KeyboardEvent) => { if (e.key === "Enter") { e.preventDefault(); onPut(); } };
  return (
    <button type="button" class={"bd-cast-tile" + (isOn ? " on" : "")} aria-pressed={isOn} title={character.description || undefined}
      onClick={onPick} onDblClick={onPut} onKeyDown={handleKey}
      onPointerEnter={() => setLive(true)} onPointerLeave={() => setLive(false)} onFocus={() => setLive(true)} onBlur={() => setLive(false)}>
      <TileParts {...props} isLive={isLive} />
    </button>
  );
}

const matches = (character: Character, query: string): boolean =>
  !query || character.name.toLowerCase().includes(query) || (character.role || "").toLowerCase().includes(query);

type GridProps = { read: Read; query: string; there: ReadonlySet<string>; picked: string | null; onPick: (id: string) => void; onPut: (character: Character) => void; onClear: () => void };

// The tiles the search leaves, three to a row.
function CastGrid({ read, query, there, picked, onPick, onPut, onClear }: GridProps): JSX.Element {
  const playback = usePlayback("board.cast");
  const shown = read.data.characters.filter((character) => matches(character, query));
  if (!shown.length) return <NoMatch inline title={t("no character matches “{query}”", { query })} onClear={onClear} />;
  return (
    <div class="bd-cast-grid">
      {shown.map((character) => <CharacterTile key={character.id} character={character} reel={reelOf(read.data, read.matrix, character)}
        clock={playback.clock} isOn={picked === character.id} isThere={there.has(character.id)}
        onPick={() => onPick(character.id)} onPut={() => onPut(character)} />)}
    </div>
  );
}

// The characters a search leaves that can still be put on.
const freeOf = (read: Read, query: string, there: ReadonlySet<string>): Character[] =>
  read.data.characters.filter((character) => matches(character, query) && !there.has(character.id));

export function CharacterAddDialog({ at, things, cast, onPut, onClose }: AddDialogProps): JSX.Element {
  const read = useCatalogRead(cast);
  const [search, setSearch] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const query = search.trim().toLowerCase();
  const there = new Set(cardsOf(things).map((card) => card.ref));
  const all = read ? read.data.characters : [];
  const free = read ? freeOf(read, query, there) : [];
  const chosen = free.find((character) => character.id === picked) ?? null;
  const put = (character: Character | null | undefined) => {
    if (read && character) onPut(createCharacter(at, character, cardHeight(character, reelOf(read.data, read.matrix, character), CARD_W)));
  };
  return (
    <Dialog className="bd-cast-dialog" label={t("a character for the board")} onClose={onClose}>
      <DialogHeader title={t("a character for the board")} onClose={onClose} />
      <div class="dialog-body bd-cast">
        {read === null && <Loading>{t("reading the catalog…")}</Loading>}
        {read !== null && !all.length && <EmptyState inline needs title={t("no characters in the catalog yet")}
          action={<GoTo href="#/catalog">{t("catalog")}</GoTo>}>{t("Add one in the catalog, or make one from a group's pictures here.")}</EmptyState>}
        {read && all.length > 0 && <TextField bare autoFocus type="search" ariaLabel={t("search a name or a role")} placeholder={t("search a name or a role")}
          value={search} onInput={(e) => setSearch(e.currentTarget.value)} onEnter={() => put(chosen ?? (free.length === 1 ? free[0] : null))} />}
        {read && all.length > 0 && <CastGrid read={read} query={query} there={there} picked={chosen?.id ?? null}
          onPick={setPicked} onPut={put} onClear={() => setSearch("")} />}
      </div>
      <div class="dialog-footer bd-cast-foot">
        {all.length > 0 && <span class="hint bd-cast-count">{tn(all.length, "{n} character in the catalog", "{n} characters in the catalog")}
          <GoTo href="#/catalog">{t("open the catalog")}</GoTo></span>}
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!chosen} onClick={() => put(chosen)}>{t("put on the board")}</button>
      </div>
    </Dialog>
  );
}

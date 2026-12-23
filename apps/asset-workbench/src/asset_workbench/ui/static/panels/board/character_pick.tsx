// The shelf's *characters* (shelf.tsx; from the dock's *character…* of 2026-11-14, H1b): the catalog's
// characters as tiles, each showing what its card will show (portrait, name, role, how much is made,
// the made animations: still, playing while the tile is hovered or focused). A click puts one on the
// board, a drag puts it in its place; one already on this board is marked and cannot be put again.
//
//   <CastShelf cast there onPut />

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { joined } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { CouldNotLoad, EmptyState, GoTo, Loading, NoMatch } from "../../ui/empty.js";
import { TextField } from "../../ui/fields.js";
import { Sprite, usePlayback } from "../../shared/anim_play.js";
import type { Clock } from "../../shared/anim_play.js";
import { holds } from "../../shared/shelf_drag.js";
import { Portrait } from "./character.js";
import { madeOf, reelOf } from "./cast.js";
import type { Cast, CatalogData, Character, Coverage, ReelSlot } from "./cast.js";

type Read = { data: CatalogData; matrix: Coverage };

// The board's catalog (cast.ts), read again as the tab opens: what the board holds meanwhile,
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
  return joined(character.role, made ? t("{made} of {all} made", { made, all: reel.length }) : t("nothing made"));
}

type TileProps = {
  character: Character;
  reel: ReelSlot[];
  clock: Clock;
  isThere: boolean;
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

// A character tile: a button that puts it on the board; one already there is no button.
function CharacterTile(props: TileProps): JSX.Element {
  const { character, isThere, onPut } = props;
  const [isLive, setLive] = useState(false);
  if (isThere) return <span class="bd-cast-tile there" aria-disabled="true"><TileParts {...props} isLive={false} /></span>;
  return (
    <button type="button" class="bd-cast-tile" title={character.description || undefined} onClick={onPut}
      draggable onDragStart={holds({ what: "character", id: character.id })}
      onPointerEnter={() => setLive(true)} onPointerLeave={() => setLive(false)} onFocus={() => setLive(true)} onBlur={() => setLive(false)}>
      <TileParts {...props} isLive={isLive} />
    </button>
  );
}

const matches = (character: Character, query: string): boolean =>
  !query || character.name.toLowerCase().includes(query) || (character.role || "").toLowerCase().includes(query);

type GridProps = { read: Read; query: string; there: ReadonlySet<string>; onPut: (id: string) => void; onClear: () => void };

// The tiles the search leaves.
function CastGrid({ read, query, there, onPut, onClear }: GridProps): JSX.Element {
  const playback = usePlayback("board.cast");
  const shown = read.data.characters.filter((character) => matches(character, query));
  if (!shown.length) return <NoMatch inline title={t("no character matches “{query}”", { query })} onClear={onClear} />;
  return (
    <div class="bd-cast-grid">
      {shown.map((character) => <CharacterTile key={character.id} character={character} reel={reelOf(read.data, read.matrix, character)}
        clock={playback.clock} isThere={there.has(character.id)} onPut={() => onPut(character.id)} />)}
    </div>
  );
}

type CastShelfProps = { cast: Cast; there: ReadonlySet<string>; onPut: (id: string) => void };

// Enter in the search puts on the one it leaves.
export function CastShelf({ cast, there, onPut }: CastShelfProps): JSX.Element {
  const read = useCatalogRead(cast);
  const [search, setSearch] = useState("");
  if (read === null) return <Loading inline>{t("reading the catalog…")}</Loading>;
  if (read === false) return <CouldNotLoad inline title={t("could not read the catalog")} onRetry={() => cast.reload()} />;
  const all = read.data.characters;
  if (!all.length) {
    return <EmptyState inline needs title={t("no characters in the catalog yet")}
      action={<GoTo href="#/catalog">{t("catalog")}</GoTo>}>{t("Add one in the catalog, or make one from a group's pictures here.")}</EmptyState>;
  }
  const query = search.trim().toLowerCase();
  const free = all.filter((character) => matches(character, query) && !there.has(character.id));
  return (
    <>
      <TextField bare type="search" ariaLabel={t("search a name or a role")} placeholder={t("search a name or a role")}
        value={search} onInput={(e) => setSearch(e.currentTarget.value)} onEnter={() => { if (query && free.length === 1) onPut(free[0].id); }} />
      <CastGrid read={read} query={query} there={there} onPut={onPut} onClear={() => setSearch("")} />
      <span class="hint">{tn(all.length, "{n} character in the catalog", "{n} characters in the catalog")}{" "}
        <GoTo href="#/catalog">{t("open the catalog")}</GoTo></span>
    </>
  );
}

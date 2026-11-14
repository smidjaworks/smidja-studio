// A catalog character's card on a board (board prototyping canvas 2026-11-13, E1; M1 step 3):
// nothing of the character is copied, the card shows it as the catalog has it now (cast.ts reads
// it). Its head is the portrait, the name and a line of what the catalog knows (role, standing
// height, how many of its animations are made); a card tall enough shows a reel under it, each
// made animation playing on the board's clock (live.tsx, so the head's *animate* stops them)
// and each one still owed an empty slot; taller still, its sounds, each a shared `TrackLine`.
// A character the catalog no longer has is a dashed card with its last name.
//
//   <CastProvider value={cast}>…</CastProvider>   // round the editor (board.tsx)
//   <CharacterBody item={item} … />                // the card (kinds.tsx)
//   <CharacterBar item={item} ctx={ctx} />         // its bar
//   <CharacterAddDialog at onPut onClose />        // the dock's *character…*

import type { JSX } from "preact";
import { createContext } from "../../vendor/preact.module.js";
import { useContext, useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { Chip } from "../../ui/chip.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { EmptySlot, EmptyState, GoTo, Loading } from "../../ui/empty.js";
import { IconUser } from "../../ui/icons.js";
import { MenuButton } from "../../ui/menus.js";
import { Sprite } from "../../shared/anim_play.js";
import { sourceOf } from "../../shared/sources.js";
import { TrackLine } from "../../shared/track_player.js";
import { useLive, useSeen } from "./live.js";
import { keepButton } from "./sound.js";
import { createCharacter, laidOut, partRefs, reelOf } from "./cast.js";
import type { Cast, Character, ReelSlot } from "./cast.js";
import type { CharacterItem } from "./model.js";
import type { AddDialogProps, BodyProps, KindContext } from "./kinds.js";

const CastContext = createContext<Cast | null>(null);
export const CastProvider = CastContext.Provider;
const useCast = (): Cast | null => useContext(CastContext);

// A card this high shows its reel under its head; this high, its sounds under the reel.
const REEL_FROM = 150;
const SOUNDS_FROM = 220;

// The character a card points at: undefined while the catalog is read, null once it has none.
function useCharacter(item: CharacterItem): Character | null | undefined {
  const cast = useCast();
  if (!cast?.data) return undefined;
  return cast.data.characters.find((one) => one.id === item.ref) ?? null;
}

function Portrait({ character }: { character: Character | null | undefined }): JSX.Element {
  const link = character?.portrait;
  if (!link || link.ok === false) return <span class="bd-char-portrait none"><IconUser size="lg" /></span>;
  return <img class="bd-char-portrait" src={sourceOf(link).thumbUrl(link, 160)} alt="" draggable={false} />;
}

// "enemy · 48 px · 2 of 5 made": what the catalog knows of it.
function factsOf(character: Character, reel: ReelSlot[]): string {
  const made = reel.filter((slot) => slot.url).length;
  return [
    character.role,
    character.effective_height ? `${character.effective_height} px` : null,
    reel.length ? t("{made} of {all} made", { made, all: reel.length }) : null,
  ].filter(Boolean).join(" · ");
}

type HeadProps = { item: CharacterItem; character: Character | null | undefined; reel: ReelSlot[] };

function CardHead({ item, character, reel }: HeadProps): JSX.Element {
  return (
    <div class="bd-char-head">
      <Portrait character={character} />
      <span class="bd-char-who">
        <b class="bd-char-name">{character?.name ?? item.name}</b>
        {character && <span class="hint">{factsOf(character, reel)}</span>}
        {character === null && <Chip className="warn">{t("no longer in the catalog")}</Chip>}
      </span>
    </div>
  );
}

// The reel: each made animation playing on the board's clock while the card is in the window
// (its first frame while *animate* is off), each one owed an empty slot, its name on both.
function Reel({ reel, isSeen }: { reel: ReelSlot[]; isSeen: boolean }): JSX.Element {
  const live = useLive();
  const isPlaying = !!live?.isPlaying;
  const clock = live && isPlaying && isSeen ? live.clock : null;
  return (
    <div class={"bd-char-reel" + (clock ? " playing" : "")}>
      {reel.map(({ type, url }) => (url
        ? <span key={type.id} class="bd-char-anim"><Sprite url={url} clock={clock} index={isPlaying ? null : 0} alt={type.name} />
          <span class="bd-char-anim-name">{type.name}</span></span>
        : <EmptySlot key={type.id} icon={null} small className="bd-char-anim owed">{type.name}</EmptySlot>))}
    </div>
  );
}

// Its sounds, each to play: the action or the voice line it is for beside it.
function Sounds({ character, names }: { character: Character; names: Map<string, string> }): JSX.Element {
  return (
    <div class="bd-char-sounds" onPointerDown={keepButton}>
      {character.sounds.map((sound) => {
        const label = sound.voice || names.get(sound.anim_type_id ?? "") || t("sound");
        return <span key={sound.id} class="bd-char-sound"><TrackLine id={"board-" + sound.id} src={api.library.imageUrl(sound.track_ref)} label={label} />
          <span class="bd-char-sound-name">{label}</span></span>;
      })}
    </div>
  );
}

export function CharacterBody({ item }: BodyProps<CharacterItem>): JSX.Element {
  const cast = useCast();
  const character = useCharacter(item);
  const cardRef = useRef<HTMLDivElement | null>(null);
  const isSeen = useSeen(cardRef);
  const reel = character && cast?.data && cast.matrix ? reelOf(cast.data, cast.matrix, character) : [];
  const names = new Map((cast?.data?.anim_types ?? []).map((type) => [type.id, type.name]));
  return (
    <div class={"bd-char-card" + (character === null ? " gone" : "")} ref={cardRef}>
      <CardHead item={item} character={character} reel={reel} />
      {character && reel.length > 0 && item.h >= REEL_FROM && <Reel reel={reel} isSeen={isSeen} />}
      {character && character.sounds.length > 0 && item.h >= SOUNDS_FROM && <Sounds character={character} names={names} />}
    </div>
  );
}

// *lay out its parts*, asked of the server one part at a time and put on the board at once.
function useLayOut(item: CharacterItem, character: Character | null | undefined, ctx: KindContext) {
  const cast = useCast();
  const [isBusy, setBusy] = useState(false);
  const refs = character && cast?.data ? partRefs(cast.data, character) : [];
  const layOut = () => {
    setBusy(true);
    laidOut(item, refs, ctx.things).then((items) => { if (items.length) ctx.put(items); }).finally(() => setBusy(false));
  };
  return { canLayOut: refs.length > 0, isBusy, layOut };
}

// A card's bar. Its name is the catalog's, so it is said, not a field. A character the catalog
// no longer has can only be taken off.
export function CharacterBar({ item, ctx }: { item: CharacterItem; ctx: KindContext }): JSX.Element {
  const character = useCharacter(item);
  const parts = useLayOut(item, character, ctx);
  const openCatalog = ctx.openCatalog;
  return (
    <>
      <span class="hint">{t("character")} · {character?.name ?? item.name}</span>
      {character === null && <Chip className="warn">{t("no longer in the catalog")}</Chip>}
      {character && openCatalog && <button type="button" class="btn text small" onClick={() => openCatalog("character", item.ref)}>{t("open in the catalog →")}</button>}
      {character && ctx.makes.length > 0 && <MenuButton label={t("make…")} caret items={ctx.makes} onPick={ctx.make} />}
      {character && <button type="button" class="btn tonal small" disabled={!parts.canLayOut || parts.isBusy}
        title={t("its portrait, references and sheets as pictures beside it, in a group")} onClick={parts.layOut}>{t("lay out its parts")}</button>}
      <button type="button" class="btn text small danger" title={t("the card goes; the character stays in the catalog")}
        onClick={ctx.remove}>{t("take off the board")}</button>
    </>
  );
}

// The dock's *character…*: the catalog's characters, each a row; a click puts its card on.
export function CharacterAddDialog({ at, onPut, onClose }: AddDialogProps): JSX.Element {
  const [cast, setCast] = useState<Character[] | null>(null);
  useEffect(() => { api.catalog.read().then((data) => setCast(data.characters)).catch(() => setCast([])); }, []);
  return (
    <Dialog size="medium" label={t("a character for the board")} onClose={onClose}>
      <DialogHeader title={t("a character for the board")} onClose={onClose} />
      <div class="dialog-body bd-cast">
        {cast === null && <Loading>{t("reading the catalog…")}</Loading>}
        {cast?.length === 0 && <EmptyState inline needs title={t("no characters in the catalog yet")}
          action={<GoTo href="#/catalog">{t("catalog")}</GoTo>}>{t("Add one in the catalog, or make one from a group's pictures here.")}</EmptyState>}
        {cast?.map((character) => (
          <button type="button" key={character.id} class="bd-cast-row" onClick={() => onPut(createCharacter(at, character))}>
            <Portrait character={character} /><b>{character.name}</b><span class="hint">{character.role}</span>
          </button>))}
      </div>
    </Dialog>
  );
}

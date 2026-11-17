// A character's looks (looks canvas 2026-11-17, L1a): the same character holding or wearing other
// things, sharing her body and animations. Left, her looks (the base first); right, the one picked:
// its picture (made with the edit dialog, L5), its name and the name its exports carry, what it
// holds and wears (a SlotRow per slot of the game, look_parts.tsx) and her animations as the look
// has them: followed from the base while all it holds is attached, drawn again once one is drawn in.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { IconLayers, IconPlus } from "../../ui/icons.js";
import { EmptyState } from "../../ui/empty.js";
import { Avatar, StatusTag } from "../../shared/catalog_status.js";
import { Thumb } from "../../shared/thumb.js";
import { openLook } from "../../shared/edit_pictures.js";
import type { EditPicture } from "../../shared/edit_pictures.js";
import * as api from "../../lib/api.js";
import { linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById, LinkLike } from "./portrait.js";
import { SlotRow } from "./look_parts.js";
import type { SlotChange } from "./look_parts.js";
import { LookFields } from "./look_fields.js";
import { filledIn, freshName, heldText, looksOf } from "./looks_model.js";
import type { Act, CatalogData, Character, CharacterLook, CoverageMatrix } from "./state.js";
import { t } from "../../lib/i18n.js";

type LooksViewProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act };

export function LooksView({ data, matrix, character, act }: LooksViewProps): JSX.Element {
  const looks = looksOf(data, character.id);
  const [picked, setPicked] = useState<string>(looks[0]?.id ?? "");
  const look = looks.find((one) => one.id === picked) ?? looks[0];
  const { byId } = useLibrary();
  const add = () => act(api.catalog.looks.save({ character_id: character.id, name: freshName(looks) }), t("added a look"))
    .then((saved) => { if (saved) setPicked(saved.id); });
  return (
    <div class="looks">
      <LookList character={character} looks={looks} picked={look?.id ?? ""} byId={byId} onPick={setPicked} onAdd={add} />
      {look
        ? <LookPanel data={data} matrix={matrix} character={character} look={look} byId={byId} act={act} />
        : <EmptyState inline icon={IconLayers} title={t("no looks yet")}>{t("A new look… gives her something to hold or wear.")}</EmptyState>}
    </div>
  );
}

type LookListProps = { character: Character; looks: CharacterLook[]; picked: string; byId: LibraryById; onPick: (id: string) => void; onAdd: () => void };

function LookList({ character, looks, picked, byId, onPick, onAdd }: LookListProps): JSX.Element {
  const portrait = linkThumb(character.portrait, byId, 96);
  const isBaseDefault = !looks.some((look) => look.is_default);
  return (
    <div class="looks-list">
      <div class="cat-item base"><Avatar name={character.name} src={portrait} />
        <span class="grow"><b>{t("the base")}{isBaseDefault && <span class="hint"> · {t("default")}</span>}</b><span class="hint">{t("her own: nothing held")}</span></span></div>
      {looks.map((look) => (
        <button type="button" key={look.id} class={"cat-item" + (look.id === picked ? " on" : "")} aria-pressed={look.id === picked} onClick={() => onPick(look.id)}>
          <Avatar name={look.name} src={linkThumb(look.picture, byId, 96) || portrait} />
          <span class="grow"><b>{look.name}{look.is_default && <span class="hint"> · {t("default")}</span>}</b><span class="hint">{heldText(look)}</span></span>
        </button>
      ))}
      <button type="button" class="btn text small" onClick={onAdd}><IconPlus size="sm" /> {t("a new look…")}</button>
      <p class="hint">{t("A look is the same character holding or wearing something else: it shares her animations. A different body or palette is a variant, a character of its own.")}</p>
    </div>
  );
}

type LookPanelProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; look: CharacterLook; byId: LibraryById; act: Act };

function LookPanel({ data, matrix, character, look, byId, act }: LookPanelProps): JSX.Element {
  const picture = linkThumb(look.picture, byId, 320);
  const pictures = lookPictures(data, character, look, byId);
  return (
    <div class="look-panel">
      <div class="look-top">
        <span class="look-picture">{picture ? <Thumb src={picture} alt={look.name} /> : <Avatar name={look.name} size="l" />}</span>
        <LookFields key={look.id + look.updated} character={character} look={look} act={act}
          onPicture={pictures ? () => openLook(pictures.pictures, pictures.look) : null} />
      </div>
      <h3>{t("what it holds and wears")}</h3>
      <LookSlots data={data} look={look} byId={byId} act={act} />
      <LookAnimations data={data} matrix={matrix} character={character} look={look} />
    </div>
  );
}

// A link as a picture the edit dialog takes: a library entry's.
function asPicture(link: LinkLike | null | undefined, byId: LibraryById, label: string): EditPicture | null {
  if (!link || link.kind !== "library" || !byId.get(link.ref)) return null;
  return { key: "library:" + link.ref, library: link.ref, thumb: linkThumb(link, byId, 320), label };
}

// The edit dialog's pictures for the look: her portrait, then each item that has a picture.
function lookPictures(data: CatalogData, character: Character, look: CharacterLook, byId: LibraryById) {
  const her = asPicture(character.portrait, byId, `${character.name} · ${look.name}`);
  if (!her) return null;
  const items = look.slots.flatMap((held) => {
    const asset = data.assets.find((a) => a.id === held.asset_id);
    const picture = asset && asPicture(asset.source, byId, asset.name);
    const slot = data.item_slots.find((s) => s.id === held.slot_id);
    return picture && slot ? [{ picture, slot: slot.name }] : [];
  });
  return { pictures: [her, ...items.map((item) => item.picture)], look: { id: look.id, name: look.name, slots: items.map((item) => item.slot) } };
}

type LookSlotsProps = { data: CatalogData; look: CharacterLook; byId: LibraryById; act: Act };

// A SlotRow per slot of the game; a change is written at once, with the item there was.
function LookSlots({ data, look, byId, act }: LookSlotsProps): JSX.Element {
  const write = (slotId: string, change: SlotChange) => {
    const held = filledIn(look, slotId);
    const assetId = change.asset_id !== undefined ? change.asset_id : held?.asset_id ?? null;
    const kept = change.asset_id !== undefined ? {} : { how: change.how ?? held?.how, layer: change.layer ?? held?.layer };
    return act(api.catalog.looks.slot({ look_id: look.id, slot_id: slotId, asset_id: assetId, ...kept }));
  };
  return (
    <div class="slot-rows">
      {data.item_slots.map((slot) => <SlotRow key={slot.id} data={data} slot={slot} held={filledIn(look, slot.id)} byId={byId}
        onChange={(change) => write(slot.id, change)} />)}
    </div>
  );
}

type LookAnimationsProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; look: CharacterLook };

// One row per animation she requires: its status, and whether the look follows the base in it.
function LookAnimations({ data, matrix, character, look }: LookAnimationsProps): JSX.Element {
  const row = matrix.rows.find((r) => r.character_id === character.id)?.looks.find((one) => one.look_id === look.id);
  const kinds = data.anim_types.filter((kind) => row?.cells[kind.id] && (row.cells[kind.id].required || row.cells[kind.id].follows));
  return (
    <div class="look-anims">
      <h3>{t("its animations")} <span class="hint">{row?.drawn ? t("drawn again for this look: something it holds is drawn in") : t("the base's, with what it holds attached")}</span></h3>
      {kinds.length === 0 && <EmptyState inline title={t("no animations required yet")}>{t("Give her a template, or any animation, in details.")}</EmptyState>}
      {kinds.map((kind) => {
        const cell = row!.cells[kind.id];
        return <div class="cat-row" key={kind.id}><span class="grow">{kind.name}</span><StatusTag status={cell.status} />
          <span class="hint">{cell.follows ? t("follows the base") : t("{done} of {total} drawn", { done: cell.done, total: cell.total })}</span></div>;
      })}
    </div>
  );
}

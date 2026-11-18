// A character's gallery (catalog canvas 2026-11-17, G2a): every picture it keeps, its references and
// its promotional and concept art, as the app's grid of pictures (`ImageTile` cards in a
// `.gallery-grid`, S · M · L remembered like the assets'), with filter chips over them.
// A double-click (or a tile's enlarge button) opens the assets' viewer on them (gallery_viewer.tsx).
// One picked shows in the panel beside the grid (gallery_panel.tsx); several picked bring up the
// selection bar, docked on the key hints that say what a click does, which sets what they are,
// opens them in assets or takes them out. Only a reference
// is ever sent to a render. Files dropped on it are added as what the filter shows (a reference
// under *all*); *add pictures…* is the references picker. The model is gallery_model.ts.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { usePlaceDrop } from "../../lib/hooks.js";
import { ChipGroup } from "../../ui/chip.js";
import { DropVeil } from "../../ui/drop_veil.js";
import { KeyHints } from "../../ui/key_hints.js";
import { EmptyState } from "../../ui/empty.js";
import { IconImage, IconPlus } from "../../ui/icons.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { ImageTile } from "../../shared/imagetile.js";
import { TileSize, tileClass, useTileSize } from "../../shared/tilesize.js";
import { DRAWN_FROM } from "../../shared/character_refs.js";
import type { RefRole } from "../../shared/character_refs.js";
import { linkLabel, linkThumb, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { ReferencesDialog } from "./references_dialog.js";
import { GalleryBulk, GalleryPanel } from "./gallery_panel.js";
import { GalleryViewer } from "./gallery_viewer.js";
import { countOf, galleryWrites, roleOf, shownOf, useGalleryPick } from "./gallery_model.js";
import type { GalleryFilter, GalleryRef } from "./gallery_model.js";
import type { Act, Character } from "./state.js";
import { t, tn, tw, w } from "../../lib/i18n.js";

const FILTERS: ReadonlyArray<[GalleryFilter, string]> = [["all", w("all")], ["reference", w("references")], ["promotional", w("promotional")], ["concept", w("concept")]];

// What a picture added under a filter is: what the filter shows, a reference under *all*.
const addedAs = (filter: GalleryFilter): RefRole => (filter === "all" ? DRAWN_FROM : filter);

const isPortraitOf = (character: Character, ref: GalleryRef): boolean => !!character.portrait
  && character.portrait.kind === ref.kind && character.portrait.ref === ref.ref && (character.portrait.project || null) === (ref.project || null);

// What a click does here, said under the grid: a grid beside a detail panel picks one, so a plain
// click shows it alone (docs/design/patterns.md, a grid with a selection; canvas 2026-11-18, 10B).
const PICK_KEYS = (): Array<[string, string]> => [
  ["click", t("show it alone")], ["ctrl-click", t("add or drop it")], ["shift-click", t("a range")],
  ["double-click", t("open it big")],
];

type GalleryViewProps = { character: Character; act: Act };

export function GalleryView({ character, act }: GalleryViewProps): JSX.Element {
  const { byId } = useLibrary();
  const [filter, setFilter] = useState<GalleryFilter>("all");
  const [isAdding, setAdding] = useState(false);
  const [leaving, setLeaving] = useState<Set<string> | null>(null);
  const [viewing, setViewing] = useState<number | null>(null);
  const pick = useGalleryPick();
  const [tiles, setTiles] = useTileSize("catalog.gallery", "global");
  const refs = character.references || [];
  const shown = shownOf(refs, filter);
  const picked = refs.filter((ref) => pick.picked.has(ref.id));
  const writes = galleryWrites(character, act);
  const [dragged, dropHandlers] = usePlaceDrop((files) => { writes.addFiles(files, addedAs(filter)); });
  const ways = { character, byId, writes, onTakeOut: (ids: Set<string>) => setLeaving(ids), onClear: pick.clear };
  return (
    <div class="cat-gallery" {...dropHandlers}>
      {dragged !== null && <DropVeil title={t("drop to add to {name}'s gallery", { name: character.name })}
        hint={tn(dragged, "{n} file, added as {role}", "{n} files, added as {role}", { role: tw(addedAs(filter)) })} />}
      <div class="cat-row cat-gallery-bar">
        <ChipGroup label={t("show")} className="cat-chips" value={filter} onChange={setFilter}
          options={FILTERS.map(([value, word]) => [value, tw(word), countOf(refs, value)])} />
        <span class="grow"></span>
        <span class="hint">{t("drop pictures here, or")}</span>
        <button type="button" class="btn tonal small" onClick={() => setAdding(true)}><IconPlus size="sm" /> {t("add pictures…")}</button>
        <TileSize value={tiles} onChange={setTiles} />
      </div>
      <div class={"cat-gallery-body " + tileClass(tiles)}>
        <GalleryGrid character={character} shown={shown} byId={byId} picked={pick.picked} onClick={(id, event) => pick.click(id, event, shown)}
          onTick={(id) => pick.toggle(id)} onOpen={(id) => setViewing(shown.findIndex((ref) => ref.id === id))} />
        {picked.length === 1 ? <GalleryPanel {...ways} link={picked[0]} isPortrait={isPortraitOf(character, picked[0])} />
          : <aside class="cat-gpanel"><p class="hint">{picked.length ? tn(picked.length, "{n} picked", "{n} picked") : t("pick a picture to see it here")}</p></aside>}
      </div>
      <KeyHints className="cat-gallery-keys" keys={PICK_KEYS()} dock={picked.length > 1 && <GalleryBulk {...ways} links={picked} />} />
      {viewing !== null && shown.length > 0 && <GalleryViewer character={character} shown={shown} byId={byId} at={viewing}
        onIndex={setViewing} onClose={() => setViewing(null)} onTakeOut={(ids) => setLeaving(ids)} />}
      {isAdding && <ReferencesDialog character={character} act={act} role={addedAs(filter)} onClose={() => setAdding(false)} />}
      {leaving && <RemoveDialog what={tn(leaving.size, "{n} picture", "{n} pictures")} kind={t("picture")}
        stays={t("The pictures stay in assets; only their place in this gallery goes.")}
        onConfirm={() => writes.takeOut(leaving).then(() => pick.clear())} onClose={() => setLeaving(null)} />}
    </div>
  );
}

type GalleryGridProps = {
  character: Character;
  shown: GalleryRef[];
  byId: LibraryById;
  picked: Set<string>;
  onClick: (id: string, event: MouseEvent) => void;
  onTick: (id: string) => void;
  onOpen: (id: string) => void;
};

// The pictures the filter shows, as many to a row as the tile size fits, each whole.
function GalleryGrid({ character, shown, byId, picked, onClick, onTick, onOpen }: GalleryGridProps): JSX.Element {
  if (shown.length === 0) {
    return <EmptyState inline icon={IconImage} title={t("no pictures here yet")} className="cat-gallery-grid">
      {t("Drop pictures here, or add some from assets, renders or the boards.")}</EmptyState>;
  }
  return (
    <div class="gallery-grid cat-gallery-grid" role="group" aria-label={t("gallery of {name}", { name: character.name })}>
      {shown.map((ref) => <GalleryTile key={ref.id} link={ref} byId={byId} isPortrait={isPortraitOf(character, ref)}
        isPicked={picked.has(ref.id)} onClick={(event) => onClick(ref.id, event)} onTick={() => onTick(ref.id)}
        onOpen={() => onOpen(ref.id)} />)}
    </div>
  );
}

type GalleryTileProps = {
  link: GalleryRef;
  byId: LibraryById;
  isPortrait: boolean;
  isPicked: boolean;
  onClick: (event: MouseEvent) => void;
  onTick: () => void;
  onOpen?: () => void;
};

// One picture: the app's card (`ImageTile`), the whole picture on the checker, what it is at its
// foot, *portrait* at the top right, the tick that adds it to the picked or takes it out, and its
// caption under it (its name when it has none). One whose file is gone wears the card's `missing`.
export function GalleryTile({ link, byId, isPortrait, isPicked, onClick, onTick, onOpen }: GalleryTileProps): JSX.Element {
  const name = link.caption || linkLabel(link, byId);
  const marks = <>
    {isPortrait && <span class="cat-gtile-mark top">{t("portrait")}</span>}
    <span class="cat-gtile-mark">{tw(roleOf(link))}</span>
  </>;
  return (
    <ImageTile item={{ id: link.id, label: name }} src={linkThumb(link, byId, 320)} selected={isPicked} badge={null} overlay={marks}
      className={"cat-gtile" + (link.ok === false ? " missing" : "")} onClick={onClick} onSelect={onTick} onOpen={onOpen}
      caption={<span class={"name cat-gtile-caption" + (link.caption ? "" : " hint")} title={name}>{name}</span>} />
  );
}

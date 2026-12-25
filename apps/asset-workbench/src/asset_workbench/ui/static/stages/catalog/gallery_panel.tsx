// The gallery's two ways to act (gallery.tsx): the panel beside the grid for the one picture picked
// (the picture large, its facts, its caption, what it is, and the ways on), and the selection bar
// for several (what they are, open them in assets, take them out).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { sizeText } from "../../lib/format.js";
import { gameNameAt } from "../../shared/game_names.js";
import { Facts } from "../../ui/facts.js";
import type { Fact } from "../../ui/facts.js";
import { TextField } from "../../ui/fields.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectionBar } from "../../shared/selection_bar.js";
import { Thumb } from "../../shared/thumb.js";
import { ROLE_WORDS } from "../../shared/character_refs.js";
import type { RefRole } from "../../shared/character_refs.js";
import { linkThumb } from "./portrait.js";
import type { LibraryById, LibraryEntry } from "./portrait.js";
import { assetsHref, roleOf } from "./gallery_model.js";
import type { GalleryRef, galleryWrites } from "./gallery_model.js";
import type { Character } from "./state.js";
import { t, tw } from "../../lib/i18n.js";

const CAPTION_MAX = 120;

const roleOptions = (): Segment[] => ROLE_WORDS.map(([role, word]) => [role, tw(word)]);

type GalleryWays = {
  character: Character;
  byId: LibraryById;
  writes: ReturnType<typeof galleryWrites>;
  onTakeOut: (ids: Set<string>) => void;
  onClear: () => void;
};

// Its size, what it is a link to, and where it came from.
function factsOf(link: GalleryRef, entry: LibraryEntry | undefined): Fact[] {
  const size = entry ? sizeText(entry.width, entry.height) : "";
  const from = link.kind === "frameset" ? gameNameAt(link.project) : entry?.project || (entry?.render_id ? t("a render") : t("kept in assets"));
  return [[t("size"), size || null, { mono: true }], [t("kind"), link.kind === "frameset" ? t("frame set") : t("picture in assets")],
    [t("where it came from"), from, { wide: true }]];
}

type CaptionFieldProps = { value: string; onSave: (caption: string) => void };

// The line under the picture, written when the field is left or Enter is pressed, if it changed.
function CaptionField({ value, onSave }: CaptionFieldProps): JSX.Element {
  const [typed, setTyped] = useState(value);
  const save = () => { if (typed.trim() !== value) onSave(typed.trim()); };
  return <TextField label={t("caption")} value={typed} maxLength={CAPTION_MAX} placeholder={t("a line under the picture")}
    onInput={(event) => setTyped(event.currentTarget.value)} onBlur={save} onEnter={save} />;
}

type GalleryPanelProps = GalleryWays & { link: GalleryRef; isPortrait: boolean };

export function GalleryPanel({ character, byId, writes, onTakeOut, link, isPortrait }: GalleryPanelProps): JSX.Element {
  const entry = link.kind === "library" ? byId.get(link.ref) : undefined;
  const src = linkThumb(link, byId, 560);
  return (
    <aside class="cat-gpanel" aria-label={t("the picked picture")}>
      <div class="cat-gpanel-pic">{src ? <Thumb className="pic" src={src} lazy={false} alt="" /> : <span class="hint">{t("missing")}</span>}</div>
      <Facts items={factsOf(link, entry)} />
      <CaptionField key={link.id + link.caption} value={link.caption} onSave={(caption) => writes.setCaption(link.id, caption)} />
      <div class="cat-gpanel-role stack gap-6"><span class="knob-label">{t("this picture is")}</span>
        <Segmented label={t("this picture is")} wide value={roleOf(link)} options={roleOptions()} onChange={(role: RefRole) => writes.setRole([link.id], role)} /></div>
      <p class="hint">{t("promotional and concept pictures are never sent to a render")}</p>
      <div class="cat-gpanel-ways">
        <button type="button" class="btn tonal small" disabled={isPortrait} onClick={() => writes.usePortrait(link)}>
          {isPortrait ? t("its portrait") : t("use as portrait")}</button>
        <a class="btn text small" href={assetsHref(character, [link])}>{t("open in assets →")}</a>
        <button type="button" class="btn text danger small" onClick={() => onTakeOut(new Set([link.id]))}>{t("take out of the gallery…")}</button>
      </div>
    </aside>
  );
}

type GalleryBulkProps = GalleryWays & { links: GalleryRef[] };

// The selection bar over the grid for several picked: they are …, open in assets, take out.
export function GalleryBulk({ character, writes, onTakeOut, onClear, links }: GalleryBulkProps): JSX.Element {
  const roles = new Set(links.map(roleOf));
  const ids = links.map((link) => link.id);
  return (
    <SelectionBar count={links.length} label={t("picked pictures")} onClear={onClear}>
        <span class="hint">{t("they are")}</span>
        <Segmented label={t("they are")} value={roles.size === 1 ? [...roles][0] : null} options={roleOptions()}
          onChange={(role: RefRole) => writes.setRole(ids, role)} />
        <a class="btn text small" href={assetsHref(character, links)}>{t("open in assets →")}</a>
        <span class="bulk-rule" aria-hidden="true"></span>
        <button type="button" class="btn text danger small" onClick={() => onTakeOut(new Set(ids))}>{t("take out…")}</button>
    </SelectionBar>
  );
}

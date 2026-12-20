// "Generate with character": above the prompts, one row that puts a catalog character to work. Its
// description goes in front of every prompt, and, for a pipeline that starts from a picture, its
// references become the source pictures (a picture chosen for a node by hand still wins). The choice
// is the project's and is remembered, so a batch of renders for one character is one pick.

import type { JSX } from "preact";
import { SelectBox } from "../ui/select.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { Chip } from "../ui/chip.js";
import { Thumb, libraryRef } from "../shared/thumb.js";
import { ImageTile } from "../shared/imagetile.js";
import { drawnFrom } from "../shared/character_refs.js";
import { useAnswer } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";

export type Character = Schema<"Character">;
export type CharacterUse = Schema<"CharacterUse">;
type Link = Character["references"][number];

// The characters of the catalog with what the bar needs of each; none while it is empty or unread.
export function useCharacters(): Character[] {
  const showBanner = useBanner();
  const [characters] = useAnswer(() => api.catalog.read().then((catalog) => catalog.characters), [],
    { initial: [], onError: (error) => showBanner.error(error) });
  return characters ?? [];
}

const NONE = "";

// A character's references that are pictures in assets, and still there; its promotional and
// concept art is never sent to a render.
const libraryLinks = (character: Character): Link[] =>
  drawnFrom(character.references).filter((link) => link.kind === "library" && link.ok !== false);

// A character just chosen starts with its description on and every reference chosen.
const firstUse = (character: Character): CharacterUse => ({
  id: character.id,
  references: libraryLinks(character).slice(0, 4).map((link) => link.ref),
  describe: !!(character.description || "").trim(),
});

type ReferencesLineProps = { links: Link[]; picked: Set<string>; takesPictures: boolean; onToggle: (ref: string) => void };

function ReferencesLine({ links, picked, takesPictures, onToggle }: ReferencesLineProps): JSX.Element {
  return <div class="char-line row gap-10">
    <span class="knob-label">{t("references")}</span>
    {links.length === 0
      ? <span class="hint">{t("this character has no pictures in assets; add some in the catalog")}</span>
      : links.map((link, i) => <ImageTile pick mini key={link.ref} className="char-ref" on={picked.has(link.ref)}
          label={t("reference {n}", { n: i + 1 })} thumb={<Thumb item={libraryRef(link.ref)} w={96} />} onClick={() => onToggle(link.ref)} />)}
    {links.length > 0 && !takesPictures && <span class="hint">{t("this pipeline starts from no picture, so only the description is used")}</span>}
  </div>;
}

type CharacterBarProps = {
  characters: Character[];
  value: CharacterUse | null;
  takesPictures: boolean;
  onChange: (value: CharacterUse | null) => void;
};

// `value` is `{id, references: [library ids], describe}` or null; `takesPictures` says whether the
// pipeline has a source picture to put a reference in.
export function CharacterBar({ characters, value, takesPictures, onChange }: CharacterBarProps): JSX.Element | null {
  if (characters.length === 0) return null;
  const character = value && characters.find((c) => c.id === value.id);
  const picked = new Set(value ? value.references : []);
  const handleChoose = (id: string) => {
    if (id === NONE) return onChange(null);
    const next = characters.find((c) => c.id === id);
    if (next) onChange(firstUse(next));
  };
  const handleToggle = (ref: string) => value &&
    onChange({ ...value, references: picked.has(ref) ? value.references.filter((r) => r !== ref) : [...value.references, ref] });
  const description = character ? (character.description || "").trim() : "";

  return <section class="char-bar" aria-label={t("generate with a character")}>
    <div class="char-line row gap-10">
      <span class="knob-label">{t("character")}</span>
      <div class="char-pick"><SelectBox label={t("character")} value={character ? character.id : NONE}
        onChange={(event) => handleChoose(event.currentTarget.value)}
        options={[[NONE, t("none")], ...characters.map((c): Choice => [c.id, c.name])]} /></div>
      {character && value && <Chip on={value.describe} disabled={!description}
        title={description || t("this character has no description")}
        onClick={() => onChange({ ...value, describe: !value.describe })}>{t("add description")}</Chip>}
      {character && value && value.describe && <span class="hint char-desc" title={character.description}>{character.description}</span>}
    </div>
    {character && <ReferencesLine links={libraryLinks(character)} picked={picked} takesPictures={takesPictures} onToggle={handleToggle} />}
  </section>;
}

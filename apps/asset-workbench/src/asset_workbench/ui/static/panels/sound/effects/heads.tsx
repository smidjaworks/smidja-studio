// The heads of the groups of sounds (one sound place canvas 2026-12-28): a character and who that is,
// the sounds outside one, or by action what is done, with *play* to hear one after another.

import type { JSX } from "preact";
import { t, tc } from "../../../lib/i18n.js";
import { Avatar } from "../../../shared/catalog_status.js";
import { IconAudio, IconMore, IconPlay, IconPlus } from "../../../ui/icons.js";
import { MenuButton } from "../../../ui/menus.js";
import { GroupHead } from "../group_head.js";
import { NOBODY, heardIn, isOwed, owedText } from "./model.js";
import type { EffectGroup } from "./model.js";

type FoldProps = { group: EffectGroup; isOpen: boolean; onFold: () => void };
const mark = <span class="av s line-glyph" aria-hidden="true"><IconAudio size="md" /></span>;

// What a head's ways do, for a group.
export type PersonWays = {
  onWrite: (groupId: string) => void;
  onCatalog: ((characterId: string) => void) | null;
  onMake: ((group: EffectGroup) => void) | null;
};

export function PersonHead({ group, isOpen, onFold, ways }: FoldProps & { ways: PersonWays }): JSX.Element {
  const { id, name, person, effects } = group;
  const owed = effects.filter(isOwed).length;
  const items: MenuItem[] = [
    { id: "make", label: t("make what it is owed"), disabled: !owed || !ways.onMake },
    ...(person && ways.onCatalog ? [{ id: "catalog", label: t("in the catalog →") }] : []),
  ];
  const pick = (way: string): void => (way === "make" ? ways.onMake?.(group) : ways.onCatalog?.(id));
  return (
    <GroupHead name={name} isOpen={isOpen} onFold={onFold} summary={owedText(effects)} mark={person ? <Avatar name={name} size="s" /> : mark}
      who={<><b>{name}</b><span class="hint dt-text">{person ? person.about : t("what the game calls by name")}</span></>}>
      <button type="button" class="btn text small" title={person ? t("a sound of its own") : t("a sound outside a character")} onClick={() => ways.onWrite(id)}><IconPlus size="sm" /> {tc("effects", "sound")}</button>
      <MenuButton label={t("more for {name}", { name })} icon={<IconMore size="md" />} items={items} onPick={pick} />
    </GroupHead>
  );
}

export function ActionHead({ group, isOpen, onFold, onPlay }: FoldProps & { onPlay: () => void }): JSX.Element {
  const { id, name, effects } = group;
  return (
    <GroupHead name={name} isOpen={isOpen} onFold={onFold} summary={owedText(effects)} mark={mark}
      who={<><b>{name}</b>{id === NOBODY && <span class="hint">{t("what the game calls by name")}</span>}</>}>
      {heardIn(effects).length > 0 && <button type="button" class="btn tonal small" title={t("hear its sounds in order")} onClick={onPlay}><IconPlay size="sm" /> {t("play")}</button>}
    </GroupHead>
  );
}

// The heads of the groups of lines (voices canvas 2026-12-27): *CastHead*, a character with its
// voice in words and to be heard, what its lines still need, and its ways; by dialog, the dialog's
// name with *play*. Only the chevron folds a group; the character's name opens its voice in the pane.

import type { ComponentChildren, JSX } from "preact";
import * as api from "../../../lib/api.js";
import { t, tc } from "../../../lib/i18n.js";
import { Avatar } from "../../../shared/catalog_status.js";
import { TrackLine } from "../../../shared/track_player.js";
import { IconButton } from "../../../ui/icon_button.js";
import { IconChevronDown, IconChevronRight, IconMic, IconMore, IconPlay, IconPlus, IconQuote } from "../../../ui/icons.js";
import { MenuButton } from "../../../ui/menus.js";
import type { CastWork } from "./live.js";
import { owedText, voiceWords } from "./model.js";
import type { CastGroup, DialogGroup, Line } from "./model.js";

type HeadProps = { name: string; isOpen: boolean; onFold: () => void; summary: string; mark: JSX.Element; who: ComponentChildren; children?: ComponentChildren};

function Head({ name, isOpen, onFold, summary, mark, who, children }: HeadProps): JSX.Element {
  return (
    <div class="cat-group-head cast-head">{mark}<span class="who grow">{who}</span>
      {children}<span class="sum">{summary}</span>
      <IconButton icon={isOpen ? IconChevronDown : IconChevronRight} label={isOpen ? t("fold {name}", { name }) : t("unfold {name}", { name })} aria-expanded={isOpen} onClick={onFold} /></div>
  );
}

// What a head's buttons do, for a character by its id.
export type CastWays = {
  onVoice: (characterId: string) => void;
  onCast: (characterId: string) => void;
  onWrite: (characterId: string) => void;
  onMany: (characterId: string) => void;
  onCatalog: ((characterId: string) => void) | null;
};

type CastHeadProps = { group: CastGroup; sample: string | null; isOpen: boolean; casting: CastWork | undefined; onFold: () => void; ways: CastWays };

export function CastHead({ group, sample, isOpen, casting, onFold, ways }: CastHeadProps): JSX.Element {
  const { character_id: id, name, voice } = group.cast;
  const said = casting ? <span class="hint">{casting.isWaiting ? t("its voices wait their turn") : t("its voices are being made…")}</span>
    : voice ? <span class="hint dt-text" title={voiceWords(voice)}>{voiceWords(voice)}</span> : <span class="st missing">{t("no voice")}</span>;
  const more: MenuItem[] = [
    { id: "voice", label: t("its voice") }, { id: "cast", label: voice ? t("change the voice…") : t("cast…") }, { id: "many", label: t("many lines at once…") },
    ...(ways.onCatalog ? [{ id: "catalog", label: t("in the catalog →") }] : []),
  ];
  const does: Record<string, ((characterId: string) => void) | null> = { voice: ways.onVoice, cast: ways.onCast, many: ways.onMany, catalog: ways.onCatalog };
  const pick = (way: string): void => does[way]?.(id);
  return (
    <Head name={name} isOpen={isOpen} onFold={onFold} summary={owedText(group.lines)} mark={<Avatar name={name} size="s" />}
      who={<><button type="button" class="cast-name" title={t("its voice")} onClick={() => ways.onVoice(id)}><b>{name}</b></button>{said}</>}>
      {sample && <TrackLine id={"voice:" + id} src={api.voices.takeUrl(sample)} label={name} />}
      <button type="button" class="btn text small" title={t("a line it says outside a dialog")} onClick={() => ways.onWrite(id)}><IconPlus size="sm" /> {tc("voices", "line")}</button>
      {!voice && <button type="button" class="btn tonal small" onClick={() => ways.onCast(id)}><IconMic size="sm" /> {t("cast…")}</button>}
      <MenuButton label={t("more for {name}", { name })} icon={<IconMore size="md" />} items={more} onPick={pick} />
    </Head>
  );
}

type DialogHeadProps = { group: DialogGroup; isOpen: boolean; onFold: () => void; onPlay: (lines: Line[]) => void; onScript: ((dialogId: string) => void) | null };

export function DialogHead({ group, isOpen, onFold, onPlay, onScript }: DialogHeadProps): JSX.Element {
  const { id, lines } = group;
  const name = id === null ? t("outside a dialog") : group.name;
  const Glyph = id === null ? IconMic : IconQuote;
  const canPlay = lines.some((line) => line.takes.some((take) => take.picked));
  return (
    <Head name={name} isOpen={isOpen} onFold={onFold} summary={owedText(lines)} mark={<span class="av s line-glyph" aria-hidden="true"><Glyph size="md" /></span>}
      who={<><b>{name}</b>{id === null && <span class="hint">{t("what the game calls by name")}</span>}</>}>
      <button type="button" class="btn tonal small" disabled={!canPlay} title={canPlay ? t("hear its lines in order") : t("no take is in use yet")} onClick={() => onPlay(lines)}><IconPlay size="sm" /> {t("play")}</button>
      {id !== null && onScript && <button type="button" class="btn text small" onClick={() => onScript(id)}>{t("in the script →")}</button>}
    </Head>
  );
}

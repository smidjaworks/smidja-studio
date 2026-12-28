// A game nobody speaks in yet, in the place of the lines: what to do first.

import type { JSX } from "preact";
import { t } from "../../../lib/i18n.js";
import { EmptyState } from "../../../ui/empty.js";
import { IconMic } from "../../../ui/icons.js";
import { MenuButton } from "../../../ui/menus.js";
import type { CastRow } from "./model.js";

type NobodyProps = { cast: CastRow[]; onCast: (characterId: string) => void; onStory: (() => void) | null; onCatalog: (() => void) | null };

export function NobodySpeaks({ cast, onCast, onStory, onCatalog }: NobodyProps): JSX.Element {
  const people = cast.map(({ character_id: id, name }) => ({ id, label: name }));
  const action = people.length
    ? <div class="row gap-8"><MenuButton label={t("cast a character")} caret look="btn filled" items={people} onPick={onCast} />
      {onStory && <button type="button" class="btn tonal" onClick={onStory}>{t("write a dialog →")}</button>}</div>
    : onCatalog && <button type="button" class="btn filled" onClick={onCatalog}>{t("make a character →")}</button>;
  return (
    <EmptyState icon={IconMic} title={t("nobody speaks yet")} action={action}>{people.length
      ? t("Give a character a voice, then its lines: those of the story's dialogs are here as soon as they are written, and what it says outside one (a cry, a greeting) is added here.")
      : t("A voice belongs to a character. Make one in the catalog first.")}</EmptyState>
  );
}

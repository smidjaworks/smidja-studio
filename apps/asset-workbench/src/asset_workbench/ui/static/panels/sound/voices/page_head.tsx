// The voices side's head: how many lines and who says them; what narrows the list (words, one
// character, by character or by dialog); the game export; a line added for somebody; and *record*, every line shown
// that is to record or stale.

import type { JSX } from "preact";
import { t, tn } from "../../../lib/i18n.js";
import { joined } from "../../../lib/format.js";
import { placeItem } from "../../../lib/route.js";
import { TextField } from "../../../ui/fields.js";
import { IconMic } from "../../../ui/icons.js";
import { MenuButton } from "../../../ui/menus.js";
import { PageHead } from "../../../ui/page_head.js";
import { SelectBox } from "../../../ui/select.js";
import { Segmented } from "../../../ui/toggles.js";
import { ExportButton } from "../export_button.js";
import { SideSwitch } from "../side_switch.js";
import { linesText, ofWho } from "./model.js";
import type { Grouping, Line, Place, Shown } from "./model.js";

type VoicesHeadProps = {
  place: Place | null;
  shown: Shown;
  // The lines *record* records: those shown that are owed a take.
  owed: Line[];
  by: Grouping;
  // Why nothing can be recorded now, or null.
  held: string | null;
  // Nothing waits to be picked, so recording is what comes next.
  isNext: boolean;
  onShown: (change: Partial<Shown>) => void;
  onBy: (by: Grouping) => void;
  onWrite: (characterId: string) => void;
  onRecord: () => void;
};

const EVERYBODY = "";

function countText(place: Place, who: string | null): string {
  const lines = ofWho(place.lines, who);
  const speakers = new Set(place.lines.map((line) => line.character_id)).size;
  if (who !== null) return joined(t("{n} of {count} lines", { n: lines.length, count: place.lines.length }), place.cast.find((cast) => cast.character_id === who)?.name);
  return joined(linesText(lines.length), tn(speakers, "{n} character", "{n} characters"));
}

function RecordButton({ owed, held, isNext, onRecord }: Pick<VoicesHeadProps, "owed" | "held" | "isNext" | "onRecord">): JSX.Element {
  return (
    <button type="button" class={"btn " + (isNext && owed.length ? "filled" : "tonal")} disabled={!owed.length || held !== null}
      title={held ?? t("every line shown that is to record or stale, 2 takes of each")} onClick={() => onRecord()}>
      <IconMic size="md" /> {owed.length ? tn(owed.length, "record {n} line", "record {n} lines") : t("record")}</button>
  );
}

export function VoicesHead(props: VoicesHeadProps): JSX.Element {
  const { place, shown, by, onShown, onBy, onWrite } = props;
  const people = (place?.cast ?? []).map((cast) => ({ value: cast.character_id, label: cast.name }));
  return (
    <PageHead title={t("sound")} place={placeItem("sound")} count={place && place.lines.length > 0 && countText(place, shown.who)} hint={t("who speaks in this game, and every line they say")}>
      <SideSwitch side="voices" count={place && place.lines.length} />
      <TextField bare type="search" className="select text fbar-search sound-search" label={t("find a line")} placeholder={t("find a line")} value={shown.text} onInput={(event) => onShown({ text: event.currentTarget.value })} />
      <SelectBox label={t("whose lines")} value={shown.who ?? EVERYBODY} options={[{ value: EVERYBODY, label: t("everybody") }, ...people]} onChange={(event) => onShown({ who: event.currentTarget.value || null })} />
      <Segmented<Grouping> label={t("group the lines")} value={by} onChange={onBy} options={[["character", t("by character")], ["dialog", t("by dialog")]]} />
      <span class="grow"></span>
      {!!place?.lines.length && <ExportButton />}
      <MenuButton label={t("+ line")} caret look="btn tonal" title={t("a line said outside a dialog")} disabled={!people.length}
        items={people.map(({ value, label }) => ({ id: value, label }))} onPick={onWrite} />
      <RecordButton {...props} />
    </PageHead>
  );
}

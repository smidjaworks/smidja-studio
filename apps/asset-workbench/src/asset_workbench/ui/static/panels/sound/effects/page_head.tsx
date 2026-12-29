// The effects side's head: the way back to the character that led here; how many sounds and whose;
// what narrows the list (words, one character, by character or by action); the game export; a sound added; and *make*,
// every sound shown that is to make or stale.

import type { JSX } from "preact";
import { joined } from "../../../lib/format.js";
import { t, tc, tn } from "../../../lib/i18n.js";
import { placeItem } from "../../../lib/route.js";
import { TextField } from "../../../ui/fields.js";
import { IconAudio } from "../../../ui/icons.js";
import { MenuButton } from "../../../ui/menus.js";
import { PageHead } from "../../../ui/page_head.js";
import { SelectBox } from "../../../ui/select.js";
import { Segmented } from "../../../ui/toggles.js";
import { ExportButton } from "../export_button.js";
import { SideSwitch } from "../side_switch.js";
import { NOBODY, soundsText } from "./model.js";
import type { Effect, Grouping, Person, Shown } from "./model.js";

type EffectsHeadProps = {
  effects: Effect[] | null;
  people: Person[];
  shown: Shown;
  // The sounds *make* makes: those shown that are to make or stale.
  owed: Effect[];
  by: Grouping;
  // Why nothing can be made now, or null.
  held: string | null;
  // Nothing waits to be picked, so making is what comes next.
  isNext: boolean;
  back: JSX.Element | null;
  onShown: (change: Partial<Shown>) => void;
  onBy: (by: Grouping) => void;
  onWrite: (groupId: string) => void;
  onMake: () => void;
};

const EVERYTHING = "";

function countText(effects: Effect[]): string {
  const people = new Set(effects.flatMap((effect) => effect.character_id ?? [])).size;
  return joined(soundsText(effects.length), people > 0 && tn(people, "{n} character", "{n} characters"));
}

function MakeButton({ owed, held, isNext, onMake }: Pick<EffectsHeadProps, "owed" | "held" | "isNext" | "onMake">): JSX.Element {
  return (
    <button type="button" class={"btn " + (isNext && owed.length ? "filled" : "tonal")} disabled={!owed.length || held !== null}
      title={held ?? t("every sound shown that is to make or stale, 3 takes of each")} onClick={() => onMake()}>
      <IconAudio size="md" /> {owed.length ? tn(owed.length, "make {n} sound", "make {n} sounds") : tc("effects", "make")}</button>
  );
}

export function EffectsHead(props: EffectsHeadProps): JSX.Element {
  const { effects, people, shown, by, back, onShown, onBy, onWrite } = props;
  const outside = t("outside a character");
  const whose = [{ value: EVERYTHING, label: t("everything") }, { value: NOBODY, label: outside }, ...people.map((person) => ({ value: person.character_id, label: person.name }))];
  const forWhom = [{ id: NOBODY, label: outside, desc: t("a door, rain, a coin, a click") }, ...people.map((person) => ({ id: person.character_id, label: person.name }))];
  return (
    <PageHead title={t("sound")} place={placeItem("sound")} back={back} count={!!effects?.length && countText(effects)} hint={t("what the game sounds like when nobody speaks")}>
      <SideSwitch side="effects" count={effects && effects.length} />
      <TextField bare type="search" className="select text fbar-search sound-search" label={t("find a sound")} placeholder={t("find a sound")} value={shown.text} onInput={(event) => onShown({ text: event.currentTarget.value })} />
      <SelectBox label={t("whose sounds")} value={shown.who ?? EVERYTHING} options={whose} onChange={(event) => onShown({ who: event.currentTarget.value || null })} />
      <Segmented<Grouping> label={t("group the sounds")} value={by} onChange={onBy} options={[["character", t("by character")], ["action", t("by action")]]} />
      <span class="grow"></span>
      {!!effects?.length && <ExportButton />}
      <MenuButton label={t("+ sound")} caret look="btn tonal" items={forWhom} onPick={onWrite} />
      <MakeButton {...props} />
    </PageHead>
  );
}

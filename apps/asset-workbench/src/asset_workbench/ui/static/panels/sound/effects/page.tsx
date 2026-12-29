// The effects side of the sound place (one sound place canvas 2026-12-28): what the open game sounds
// like when nobody speaks. The tiles count the sounds by state and narrow the list; the table has them
// by character or by action, what a character does that has none among them; the pane at its right has
// the sound picked, or the ones ticked. Making waits its turn on the render line.

import type { JSX } from "preact";
import { t } from "../../../lib/i18n.js";
import { useKeymap } from "../../../lib/keymap.js";
import { usePlaceStatus } from "../../../lib/place_status.js";
import { isPlace, placeHref } from "../../../lib/route.js";
import { CouldNotLoad, Loading, NoMatch } from "../../../ui/empty.js";
import { KeyHints } from "../../../ui/key_hints.js";
import { StatTiles } from "../../../ui/stat_tiles.js";
import { ListenBar } from "../listen_bar.js";
import type { ListenWords } from "../listen_bar.js";
import type { SideProps } from "../place.js";
import { WorkCard } from "../work_card.js";
import { useTicked } from "../writes.js";
import type { Ticked } from "../writes.js";
import { useGroups } from "./groups.js";
import type { PersonWays } from "./heads.js";
import { NOBODY, effectAt, effectsOf, heardIn, isOwed, ofWho, shownOf, soundsText, tilesOf, typedSound, withNamed } from "./model.js";
import type { Effect, Grouping, Person } from "./model.js";
import { EffectsNotices, NoEffects } from "./notices.js";
import { EffectsHead } from "./page_head.js";
import { useGiven, useOpened, useShown } from "./page_state.js";
import type { GivenState, Opened } from "./page_state.js";
import { EffectPane, EffectsPane, NoEffectPane } from "./pane.js";
import { EffectsBar, RemoveEffects } from "./selection.js";
import { EffectTable } from "./table.js";
import { useEffects } from "./use_effects.js";
import type { Effects } from "./use_effects.js";

// How many takes of each *make* asks for where none is chosen.
const TAKES = 3;
type EffectsSideProps = Omit<SideProps, "onOpenCharacter"> & { onOpenSounds: ((characterId: string) => void) | null };
type BodyProps = { all: Effect[]; people: Person[]; effects: Effects; opened: Opened; list: ReturnType<typeof useShown>; ways: PersonWays };

const listenWords = (): ListenWords => ({ nth: (n, count) => t("sound {n} of {count}", { n, count }), before: t("the sound before"), next: t("the next sound") });

// The ticked sounds from two up, or the one picked (the one ticked while nothing else is).
function Pane({ all, effects, opened, ways, ticked, given }: BodyProps & { ticked: Effect[]; given: GivenState }): JSX.Element {
  const named = opened.sound ?? ticked[0]?.id ?? null;
  const effect = effectAt(all, named);
  if (ticked.length > 1) return <EffectsPane ticked={ticked} effects={effects} given={given} />;
  return effect ? <EffectPane named={named ?? effect.id} effect={effect} effects={effects} onCatalog={ways.onCatalog} /> : <NoEffectPane />;
}

// The bar at the foot: what is heard, else what can be done to the ticked sounds.
function dockOf({ effects, opened }: BodyProps, ticked: Ticked<Effect>, given: GivenState): JSX.Element | undefined {
  const { hearing } = opened;
  if (hearing) return <ListenBar key={hearing.press} heard={hearing.heard} words={listenWords()} onClose={opened.stopHearing} onRow={opened.showSound} />;
  return ticked.rows.length ? <EffectsBar ticked={ticked.rows} effects={effects} given={given} onClear={ticked.clear} onRemove={opened.setRemoving} /> : undefined;
}

function Sounds(props: BodyProps): JSX.Element {
  const { all, people, effects, opened, list, ways } = props;
  const { shown, by, change } = list;
  const rows = shownOf(all, shown);
  const ticked = useTicked(rows);
  const given = useGiven();
  usePlaceStatus([soundsText(all.length), ticked.rows.length > 0 && t("{n} selected", { n: ticked.rows.length })]);
  useKeymap("sound", { clear: () => { if (!ticked.rows.length) return false; ticked.clear(); return true; } });
  const write = (group: string, text: string): Promise<boolean> => { const typed = typedSound(text); return typed ? effects.add(group === NOBODY ? null : group, typed) : Promise.resolve(false); };
  const groups = useGroups({ people, effects: rows, by, writingFor: opened.writing, ways, onPlay: (heard) => opened.hear(heardIn(heard)) });
  return (
    <>
      <StatTiles label={t("show the sounds that are")} tiles={tilesOf(ofWho(all, shown.who))} value={shown.state} onChange={(state) => change({ state })} />
      <EffectsNotices effects={effects} />
      {effects.making && <WorkCard entry={effects.making} />}
      <div class="jobs-split">
        {groups.length
          ? <EffectTable groups={groups} isNamed={by === "action"} work={effects.work} picked={effectAt(all, opened.sound)?.id ?? null} selected={ticked.ids} onPick={opened.showSound} onSelect={ticked.toggle}
            onMake={ways.onMake && ((effect) => { void effects.make([effect], TAKES); })} onWrite={write} onLeave={() => opened.setWriting(null)} />
          : <NoMatch title={t("no sound matches")} clear={t("show every sound")} onClear={() => change({ text: "", who: null, state: null })}>{t("The search and the filters above hide every sound.")}</NoMatch>}
        <Pane {...props} ticked={ticked.rows} given={given} />
      </div>
      <KeyHints scope="sound" dock={dockOf(props, ticked, given)} />
      {opened.removing && <RemoveEffects removing={opened.removing} effects={effects} onDone={ticked.clear} onClose={() => opened.setRemoving(null)} />}
    </>
  );
}

// Back to the character whose sounds in the catalog led here.
function BackTo({ person, onOpen }: { person: Person; onOpen: (characterId: string) => void }): JSX.Element {
  return <button type="button" class="btn text small" title={t("back to its sounds in the catalog")} onClick={() => onOpen(person.character_id)}>← {person.name}</button>;
}

const heldBy = ({ down, unready }: Effects): string | null => (down ? t("the voice server is not reachable") : unready ? t("the voice server cannot make sounds yet") : null);

export function EffectsSide({ version, onChanged, onOpenSounds }: EffectsSideProps): JSX.Element {
  const effects = useEffects(version, onChanged);
  const [answer, , reload] = effects.asked;
  const list = useShown();
  const opened = useOpened();
  const people = answer?.characters ?? [];
  const all = answer ? withNamed(effectsOf(answer), people, opened.sound) : [];
  const from = people.find((person) => person.character_id === opened.from);
  // A sound is written under whom it is for, so the list is by character meanwhile.
  const by = opened.writing === null ? list.by : "character";
  const setBy = (next: Grouping): void => { opened.setWriting(null); list.setBy(next); };
  const held = heldBy(effects);
  const make = (due: Effect[]): void => { void effects.make(due, TAKES); };
  const owedIn = (some: Effect[]): Effect[] => some.filter((effect) => isOwed(effect) && !effects.work.has(effect.id));
  const ways: PersonWays = { onWrite: opened.setWriting, onCatalog: onOpenSounds, onMake: held ? null : (group) => make(owedIn(group.effects)) };
  const shown = shownOf(all, list.shown);
  const owed = owedIn(shown);
  return (
    <div class="stage sound-page">
      <EffectsHead effects={answer && all} people={people} shown={list.shown} owed={owed} by={by} held={held} isNext={!shown.some((effect) => effect.state === "to_pick")}
        back={from && onOpenSounds ? <BackTo person={from} onOpen={onOpenSounds} /> : null} onShown={list.change} onBy={setBy} onWrite={opened.setWriting} onMake={() => make(owed)} />
      <div class="stage-body sound-body">
        {answer === null
          ? effects.asked.error ? <CouldNotLoad title={t("the sounds could not be read")} error={effects.asked.error} onRetry={reload} /> : <Loading />
          : all.length || opened.writing !== null
            ? <Sounds all={all} people={people} effects={effects} opened={opened} list={{ ...list, by }} ways={ways} />
            : <><EffectsNotices effects={effects} /><NoEffects onAdd={() => opened.setWriting(NOBODY)} onCatalog={isPlace("catalog") ? () => { location.hash = placeHref("catalog"); } : null} /></>}
      </div>
    </div>
  );
}

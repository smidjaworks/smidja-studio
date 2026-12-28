// The voices side of the sound place (voices canvas 2026-12-27, option A): who speaks in the open game, and every
// line they say, whether a dialog has it or the game calls it by name. The tiles count the lines by
// state and narrow the list; the table has them by character or by dialog; the pane at its right has
// the line picked, the lines ticked or a character's voice. Recording waits its turn on the render
// line; a take is made there and picked here.

import type { JSX } from "preact";
import { t, w } from "../../../lib/i18n.js";
import { defineKeys, useKeymap } from "../../../lib/keymap.js";
import { usePlaceStatus } from "../../../lib/place_status.js";
import { isPlace, placeHref } from "../../../lib/route.js";
import { CouldNotLoad, Loading, NoMatch } from "../../../ui/empty.js";
import { KeyHints } from "../../../ui/key_hints.js";
import { StatTiles } from "../../../ui/stat_tiles.js";
import { CastDialog } from "./cast_dialog.js";
import { useGroups } from "./groups.js";
import type { CastWays } from "./heads.js";
import { LinePane, LinesPane, NoLinePane } from "./line_pane.js";
import { ListenBar, heardIn } from "./listen_bar.js";
import { ManyLinesDialog } from "./many_lines.js";
import { isNamed, isOwed, linesText, ofWho, shownOf, tilesOf, typedLine } from "./model.js";
import type { Grouping, Line, Place } from "./model.js";
import { FailedNotice, NobodySpeaks, ServerNotice } from "./notices.js";
import { VoicesHead } from "./page_head.js";
import { useOpened, useShown, useTicked } from "./page_state.js";
import type { Opened } from "./page_state.js";
import { RecordingCard } from "./recording_card.js";
import { LinesBar, RemoveLines } from "./selection.js";
import { LineTable } from "./table.js";
import { useVoices } from "./use_voices.js";
import type { Voices } from "./use_voices.js";
import { VoicePane } from "./voice_pane.js";

defineKeys("sound", { clear: { keys: ["escape"], label: w("deselect"), fixed: true } });

const go = (place: string, params?: Record<string, string>): void => { location.hash = placeHref(place, params); };
const toScript = (): ((dialogId: string) => void) | null => (isPlace("story") ? (dialog) => go("story", { dialog }) : null);

type VoicesPlaceProps = { version: number; onChanged: () => void; onOpenCharacter: ((characterId: string) => void) | null };
type BodyProps = { place: Place; voices: Voices; opened: Opened; list: ReturnType<typeof useShown>; ways: CastWays };

const nameIn = (place: Place) => (id: string): string => place.cast.find((cast) => cast.character_id === id)?.name ?? "";

// What the pane at the right has: the ticked lines from two up, a voice, or the line picked (the one
// ticked while nothing else is).
function Pane({ place, voices, opened, ways, ticked }: BodyProps & { ticked: Line[] }): JSX.Element {
  const line = place.lines.find((each) => each.id === (opened.line ?? ticked[0]?.id));
  const cast = place.cast.find((each) => each.character_id === opened.voice);
  if (ticked.length > 1) return <LinesPane lines={ticked} voices={voices} />;
  if (cast) return <VoicePane cast={cast} place={place} voices={voices} ways={ways} />;
  if (!line) return <NoLinePane />;
  return <LinePane line={line} name={nameIn(place)(line.character_id)} voices={voices} onScript={toScript()} onLanguage={() => opened.setCasting({ who: line.character_id, inLanguage: true })} />;
}

function Notices({ voices }: { voices: Voices }): JSX.Element | null {
  const { down, work } = voices;
  return down ? <ServerNotice check={down} /> : work.failed && <FailedNotice entry={work.failed} />;
}

function Lines(props: BodyProps): JSX.Element {
  const { place, voices, opened, list, ways } = props;
  const { shown, by, change } = list;
  const lines = shownOf(place.lines, shown);
  const ticked = useTicked(lines);
  usePlaceStatus([linesText(place.lines.length), ticked.lines.length > 0 && t("{n} selected", { n: ticked.lines.length })]);
  useKeymap("sound", { clear: () => { if (!ticked.lines.length) return false; ticked.clear(); return true; } });
  const write = (who: string, text: string): Promise<boolean> => { const typed = typedLine(text); return typed ? voices.add(who, [typed]) : Promise.resolve(false); };
  const groups = useGroups({ place, lines, shown, by, work: voices.work, ways, voiceOf: opened.voice, writingFor: opened.writing, onPlay: opened.hear, onScript: toScript() });
  const { hearing } = opened;
  const heard = heardIn(hearing?.lines ?? []);
  const dock = heard.length ? <ListenBar key={hearing?.press} heard={heard} nameOf={nameIn(place)} onClose={opened.stopHearing} onLine={opened.showLine} />
    : ticked.lines.length > 0 && <LinesBar lines={ticked.lines} voices={voices} onClear={ticked.clear} onRemove={opened.setRemoving} />;
  return (
    <>
      <StatTiles label={t("show the lines that are")} tiles={tilesOf(ofWho(place.lines, shown.who))} value={shown.state} onChange={(state) => change({ state })} />
      <Notices voices={voices} />
      {voices.work.recording && <RecordingCard entry={voices.work.recording} />}
      <div class="jobs-split">
        {groups.length
          ? <LineTable groups={groups} nameOf={by === "dialog" ? nameIn(place) : null} work={voices.work.lines} picked={opened.line} selected={ticked.ids} onPick={opened.showLine} onSelect={ticked.toggle}
            onRecord={voices.down ? null : (id) => { void voices.record({ lines: [id], takes: 2 }); }} onWrite={write} onLeave={() => opened.setWriting(null)} />
          : <NoMatch title={t("no line matches")} clear={t("show every line")} onClear={() => change({ text: "", who: null, state: null })}>{t("The search and the filters above hide every line.")}</NoMatch>}
        <Pane {...props} ticked={ticked.lines} />
      </div>
      <KeyHints scope="sound" dock={dock || undefined} />
      {opened.removing && <RemoveLines lines={opened.removing} voices={voices} onDone={ticked.clear} onClose={() => opened.setRemoving(null)} />}
    </>
  );
}

function Dialogs({ place, voices, opened }: Pick<BodyProps, "place" | "voices" | "opened">): JSX.Element {
  const { casting, many } = opened;
  const cast = place.cast.find((each) => each.character_id === casting?.who);
  const taken = new Set(place.lines.filter((line) => line.character_id === many && isNamed(line)).map((line) => line.name.toLowerCase()));
  return (
    <>
      {cast && <CastDialog cast={cast} place={place} voices={voices} inLanguage={casting?.inLanguage} onClose={() => opened.setCasting(null)} />}
      {many !== null && <ManyLinesDialog name={nameIn(place)(many)} taken={taken} onClose={() => opened.setMany(null)} onAdd={(lines) => voices.add(many, lines)} />}
    </>
  );
}

// Nobody speaks and nothing was started: no voice, no line, and none being made, picked from or written.
const isQuiet = (place: Place, opened: Opened, { work }: Voices): boolean => !place.lines.length && !place.voices.length && opened.writing === null
  && opened.voice === null && !work.casting.size && !place.cast.some((cast) => cast.voice);

export function VoicesPlace({ version, onChanged, onOpenCharacter }: VoicesPlaceProps): JSX.Element {
  const voices = useVoices(version, onChanged);
  const [place, , reload] = voices.asked;
  const list = useShown();
  const opened = useOpened();
  const cast = (who: string): void => opened.setCasting({ who, inLanguage: false });
  // A line is written under who says it, so the list is by character meanwhile.
  const by = opened.writing === null ? list.by : "character";
  const setBy = (next: Grouping): void => { opened.setWriting(null); list.setBy(next); };
  const ways: CastWays = { onVoice: opened.showVoice, onCast: cast, onWrite: opened.setWriting, onMany: opened.setMany, onCatalog: onOpenCharacter };
  const lines = place ? shownOf(place.lines, list.shown) : [];
  // To record or stale, and not in line already.
  const owed = lines.filter((line) => isOwed(line) && !voices.work.lines.has(line.id));
  const held = voices.down ? t("the voice server is not reachable") : null;
  return (
    <div class="stage sound-page">
      <VoicesHead place={place} shown={list.shown} owed={owed} by={by} held={held} isNext={!lines.some((line) => line.state === "to_pick")} onShown={list.change} onBy={setBy} onWrite={opened.setWriting}
        onRecord={() => { void voices.record({ lines: owed.map((line) => line.id), takes: 2 }); }} />
      <div class="stage-body sound-body">
        {place === null
          ? voices.asked.error ? <CouldNotLoad title={t("the voices could not be read")} error={voices.asked.error} onRetry={reload} /> : <Loading />
          : isQuiet(place, opened, voices)
            ? <><Notices voices={voices} /><NobodySpeaks cast={place.cast} onCast={cast} onStory={isPlace("story") ? () => go("story") : null} onCatalog={isPlace("catalog") ? () => go("catalog") : null} /></>
            : <Lines place={place} voices={voices} opened={opened} list={{ ...list, by }} ways={ways} />}
      </div>
      {place && <Dialogs place={place} voices={voices} opened={opened} />}
    </div>
  );
}

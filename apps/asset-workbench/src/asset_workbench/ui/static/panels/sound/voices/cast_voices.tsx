// The voices to choose from in the casting dialog: *VoiceTile*, one voice, heard and picked; the
// one the character has, to keep; those being made; and the built-in speakers as a table, each
// saying a line the first time it is asked for.

import type { ComponentChildren, JSX } from "preact";
import * as api from "../../../lib/api.js";
import { dayText } from "../../../lib/format.js";
import { t, tn, tw } from "../../../lib/i18n.js";
import { placeHref } from "../../../lib/route.js";
import { TrackLine } from "../../../shared/track_player.js";
import { DataTable, oneGroup } from "../../../ui/data_table.js";
import type { Column } from "../../../ui/data_table.js";
import { IconCheck, IconPlay, IconRing, IconStop } from "../../../ui/icons.js";
import { speakerTake } from "./cast_model.js";
import type { Candidate, Language, Picked } from "./cast_model.js";
import type { CastWork } from "./live.js";
import { languageWord, sampleOf, speakerName } from "./model.js";
import type { CastRow, Place, Speaker } from "./model.js";

type PickProps = { name: string; words: string; isPicked: boolean; onPick: () => void };

// Picks one; it stays where it is once picked, so the keyboard does too.
function PickButton({ name, words, isPicked, onPick }: PickProps): JSX.Element {
  return (
    <button type="button" class={"btn small " + (isPicked ? "text pick-on" : "tonal")} aria-pressed={isPicked} aria-label={t("pick {name}", { name })} onClick={onPick}>
      {isPicked ? <><IconCheck size="sm" /> {t("picked")}</> : words}</button>
  );
}

type VoiceTileProps = { name: string; hint?: string; take: string; pick: string; isPicked: boolean; onPick: () => void };

export function VoiceTile({ name, hint = "", take, pick, isPicked, onPick }: VoiceTileProps): JSX.Element {
  return (
    <div class={"voice-tile stack gap-10" + (isPicked ? " picked" : "")}>
      <div class="voice-tile-top"><b>{name}</b><span class="hint grow one-line" title={hint || undefined}>{hint}</span>
        <PickButton name={name} words={pick} isPicked={isPicked} onPick={onPick} /></div>
      <TrackLine id={"cast:" + take} src={api.voices.takeUrl(take)} label={name} grow />
    </div>
  );
}

// A column's head: what is under it, and at its right what is picked.
export function ColumnHead({ title, children }: { title: string; children?: ComponentChildren }): JSX.Element {
  return <div class="rot-col-head"><h4>{title}</h4><span class="grow"></span><span class="hint">{children}</span></div>;
}

// The voice it has, to compare with and to keep.
export function VoiceNow({ cast, place, isKept, onKeep }: { cast: CastRow; place: Place; isKept: boolean; onKeep: () => void }): JSX.Element | null {
  const sample = sampleOf(place, cast);
  if (!cast.voice || !sample) return null;
  return <VoiceTile name={t("the voice now")} hint={t("since {day}", { day: dayText(cast.voice.since) })} take={sample} pick={t("keep this")} isPicked={isKept} onPick={onKeep} />;
}

// The voices being made, or waiting for the render line to come to them, with a stop.
export function MakingTile({ job, onStop }: { job: CastWork; onStop: (id: string) => void }): JSX.Element {
  const { id, isWaiting, left, speaker } = job;
  // With none left to make, the job is still hearing what it made.
  const making = left > 0 ? tn(left, "{n} voice is being made", "{n} voices are being made") : t("checking the voices made…");
  const said = speaker ? t("{name} is saying it", { name: speakerName(speaker) }) : making;
  const waits = speaker ? t("{name} waits its turn", { name: speakerName(speaker) }) : tn(left, "{n} voice waits its turn", "{n} voices wait their turn");
  return (
    <div class="voice-tile"><div class="voice-tile-top"><IconRing spin={!isWaiting} size="md" /><span class="hint grow">{isWaiting ? waits : said}</span>
      <button type="button" class="btn tonal small" title={t("the voices made so far stay")} onClick={() => onStop(id)}><IconStop size="sm" /> {t("stop")}</button>
      <button type="button" class="btn text small" onClick={() => { location.hash = placeHref("jobs", { job: id }); }}>{t("jobs →")}</button></div></div>
  );
}

type VoiceTilesProps = { candidates: Candidate[]; picked: Picked | null; description: string; onPick: (take: string) => void };

export function VoiceTiles({ candidates, picked, description, onPick }: VoiceTilesProps): JSX.Element {
  const isPicked = (id: string): boolean => !!picked && "take" in picked && picked.take === id;
  const found = candidates.find(({ take }) => isPicked(take.id));
  return (
    <>
      <ColumnHead title={candidates.length ? tn(candidates.length, "{n} voice to choose from", "{n} voices to choose from") : t("the voices to choose from")}>{found && t("voice {n} picked", { n: found.n })}</ColumnHead>
      {candidates.map(({ take, n }) => <VoiceTile key={take.id} name={t("voice {n}", { n })} hint={take.description === description.trim() ? "" : take.description} take={take.id} pick={t("pick this")} isPicked={isPicked(take.id)} onPick={() => onPick(take.id)} />)}
      <span class="hint">{candidates.length ? t("none of them right? Change the words and make more, these stay.") : t("The voices you make are heard here, and you pick one. They are made on this computer.")}</span>
    </>
  );
}

type SpeakersProps = {
  cast: CastRow;
  place: Place;
  // What they are asked to say, and in which language.
  asked: { language: Language; words: string };
  picked: Picked | null;
  // The speaker it has now, and the job of one saying its line.
  now: string | null;
  job: CastWork | null;
  isHeld: boolean;
  onPick: (speaker: string) => void;
  onHear: (speaker: string) => void;
};

const AT_HOME = ["english", "japanese", "chinese", "korean"];
const byHome = (one: Speaker, other: Speaker): number => AT_HOME.indexOf(one.language) - AT_HOME.indexOf(other.language);

export function SpeakersTable({ cast, place, asked, picked, now, job, isHeld, onPick, onHear }: SpeakersProps): JSX.Element {
  const speakers = [...place.speakers].sort(byHome);
  const chosen = !picked ? now : "speaker" in picked ? picked.speaker : null;
  const hear = ({ id }: Speaker): JSX.Element => {
    const name = speakerName(id);
    const take = speakerTake(place, cast, id, asked);
    if (job?.speaker === id) return <span class="hint"><IconRing spin={!job.isWaiting} size="sm" /> {job.isWaiting ? t("waits its turn") : t("saying it…")}</span>;
    if (take) return <TrackLine key={take.id} id={"cast:" + take.id} src={api.voices.takeUrl(take.id)} label={name} />;
    return <button type="button" class="btn text small" disabled={isHeld} aria-label={t("hear {name}", { name })} onClick={() => onHear(id)}><IconPlay size="sm" /> {t("hear it")}</button>;
  };
  const columns: Column<Speaker>[] = [
    { id: "speaker", label: t("speaker"), width: "110px", cell: ({ id }) => <b>{speakerName(id)}</b> },
    { id: "sounds", label: t("sounds like"), cell: ({ sounds }) => <span class="hint">{tw(sounds)}</span> },
    { id: "home", label: t("at home in"), width: "100px", cell: ({ language }) => <span class="hint">{languageWord(language)}</span> },
    { id: "hear", label: t("hear it"), width: "186px", cell: hear },
    { id: "pick", label: "", name: t("pick"), width: "92px", cell: ({ id }) =>
      <PickButton name={speakerName(id)} words={id === now ? t("keep this") : t("pick this")} isPicked={id === chosen} onPick={() => onPick(id)} /> },
  ];
  return (
    <>
      <ColumnHead title={tn(speakers.length, "{n} speaker", "{n} speakers")}>{chosen && t("{name} picked", { name: speakerName(chosen) })}</ColumnHead>
      <DataTable<Speaker> label={t("built-in speakers")} className="line-table" columns={columns} groups={oneGroup(speakers)} keyOf={({ id }) => id} atOf={(row) => speakers.indexOf(row)}
        onRowClick={(_event, { id }) => onPick(id)} rowClass={({ id }) => (id === chosen ? "picked" : "")} />
    </>
  );
}

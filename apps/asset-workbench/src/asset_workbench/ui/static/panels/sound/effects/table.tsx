// The effects side's table (one sound place canvas 2026-12-28), drawn as the voices': every sound one
// row of a `DataTable` (*EffectRow*), by character or by action. A row's columns: its state (or where
// it is on the render line), its name over how long it is, what is heard, what the game plays.

import type { JSX } from "preact";
import { useScrolledTo } from "../../../lib/hooks.js";
import { joined } from "../../../lib/format.js";
import { t, tc, tn } from "../../../lib/i18n.js";
import { Avatar } from "../../../shared/catalog_status.js";
import { TrackLine } from "../../../shared/track_player.js";
import { DataTable } from "../../../ui/data_table.js";
import type { Column, TableGroup } from "../../../ui/data_table.js";
import { IconButton } from "../../../ui/icon_button.js";
import { IconAudio, IconRing } from "../../../ui/icons.js";
import { NewRow } from "../new_row.js";
import type { NewRowWords } from "../new_row.js";
import type { RowWork } from "../work.js";
import { isOfFiles, lacksOf, lengthText, lookOf, playedOf, whyOf } from "./model.js";
import type { Effect } from "./model.js";

// A sound, or the row a new one is typed in, under whom it is for.
export type Row = { id: string; effect: Effect | null; group: string };
export const rowOf = (effect: Effect): Row => ({ id: effect.id, effect, group: "" });
export const newRow = (group: string): Row => ({ id: "new:" + group, effect: null, group });

export type EffectTableProps = {
  groups: TableGroup<Row>[];
  // By action a row says whose it is.
  isNamed: boolean;
  work: ReadonlyMap<string, RowWork>;
  picked: string | null;
  selected: ReadonlySet<string>;
  onPick: (id: string) => void;
  onSelect: (id: string) => void;
  onMake: ((effect: Effect) => void) | null;
  onWrite: (group: string, text: string) => Promise<boolean>;
  onLeave: () => void;
};

export function EffectStateCell({ effect, work }: { effect: Effect; work: RowWork | undefined }): JSX.Element {
  if (work) return <span class={"st " + (work.isGoing ? "wip" : "planned")}>{work.isGoing ? tc("effects", "making") : t("in line")}</span>;
  const look = lookOf(effect.state);
  return <span class={"st " + look.row} title={whyOf(effect) || undefined}>{look.words()}</span>;
}

function NameCell({ effect, isNamed }: { effect: Effect; isNamed: boolean }): JSX.Element {
  const isSomebodys = isNamed && !!effect.who;
  const said = <div class="line-said stack gap-2"><span class="dt-text">{effect.name}</span><span class="hint dt-text">{isSomebodys ? effect.who : lengthText(effect)}</span></div>;
  return isSomebodys ? <div class="line-who"><Avatar name={effect.who} size="s" />{said}</div> : said;
}

function HeardCell({ effect }: { effect: Effect }): JSX.Element {
  if (effect.description) return <span class="dt-text effect-heard" title={effect.description}>{effect.description}</span>;
  return <span class="hint">{effect.tracks.length ? t("chosen from files") : t("nothing written yet")}</span>;
}

function TakeCell({ effect, work }: { effect: Effect; work: RowWork | undefined }): JSX.Element {
  if (work) return <span class="hint">{work.isGoing ? <><IconRing spin size="sm" /> {t("take {n} of {count}", { n: work.take, count: work.takes })}</> : t("waits its turn")}</span>;
  const played = playedOf(effect);
  if (played.length) {
    return <span class="line-take"><TrackLine key={played[0].src} id={"effect:" + effect.id} src={played[0].src} label={effect.name} loops={played[0].loops} />
      {played.length > 1 && <span class="hint" title={t("the game varies between {n}", { n: played.length })}>+{played.length - 1}</span>}</span>;
  }
  const live = effect.takes.filter((take) => !take.dropped).length;
  return <span class="hint">{live ? tn(live, "{n} take to hear", "{n} takes to hear") : t("no take yet")}</span>;
}

function columnsOf({ isNamed, work }: EffectTableProps): Column<Row>[] {
  const cell = (draw: (effect: Effect) => JSX.Element) => ({ effect }: Row) => effect && draw(effect);
  const workOf = (effect: Effect): RowWork | undefined => work.get(effect.id);
  return [
    { id: "state", label: t("state"), width: "98px", cell: cell((effect) => <EffectStateCell effect={effect} work={workOf(effect)} />) },
    { id: "sound", label: tc("effects", "sound"), width: "170px", cell: cell((effect) => <NameCell effect={effect} isNamed={isNamed} />) },
    { id: "heard", label: t("what is heard"), cell: cell((effect) => <HeardCell effect={effect} />) },
    { id: "take", label: tc("voices", "take"), width: "186px", cell: cell((effect) => <TakeCell effect={effect} work={workOf(effect)} />) },
  ];
}

const newSoundWords = (): NewRowWords => ({
  label: t("a new sound"), placeholder: t("cart_wheel (2 s): A wooden cart wheel rolls over wet cobbles, creaking once."),
  hint: t("the name the game calls it, (how long), a colon, what is heard"), lacks: lacksOf,
});

export function EffectTable(props: EffectTableProps): JSX.Element {
  const { groups, work, picked, selected, onPick, onSelect, onMake, onWrite, onLeave } = props;
  const box = useScrolledTo(".dt-row.picked", picked);
  const order = groups.flatMap((group) => group.rows.map((row) => row.id));
  const make = (effect: Effect): JSX.Element =>
    <IconButton icon={IconAudio} label={effect.sound_id ? tc("effects", "make") : t("make it from the words it starts with")} disabled={!onMake || work.has(effect.id) || isOfFiles(effect)} onClick={() => onMake?.(effect)} />;
  return (
    <DataTable<Row> label={tc("effects", "sounds")} className="line-table" columns={columnsOf(props)} groups={groups} boxRef={box}
      keyOf={(row) => row.id} atOf={(row) => order.indexOf(row.id)} cursor={picked ? order.indexOf(picked) : null}
      isSelected={(row) => selected.has(row.id)} onRowClick={(_event, row) => onPick(row.id)} rowClass={(row) => (row.id === picked ? "picked" : "")}
      check={{ label: (row) => t("select {name}", { name: joined(row.effect?.who, row.effect?.name) }), onCheck: (row) => onSelect(row.id) }}
      actionsLabel={t("what you can do")} actions={({ effect }) => effect && make(effect)}
      replace={(row) => (row.effect ? null : <NewRow span={6} words={newSoundWords()} onWrite={(text) => onWrite(row.group, text)} onLeave={onLeave} />)} />
  );
}

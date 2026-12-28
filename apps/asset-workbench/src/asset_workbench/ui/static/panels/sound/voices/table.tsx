// The voices side's table (voices canvas 2026-12-27): every line one row of a `DataTable`
// (*LineRow*), by character or by dialog. A row's columns: its state (or where it is on the render
// line), its words over where they are said, how it is said, its take in use; its mic and ⋯ at its
// end. A click picks the line for the pane, a tick selects it for the bar.

import type { JSX } from "preact";
import * as api from "../../../lib/api.js";
import { useScrolledTo } from "../../../lib/hooks.js";
import { t, tc, tn, tx } from "../../../lib/i18n.js";
import { TrackLine } from "../../../shared/track_player.js";
import { Avatar } from "../../../shared/catalog_status.js";
import { DataTable } from "../../../ui/data_table.js";
import type { Column, TableGroup } from "../../../ui/data_table.js";
import { IconButton } from "../../../ui/icon_button.js";
import { IconMic, IconRing } from "../../../ui/icons.js";
import { NewRow } from "../new_row.js";
import type { NewRowWords } from "../new_row.js";
import type { RowWork } from "../work.js";
import { isNamed, lookOf, typedLine, whyOf } from "./model.js";
import type { Line } from "./model.js";

// A line, or the row a new one is typed in, under the character it is for.
export type Row = { id: string; line: Line | null; character_id: string };
export const rowOfLine = (line: Line): Row => ({ id: line.id, line, character_id: line.character_id });
export const newRow = (characterId: string): Row => ({ id: "new:" + characterId, line: null, character_id: characterId });

export type LineTableProps = {
  groups: TableGroup<Row>[];
  nameOf: ((characterId: string) => string) | null;
  work: ReadonlyMap<string, RowWork>;
  picked: string | null;
  selected: ReadonlySet<string>;
  onPick: (id: string) => void;
  onSelect: (id: string) => void;
  onRecord: ((id: string) => void) | null;
  onWrite: (characterId: string, text: string) => Promise<boolean>;
  onLeave: () => void;
};

export function LineStateCell({ line, work }: { line: Line; work: RowWork | undefined }): JSX.Element {
  if (work) return <span class={"st " + (work.isGoing ? "wip" : "planned")}>{work.isGoing ? t("recording") : t("in line")}</span>;
  const look = lookOf(line.state);
  return <span class={"st " + look.row} title={whyOf(line) || undefined}>{look.words()}</span>;
}

// Its words, and under them where they are said, or by dialog who says them.
function SaidCell({ line, name }: { line: Line; name: string | null }): JSX.Element {
  const where = name ?? (isNamed(line) ? tx("called {name}", { name: <span class="mono">{line.name}</span> }) : line.dialog);
  const said = <div class="line-said stack gap-2"><span class="dt-text">{line.words}</span><span class="hint dt-text">{where}{name && isNamed(line) && <> · <span class="mono">{line.name}</span></>}</span></div>;
  return name ? <div class="line-who"><Avatar name={name} size="s" />{said}</div> : said;
}

function HowCell({ line }: { line: Line }): JSX.Element {
  if (!line.emotion && !line.intent) return <span class="hint">{t("as the voice is")}</span>;
  return <div class="line-how stack gap-4">{line.emotion && <span class="chip">{line.emotion}</span>}{line.intent && <span class="hint dt-text" title={line.intent}>{line.intent}</span>}</div>;
}

function TakeCell({ line, work }: { line: Line; work: RowWork | undefined }): JSX.Element {
  if (work) {
    return <span class="hint">{work.isGoing ? <><IconRing spin size="sm" /> {t("take {n} of {count}", { n: work.take, count: work.takes })}</> : t("waits its turn")}</span>;
  }
  const used = line.takes.filter((take) => take.picked && !take.dropped);
  if (used.length) {
    return <span class="line-take"><TrackLine id={"line:" + line.id} src={api.voices.takeUrl(used[0].id)} label={line.words} />
      {used.length > 1 && <span class="hint" title={tn(used.length, "{n} take in use", "{n} takes in use")}>+{used.length - 1}</span>}</span>;
  }
  const live = line.takes.filter((take) => !take.dropped).length;
  if (line.state === "to_pick" || live) return <span class="hint">{tn(live, "{n} take to hear", "{n} takes to hear")}</span>;
  return <span class="hint">{line.state === "none" ? t("waits for a voice") : t("no take yet")}</span>;
}

const newLineWords = (): NewRowWords => ({
  label: t("a new line"), placeholder: t("hurt (in pain, wants it to stop): Not the ribs again."), hint: t("the name the game calls it, (emotion, intent), a colon, the words"),
  lacks: (text) => (typedLine(text) ? null : t("it needs a name, a colon and the words")),
});

function columnsOf({ nameOf, work }: LineTableProps): Column<Row>[] {
  const cell = (draw: (line: Line) => JSX.Element) => ({ line }: Row) => line && draw(line);
  return [
    { id: "state", label: t("state"), width: "98px", cell: cell((line) => <LineStateCell line={line} work={work.get(line.id)} />) },
    { id: "line", label: tc("voices", "line"), cell: cell((line) => <SaidCell line={line} name={nameOf ? nameOf(line.character_id) : null} />) },
    { id: "how", label: tc("voices", "direction"), width: "204px", cell: cell((line) => <HowCell line={line} />) },
    { id: "take", label: tc("voices", "take"), width: "186px", cell: cell((line) => <TakeCell line={line} work={work.get(line.id)} />) },
  ];
}

export function LineTable(props: LineTableProps): JSX.Element {
  const { groups, picked, selected, onPick, onSelect, onRecord, onWrite, onLeave } = props;
  const box = useScrolledTo(".dt-row.picked", picked);
  const order = groups.flatMap((group) => group.rows.map((row) => row.id));
  const record = (line: Line): JSX.Element =>
    <IconButton icon={IconMic} label={t("record")} disabled={!onRecord || line.state === "none" || props.work.has(line.id)} onClick={() => onRecord?.(line.id)} />;
  return (
    <DataTable<Row> label={tc("voices", "lines")} className="line-table" columns={columnsOf(props)} groups={groups} boxRef={box}
      keyOf={(row) => row.id} atOf={(row) => order.indexOf(row.id)} cursor={picked ? order.indexOf(picked) : null}
      isSelected={(row) => selected.has(row.id)} onRowClick={(_event, row) => onPick(row.id)} rowClass={(row) => (row.id === picked ? "picked" : "")}
      check={{ label: (row) => t("select “{words}”", { words: row.line?.words ?? "" }), onCheck: (row) => onSelect(row.id) }}
      actionsLabel={t("what you can do")} actions={({ line }) => line && record(line)}
      replace={(row) => (row.line ? null : <NewRow span={6} words={newLineWords()} onWrite={(text) => onWrite(row.character_id, text)} onLeave={onLeave} />)} />
  );
}

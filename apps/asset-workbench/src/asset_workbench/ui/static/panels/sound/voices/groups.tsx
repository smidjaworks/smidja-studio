// The groups the voices table draws: a character's lines under its head, or a dialog's under its
// own. A folded group keeps its head alone; a character a line is being written for starts with the
// row it is typed in.

import { useState } from "../../../vendor/hooks.module.js";
import { toggled } from "../../../lib/collections.js";
import type { TableGroup } from "../../../ui/data_table.js";
import { CastHead, DialogHead } from "./heads.js";
import type { CastWays } from "./heads.js";
import type { VoiceWork } from "./live.js";
import { castGroups, dialogGroups, isNarrowed, sampleOf } from "./model.js";
import type { Grouping, Line, Place, Shown } from "./model.js";
import { newRow, rowOfLine } from "./table.js";
import type { Row } from "./table.js";

type GroupsAsk = {
  place: Place;
  lines: Line[];
  shown: Shown;
  by: Grouping;
  work: VoiceWork;
  ways: CastWays;
  // Whose voice is in the pane, and for whom a line is being written.
  voiceOf: string | null;
  writingFor: string | null;
  onPlay: (lines: Line[]) => void;
  onScript: ((dialogId: string) => void) | null;
};

export function useGroups(ask: GroupsAsk): TableGroup<Row>[] {
  const { place, lines, shown, by, work, ways, voiceOf, writingFor, onPlay, onScript } = ask;
  const [folded, setFolded] = useState<ReadonlySet<string>>(new Set());
  const fold = (key: string) => (): void => setFolded((now: ReadonlySet<string>) => toggled(now, key));
  // With no line at all there is no dialog to group by: the characters are what is there.
  if (by === "dialog" && (lines.length > 0 || isNarrowed(shown))) {
    return dialogGroups(lines).map((group) => {
      const key = group.id ?? "none";
      const isOpen = !folded.has(key);
      return { key, rows: isOpen ? group.lines.map(rowOfLine) : [],
        head: <DialogHead group={group} isOpen={isOpen} onFold={fold(key)} onPlay={() => onPlay(group.lines)} onScript={onScript} /> };
    });
  }
  const groups = castGroups(place, lines, shown);
  const isWritten = writingFor === null || groups.some(({ cast }) => cast.character_id === writingFor);
  const added = isWritten ? [] : place.cast.filter((cast) => cast.character_id === writingFor).map((cast) => ({ cast, lines: [] }));
  return [...added, ...groups].map((group) => {
    const id = group.cast.character_id;
    const isWriting = id === writingFor;
    const isOpen = isWriting || !folded.has(id);
    return {
      key: id, className: id === voiceOf ? "picked" : undefined,
      rows: [...(isWriting ? [newRow(id)] : []), ...(isOpen ? group.lines.map(rowOfLine) : [])],
      head: <CastHead group={group} sample={sampleOf(place, group.cast)} isOpen={isOpen} casting={work.casting.get(id)} onFold={fold(id)} ways={ways} />,
    };
  });
}

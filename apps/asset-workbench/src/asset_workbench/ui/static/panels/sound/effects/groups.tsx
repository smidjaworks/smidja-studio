// The groups the effects table draws: somebody's sounds under their head, or an action's under its
// own. A folded group keeps its head alone; one a sound is being written for starts with the row it is
// typed in.

import { useState } from "../../../vendor/hooks.module.js";
import { toggled } from "../../../lib/collections.js";
import type { TableGroup } from "../../../ui/data_table.js";
import { ActionHead, PersonHead } from "./heads.js";
import type { PersonWays } from "./heads.js";
import { actionGroups, personGroups } from "./model.js";
import type { Effect, Grouping, Person } from "./model.js";
import { newRow, rowOf } from "./table.js";
import type { Row } from "./table.js";

type GroupsAsk = { people: Person[]; effects: Effect[]; by: Grouping; writingFor: string | null; ways: PersonWays; onPlay: (effects: Effect[]) => void };

export function useGroups({ people, effects, by, writingFor, ways, onPlay }: GroupsAsk): TableGroup<Row>[] {
  const [folded, setFolded] = useState<ReadonlySet<string>>(new Set());
  const groups = by === "action" ? actionGroups(effects) : personGroups(people, effects, writingFor);
  return groups.map((group) => {
    const isWriting = group.id === writingFor;
    const isOpen = isWriting || !folded.has(group.id);
    const fold = (): void => setFolded((now: ReadonlySet<string>) => toggled(now, group.id));
    return {
      key: group.id, rows: [...(isWriting ? [newRow(group.id)] : []), ...(isOpen ? group.effects.map(rowOf) : [])],
      head: by === "action" ? <ActionHead group={group} isOpen={isOpen} onFold={fold} onPlay={() => onPlay(group.effects)} /> : <PersonHead group={group} isOpen={isOpen} onFold={fold} ways={ways} />,
    };
  });
}

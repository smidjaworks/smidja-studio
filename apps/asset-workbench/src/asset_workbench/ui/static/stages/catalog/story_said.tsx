// What a character says, in its *story* view (story_view.tsx; make from canvas 2026-11-15, 6B):
// the script's own rows (shared/story_rows.tsx) for its lines only, grouped by dialog or by
// expression. A group shows its first lines and unfolds the rest; a row opens its dialog.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { Segmented } from "../../ui/toggles.js";
import { EmptyState } from "../../ui/empty.js";
import { IconQuote } from "../../ui/icons.js";
import { SaidLine, ScriptRow, owedMarks } from "../../shared/story_rows.js";

type CharacterStory = Schema<"CharacterStory">;
type DialogIn = CharacterStory["dialogs"][number];
type Said = { line: DialogIn["lines"][number]; dialogId: string };
// A run of lines under one label: a dialog (with its id, to open it) or an expression.
type Group = { key: string; name: string; tail: string; lines: Said[]; dialogId: string | null };
type By = "dialog" | "expression";

// How many of a group's lines show before it is unfolded.
const FIRST = 3;

// The story place, on a quest or a dialog when `query` names one.
const storyAddress = (query: Record<string, string> = {}): string => {
  const asked = new URLSearchParams(query).toString();
  return "#/story" + (asked ? "?" + asked : "");
};
const goToStory = (query?: Record<string, string>): void => { location.hash = storyAddress(query); };

// A way into the story place from the view.
export function OpenInStory({ label, query }: { label: string; query?: Record<string, string> }): JSX.Element {
  return <button type="button" class="btn text small" onClick={() => goToStory(query)}>{label} →</button>;
}

function byDialog(dialogs: DialogIn[]): Group[] {
  return dialogs.map((dialog) => ({
    key: dialog.id,
    name: dialog.name,
    tail: t("{n} of {count} lines", { n: dialog.lines.length, count: dialog.said }) + (dialog.step ? " · " + t("step {n}", { n: dialog.step }) : ""),
    lines: dialog.lines.map((line) => ({ line, dialogId: dialog.id })),
    dialogId: dialog.id,
  }));
}

// The lines by the expression they are said with, in the order the expressions first come up.
function byExpression(dialogs: DialogIn[]): Group[] {
  const groups = new Map<string, Said[]>();
  for (const dialog of dialogs) {
    for (const line of dialog.lines) groups.set(line.expression, [...(groups.get(line.expression) || []), { line, dialogId: dialog.id }]);
  }
  return [...groups].map(([expression, lines]) => ({
    key: "expression:" + expression,
    name: expression || t("no expression"),
    tail: tn(lines.length, "{n} line", "{n} lines"),
    lines,
    dialogId: null,
  }));
}

type SaidGroupProps = { group: Group; who: CharacterStory["character"]; isUnfolded: boolean; onUnfold: () => void };

// One group: its label, its first lines (all of them once unfolded), and its foot.
function SaidGroup({ group, who, isUnfolded, onUnfold }: SaidGroupProps): JSX.Element {
  const shown = isUnfolded ? group.lines : group.lines.slice(0, FIRST);
  const more = group.lines.length - shown.length;
  return (
    <>
      <ScriptRow n="" kind="label"><span class="script-label"><b>{group.name}</b><span class="hint">{group.tail}</span></span></ScriptRow>
      {shown.map(({ line, dialogId }) => <ScriptRow key={line.id} n={line.position + 1} kind="say" className="read"
        label={t("line {n}", { n: line.position + 1 })} title={t("open in its dialog")} onClick={() => goToStory({ dialog: dialogId })}>
        <SaidLine who={who} speaker={line.speaker} expression={line.expression} cue={line.cue} text={line.text} owed={owedMarks(line.owed)} />
      </ScriptRow>)}
      {(more > 0 || group.dialogId) && <div class="cat-row cat-story-more">
        {more > 0 && <button type="button" class="btn text small" onClick={onUnfold}>{tn(more, "{n} more line", "{n} more lines")}</button>}
        <span class="grow"></span>
        {group.dialogId && <OpenInStory label={t("open the dialog")} query={{ dialog: group.dialogId }} />}
      </div>}
    </>
  );
}

export function SaidCard({ story }: { story: CharacterStory }): JSX.Element {
  const [by, setBy] = useState<By>("dialog");
  const [unfolded, setUnfolded] = useState<ReadonlyArray<string>>([]);
  const { character, dialogs } = story;
  const groups = by === "dialog" ? byDialog(dialogs) : byExpression(dialogs);
  return (
    <div class="story-card" aria-label={t("what {name} says", { name: character.name })}>
      <div class="story-card-head row gap-10">
        <span class="story-title"><h3>{t("what {name} says", { name: character.name })}</h3></span>
        <span class="grow"></span>
        {dialogs.length > 0 && <Segmented label={t("group the lines")} value={by} onChange={setBy}
          options={[["dialog", t("by dialog")], ["expression", t("by expression")]]} />}
      </div>
      {dialogs.length === 0
        ? <EmptyState inline icon={IconQuote} title={t("no lines yet")}>{t("A line in a dialog that starts with its name shows here.")}</EmptyState>
        : <div class="script" role="list" aria-label={t("its lines")}>
            {groups.map((group) => <SaidGroup key={group.key} group={group} who={character} isUnfolded={unfolded.includes(group.key)}
              onUnfold={() => setUnfolded([...unfolded, group.key])} />)}
          </div>}
    </div>
  );
}

// A character's *story* view (make from canvas 2026-11-15, 6B): where the story names it, read
// with the story's own rows (shared/story_rows.tsx), filtered to this character. On top the
// counts as chips and *open in story →*; on the left a card per quest with a step that names it,
// the quest's steps table with the steps it is not in dimmed; on the right what it says
// (story_said.tsx). Every card and row is one click from its place in the story (`#/story?quest=`,
// `?dialog=`). Nothing is edited here: the story place is where the story is written.

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconStory } from "../../ui/icons.js";
import { QuestStatus, StepPip, StepRow, StepsHead, WhoChip, kindWords } from "../../shared/story_rows.js";
import { OpenInStory, SaidCard } from "./story_said.js";

export type CharacterStory = Schema<"CharacterStory">;
type QuestIn = CharacterStory["quests"][number];
type Who = CharacterStory["character"];

// A character's part in the story, read when the character is chosen: the head's tab counts it
// and the view shows it. Null until it is read, and for a character not saved yet.
export function useCharacterStory(id: string | undefined): CharacterStory | null {
  const showBanner = useBanner();
  const [story] = useAnswer(() => (id ? api.story.character(id) : null), [id], { onError: (e) => showBanner.error(e) });
  return id ? story : null;
}

// The counts, as chips: what the cards below add up to.
function Facts({ story }: { story: CharacterStory }): JSX.Element {
  const { counts, character } = story;
  return (
    <div class="cat-chips row gap-8" role="group" aria-label={t("in the story")}>
      <span class="chip">{tn(counts.quests, "{n} quest", "{n} quests")}</span>
      <span class="chip">{t("{n} of {count} steps", { n: counts.steps_in, count: counts.steps })}</span>
      <span class="chip">{tn(counts.dialogs, "{n} dialog", "{n} dialogs")}</span>
      <span class="chip">{tn(counts.lines, "{n} line", "{n} lines")}</span>
      {counts.owed > 0 && <span class="chip warn" title={t("{name} has no portrait yet: link one in details", { name: character.name })}>
        {tn(counts.owed, "{n} line owes a portrait", "{n} lines owe a portrait")}</span>}
      <span class="grow"></span>
      <OpenInStory label={t("open in story")} />
    </div>
  );
}

// One quest the character is in: the quest's own steps table, the steps it is not in dimmed.
function QuestCard({ quest, who }: { quest: QuestIn; who: Who }): JSX.Element {
  const act = quest.act_number ? " · " + t("act {n}", { n: quest.act_number }) : "";
  return (
    <div class="story-card" aria-label={quest.name}>
      <div class="story-card-head row gap-10">
        <span class="story-title"><h3>{quest.name}</h3></span>
        <QuestStatus status={quest.status} />
        <span class="hint">{kindWords(quest.kind)}{act}</span>
        <span class="grow"></span>
        <OpenInStory label={t("open the quest")} query={{ quest: quest.id }} />
      </div>
      <div class="story-steps brief" role="table" aria-label={t("steps")}>
        <StepsHead />
        {quest.steps.map((step, index) => <StepRow key={step.id} n={index + 1} goal={step.goal} where={step.where ? step.where.name : null}
          dialog={step.dialog ? step.dialog.name : null} className={step.has ? "" : "out"} pip={<StepPip state={step.state} />}
          who={step.has ? <WhoChip who={who} /> : <span class="hint">{t("not in it")}</span>} />)}
      </div>
    </div>
  );
}

// The view of a character that is somewhere in the story.
function StoryCards({ story }: { story: CharacterStory }): JSX.Element {
  const { quests, character } = story;
  return (
    <div class="cat-story">
      <Facts story={story} />
      <div class="cat-story-cols">
        <div class="cat-story-col">
          {quests.length === 0 && <span class="hint">{t("No step names {name}; it only speaks.", { name: character.name })}</span>}
          {quests.map((quest) => <QuestCard key={quest.id} quest={quest} who={character} />)}
        </div>
        <SaidCard story={story} />
      </div>
    </div>
  );
}

export function StoryView({ story }: { story: CharacterStory | null }): JSX.Element {
  if (story === null) return <Loading>{t("reading the story…")}</Loading>;
  if (story.counts.places === 0) {
    return (
      <EmptyState inline icon={IconStory} title={t("{name} is not in the story yet", { name: story.character.name })}
        action={<OpenInStory label={t("open in story")} />}>
        {t("Name it in a step's who, or write it a line in a dialog; the quests and the lines show here.")}
      </EmptyState>
    );
  }
  return <StoryCards story={story} />;
}

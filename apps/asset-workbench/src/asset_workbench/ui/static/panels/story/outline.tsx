// The outline down the left of the story place (story canvas 2026-10-29, 1D): the acts as group
// heads, each quest a row under its act with its steps' pips, its kind and count, and what it owes.
// A click opens the quest on the right; ⋯ renames or removes; a row is dragged by its handle to
// reorder within its act, an act likewise among the acts. An act folds by its chevron.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { IconArrowRight, IconChevronDown, IconChevronRight, IconGrip, IconPencil, IconPlus } from "../../ui/icons.js";
import { ItemMenu } from "../../shared/item_menu.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { StepPips } from "../../shared/catalog_status.js";
import { OwedChip } from "../../shared/owed.js";
import { useReorderDrag } from "../../lib/hooks.js";
import { moved, toggled } from "../../lib/collections.js";
import { kindWords } from "./model.js";
import type { OverviewAct, QuestCardData } from "./model.js";
import { IconButton } from "../../ui/icon_button.js";

// What the place's name dialog is asked for: a new act or quest (a quest in an act), or a rename.
export type NamingAsk = { kind: "act" | "quest"; actId?: string | null; item?: { id: string; name: string } };
type Removing = { kind: "act"; item: OverviewAct } | { kind: "quest"; item: QuestCardData };
type Drag = ReturnType<ReturnType<typeof useReorderDrag>>;

type OutlineProps = {
  acts: OverviewAct[];
  current: string | null;
  onOpen: (id: string) => void;
  onAsk: (ask: NamingAsk) => void;
  onChanged: (removedId?: string | null) => void;
};

// The outline's state: which acts are folded, what is being removed, and the drags that reorder.
function useOutline(acts: OverviewAct[], onChanged: OutlineProps["onChanged"]) {
  const showBanner = useBanner();
  const [folded, setFolded] = useState<Set<string>>(() => new Set());
  const [removing, setRemoving] = useState<Removing | null>(null);
  const flip = (id: string): void => setFolded((now) => toggled(now, id));
  const drag = useReorderDrag((group, from, to) => {
    const questIds = (actId: string): string[] => (acts.find((act) => act.id === actId)?.quests || []).map((quest) => quest.id);
    const done = group === "acts"
      ? api.story.acts.reorder(moved(acts.map((act) => act.id), from, to))
      : api.story.quests.reorder({ act_id: group, ids: moved(questIds(group), from, to) });
    done.then(() => onChanged()).catch((e) => showBanner.error(e));
  });
  const remove = () => {
    if (!removing) return undefined;
    const { kind, item } = removing;
    return (kind === "act" ? api.story.acts.remove(item.id) : api.story.quests.remove(item.id))
      .then(() => { showBanner.done(t("removed {name}", { name: item.name })); onChanged(kind === "quest" ? item.id : null); })
      .catch((e) => { showBanner.error(e); return false; });
  };
  return { folded, flip, drag, removing, setRemoving, remove };
}

type QuestRowProps = { quest: QuestCardData; isCurrent: boolean; rowDrag: Drag; onOpen: (id: string) => void; onAsk: (ask: NamingAsk) => void; onRemove: () => void };

function QuestRow({ quest, isCurrent, rowDrag, onOpen, onAsk, onRemove }: QuestRowProps): JSX.Element {
  return (
    <div class={"story-quest" + (isCurrent ? " on" : "") + (rowDrag.over ? " drop" : "")} role="treeitem" aria-selected={isCurrent}
      draggable={true} onDragStart={(e) => { e.stopPropagation(); rowDrag.start(e); }} onDragOver={rowDrag.hover} onDrop={(e) => { e.stopPropagation(); rowDrag.drop(e); }} onDragEnd={rowDrag.end}>
      <span class="story-grip" aria-hidden="true" title={t("drag to reorder")}><IconGrip size="xs" /></span>
      <button type="button" class="story-quest-open" onClick={() => onOpen(quest.id)}>
        <StepPips states={quest.states} label={tn(quest.steps, "{n} step", "{n} steps")} />
        <span class="story-quest-name"><b>{quest.name}</b>
          <span class="hint">{kindWords(quest.kind)} · {tn(quest.steps, "{n} step", "{n} steps")}</span></span>
      </button>
      <OwedChip count={quest.owed} />
      <ItemMenu label={t("more for {name}", { name: quest.name })} items={[
        { id: "open", label: t("open"), icon: <IconArrowRight size="md" />, onPick: () => onOpen(quest.id) },
        { id: "rename", label: t("rename…"), icon: <IconPencil size="md" />, onPick: () => onAsk({ kind: "quest", item: quest }) },
      ]} onRemove={onRemove} />
    </div>
  );
}

type ActHeadProps = { act: OverviewAct; index: number; isOpen: boolean; onFold: () => void; onAsk: (ask: NamingAsk) => void; onRemove: () => void };

function ActHead({ act, index, isOpen, onFold, onAsk, onRemove }: ActHeadProps): JSX.Element {
  return (
    <div class="story-act">
      <span class="story-grip" aria-hidden="true" title={t("drag to reorder")}><IconGrip size="xs" /></span>
      <IconButton icon={isOpen ? IconChevronDown : IconChevronRight} size="xs" look="story-fold"
        label={isOpen ? t("fold {name}", { name: act.name }) : t("unfold {name}", { name: act.name })} onClick={onFold} />
      <span class="micro">{t("act {n}", { n: index + 1 })}</span>
      <b class="story-act-name">{act.name}</b>
      <span class="hint">{tn(act.quests.length, "{n} quest", "{n} quests")}</span>
      <span class="grow"></span>
      <OwedChip count={act.owed} />
      <ItemMenu label={t("more for {name}", { name: act.name })} items={[
        { id: "quest", label: t("+ quest in this act"), icon: <IconPlus size="md" />, onPick: () => onAsk({ kind: "quest", actId: act.id }) },
        { id: "rename", label: t("rename…"), icon: <IconPencil size="md" />, onPick: () => onAsk({ kind: "act", item: act }) },
      ]} onRemove={onRemove} />
    </div>
  );
}

type ActGroupProps = {
  act: OverviewAct;
  index: number;
  current: string | null;
  outline: ReturnType<typeof useOutline>;
  onOpen: (id: string) => void;
  onAsk: (ask: NamingAsk) => void;
};

// An act's head and, unless folded, its quests.
function ActGroup({ act, index, current, outline, onOpen, onAsk }: ActGroupProps): JSX.Element {
  const actDrag = outline.drag("acts", index);
  const isOpen = !outline.folded.has(act.id);
  return (
    <div class={"story-act-group" + (actDrag.over ? " drop" : "")} role="treeitem" aria-expanded={isOpen}
      draggable={true} onDragStart={actDrag.start} onDragOver={actDrag.hover} onDrop={actDrag.drop} onDragEnd={actDrag.end}>
      <ActHead act={act} index={index} isOpen={isOpen} onFold={() => outline.flip(act.id)} onAsk={onAsk}
        onRemove={() => outline.setRemoving({ kind: "act", item: act })} />
      {isOpen && <div class="story-quests" role="group">
        {act.quests.map((quest, at) => <QuestRow key={quest.id} quest={quest} isCurrent={quest.id === current} rowDrag={outline.drag(act.id, at)}
          onOpen={onOpen} onAsk={onAsk} onRemove={() => outline.setRemoving({ kind: "quest", item: quest })} />)}
        {act.quests.length === 0 && <button type="button" class="story-quest story-quest-empty" onClick={() => onAsk({ kind: "quest", actId: act.id })}>{t("no quests in this act yet · + quest")}</button>}
      </div>}
    </div>
  );
}

// What removing an act or a quest takes with it.
const goesWith = (removing: Removing): [string, number][] => (removing.kind === "act"
  ? [[t("quests"), removing.item.quests.length], [t("steps"), removing.item.quests.reduce((count, quest) => count + quest.steps, 0)]]
  : [[t("steps"), removing.item.steps]]);

export function Outline({ acts, current, onOpen, onAsk, onChanged }: OutlineProps): JSX.Element {
  const outline = useOutline(acts, onChanged);
  const { removing } = outline;
  return (
    <div class="story-outline" aria-label={t("the outline")}>
      <div class="cat-row">
        <span class="hint">{t("an act is a group; a quest is the thing")}</span>
        <span class="grow"></span>
        <span class="hint">{t("drag to reorder")}</span>
      </div>
      <div class="story-tree" role="tree">
        {acts.map((act, index) => <ActGroup key={act.id} act={act} index={index} current={current} outline={outline} onOpen={onOpen} onAsk={onAsk} />)}
      </div>
      {removing && <RemoveDialog what={removing.item.name} kind={removing.kind === "act" ? t("act") : t("quest")}
        goes={goesWith(removing)}
        stays={t("The catalog's characters, areas and pictures stay.")}
        onConfirm={outline.remove} onClose={() => outline.setRemoving(null)} />}
    </div>
  );
}

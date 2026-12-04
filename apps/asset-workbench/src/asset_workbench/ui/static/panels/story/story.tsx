// The story place (story canvas 2026-10-29, 1D + 1E): what the game tells, as acts, quests and
// their steps, and what each beat still needs from the catalog. Two views of the same quests,
// switched in the head and kept in the address (`?view=map`):
//
//   outline  the acts and quests down the left (outline.tsx), the quest picked on the right
//            as its card (quest.tsx): its steps as rows that unfold into their form (2D), and
//            what the quest owes along the foot;
//   map      a lane per act, a node per quest, the edges the flags draw between them and the ties
//            drawn by hand (map.tsx).
//
// `?quest=<id>` is the quest open on the right (or lit on the map); `?dialog=<id>` is a step's
// dialog open instead of both (dialog.tsx, 3E), its crumb leading back. The first quest
// made makes *act 1* on the server; every change is saved there and the whole story read again,
// like the catalog. The screen, the export and the languages are later rows of the canvas.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { placeItem, setHashParams, useHashParam } from "../../lib/route.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { PageHead } from "../../ui/page_head.js";
import { Segmented } from "../../ui/toggles.js";
import { CouldNotLoad, EmptyState, Loading } from "../../ui/empty.js";
import { IconLink, IconList, IconPlus, IconStory } from "../../ui/icons.js";
import { OwedChip } from "../../shared/owed.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { Outline } from "./outline.js";
import type { NamingAsk } from "./outline.js";
import { QuestCard } from "./quest.js";
import { StoryMap } from "./map.js";
import { DialogPage } from "./dialog.js";
import { setCharacterOpener } from "./model.js";
import type { Overview } from "./model.js";

// `onOpenCharacter` opens a character in the catalog: where *make…* goes for a portrait it owes.
type StoryPlaceProps = { version: number; onChanged: () => void; onOpenCharacter?: (id: string) => void };

// The one-line dialog asking for a name: what it names, and what it saves.
function useNaming(onChanged: () => void, go: (id: string) => void) {
  const showBanner = useBanner();
  const [naming, setNaming] = useState<NamingAsk | null>(null);
  const named = (name: string): Promise<void> | undefined => {
    if (!naming) return undefined;
    const { kind, item, actId } = naming;
    if (kind === "act") {
      return (item ? api.story.acts.save({ id: item.id, name }) : api.story.acts.save({ name }))
        .then(() => { showBanner.done(item ? t("renamed the act") : t("made the act")); onChanged(); });
    }
    if (item) {
      return api.story.quests.save({ id: item.id, name }).then(() => { showBanner.done(t("renamed the quest")); onChanged(); });
    }
    return api.story.quests.save({ name, ...(actId ? { act_id: actId } : {}) })
      .then((quest) => { onChanged(); go(quest.id); });
  };
  return { naming, setNaming, named };
}

function NamingDialog({ naming, onYes, onClose }: { naming: NamingAsk; onYes: (name: string) => unknown; onClose: () => void }): JSX.Element {
  const isAct = naming.kind === "act";
  return (
    <NameDialog title={isAct ? (naming.item ? t("rename the act") : t("new act")) : naming.item ? t("rename the quest") : t("new quest")}
      label={isAct ? t("act name") : t("quest name")} max={120} value={naming.item ? naming.item.name : ""}
      yes={naming.item ? t("rename") : isAct ? t("make the act") : t("make the quest")}
      onYes={onYes} onClose={onClose} />
  );
}

type StoryHeadProps = { overview: Overview | null; view: string; onAddQuest: () => void; onAddAct: () => void };

function StoryHead({ overview, view, onAddQuest, onAddAct }: StoryHeadProps): JSX.Element {
  const counts = overview ? overview.counts : null;
  return (
    <PageHead title={t("story")} place={placeItem("story")}
      count={counts && `${tn(counts.acts, "{n} act", "{n} acts")} · ${tn(counts.quests, "{n} quest", "{n} quests")} · ${tn(counts.steps, "{n} step", "{n} steps")}`}
      hint={t("what the game tells, and what each beat still needs")}>
      <button type="button" class="btn filled small" disabled={overview === null} onClick={onAddQuest}><IconPlus size="md" /> {t("quest")}</button>
      <button type="button" class="btn tonal small" disabled={overview === null} onClick={onAddAct}><IconPlus size="md" /> {t("act")}</button>
      <span class="grow"></span>
      {counts && <OwedChip count={counts.owed} title={t("what the catalog still lacks for the story")} />}
      <Segmented label={t("view")} value={view} onChange={(next) => setHashParams({ view: next === "map" ? "map" : null })}
        options={[
          { value: "outline", label: <><IconList size="sm" /> {t("outline")}</>, title: t("outline") },
          { value: "map", label: <><IconLink size="sm" /> {t("map")}</>, title: t("map") },
        ]} />
    </PageHead>
  );
}

type OutlineViewProps = {
  overview: Overview;
  open: string | null;
  version: number;
  go: (id: string) => void;
  onAsk: (ask: NamingAsk) => void;
  onAddQuest: () => void;
  onChanged: () => void;
};

// The outline on the left and the quest open on the right, or the way to the first quest.
function OutlineView({ overview, open, version, go, onAsk, onAddQuest, onChanged }: OutlineViewProps): JSX.Element {
  const close = (): void => setHashParams({ quest: null });
  if (overview.counts.quests === 0) {
    return (
      <EmptyState icon={IconStory} title={t("no quests yet")}
        action={<button type="button" class="btn filled" onClick={onAddQuest}>{t("make a quest")}</button>}>{t(
          "A quest is a few steps the player goes through: each says where it happens, who is in it, and what it needs and gives. The catalog then shows what each still lacks.",
        )}</EmptyState>
    );
  }
  return (
    <div class="story-split">
      <Outline acts={overview.acts} current={open} onOpen={go} onAsk={onAsk}
        onChanged={(removedId) => { if (removedId && removedId === open) close(); onChanged(); }} />
      {open
        ? <QuestCard key={open} questId={open} version={version} acts={overview.acts} characters={overview.characters}
          onOpen={go} onOpenDialog={(id) => setHashParams({ dialog: id }, { push: true })}
          onChanged={onChanged} onRemoved={() => { close(); onChanged(); }} />
        : <EmptyState icon={IconStory} title={t("pick a quest")}>{t("Click a quest on the left to read it here, step by step.")}</EmptyState>}
    </div>
  );
}

// A step's dialog, open instead of the outline and the map.
function DialogOpen({ dialogId, version, onChanged }: { dialogId: string; version: number; onChanged: () => void }): JSX.Element {
  return (
    <div class="stage story-place"><div class="stage-body story-body">
      <DialogPage key={dialogId} dialogId={dialogId} version={version} onChanged={onChanged}
        onBack={() => setHashParams({ dialog: null, view: null })}
        onOpenQuest={(id) => setHashParams({ dialog: null, view: null, quest: id })}
        onOpenDialog={(id) => setHashParams({ dialog: id, view: null }, { push: true })} />
    </div></div>
  );
}

export function StoryPlace({ version, onChanged, onOpenCharacter }: StoryPlaceProps): JSX.Element {
  useEffect(() => { setCharacterOpener(onOpenCharacter || null); return () => setCharacterOpener(null); }, [onOpenCharacter]);
  const view = useHashParam("view") === "map" ? "map" : "outline";
  const open = useHashParam("quest");
  const dialogOpen = useHashParam("dialog");
  const showBanner = useBanner();
  const asked = useAnswer(() => api.story.overview(), [version], { onErrorShown: showBanner.error });
  const overview = asked.answer;
  const go = (id: string): void => setHashParams({ quest: id }, { push: true });
  const { naming, setNaming, named } = useNaming(onChanged, go);
  if (dialogOpen) return <DialogOpen dialogId={dialogOpen} version={version} onChanged={onChanged} />;
  const quests = overview ? overview.acts.flatMap((act) => act.quests) : [];
  const current = quests.find((quest) => quest.id === open) || null;
  const addQuest = (): void => setNaming({ kind: "quest", actId: current ? current.act_id : null });
  return (
    <div class="stage story-place">
      <StoryHead overview={overview} view={view} onAddQuest={addQuest} onAddAct={() => setNaming({ kind: "act" })} />
      <div class="stage-body story-body">
        {asked.error && overview === null
          ? <CouldNotLoad title={t("the story could not be read")} error={asked.error} onRetry={asked.reload} />
          : overview === null
          ? <Loading>{t("reading the story…")}</Loading>
          : view === "map"
            ? <StoryMap version={version} current={open} onOpen={(id) => { setHashParams({ view: null }); go(id); }} onChanged={onChanged} />
            : <OutlineView overview={overview} open={open} version={version} go={go} onAsk={setNaming} onAddQuest={addQuest} onChanged={onChanged} />}
      </div>
      {naming && <NamingDialog naming={naming} onYes={named} onClose={() => setNaming(null)} />}
    </div>
  );
}

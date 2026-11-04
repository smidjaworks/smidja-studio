"use strict";

// The story place (story canvas 2026-10-29, 1D + 1E): what the game tells, as acts, quests and
// their steps, and what each beat still needs from the catalog. Two views of the same quests,
// switched in the head and kept in the address (`?view=map`):
//
//   outline  the acts and quests down the left (story_outline.js), the quest picked on the right
//            as its card (story_quest.js): its steps as rows that unfold into their form (2D), and
//            what the quest owes along the foot;
//   map      a lane per act, a node per quest, the edges the flags draw between them and the ties
//            drawn by hand (story_map.js).
//
// `?quest=<id>` is the quest open on the right (or lit on the map); `?dialog=<id>` is a step's
// dialog open instead of both (story_dialog.js, 3E), its crumb leading back. The first quest
// made makes *act 1* on the server; every change is saved there and the whole story read again,
// like the catalog. The screen, the export and the languages are later rows of the canvas.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn } from "../lib/i18n.js";
import { placeItem, setHashParams, useHashParam } from "../lib/route.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { PageHead } from "../ui/page_head.js";
import { Segmented } from "../ui/toggles.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconLink, IconList, IconPlus, IconStory } from "../ui/icons.js";
import { OwedChip } from "../shared/owed.js";
import { NameDialog } from "../shared/name_dialog.js";
import { Outline } from "./story_outline.js";
import { QuestCard } from "./story_quest.js";
import { StoryMap } from "./story_map.js";
import { DialogPage } from "./story_dialog.js";

export function StoryPlace({ version, onChanged }) {
  const showBanner = useBanner();
  const view = useHashParam("view") === "map" ? "map" : "outline";
  const open = useHashParam("quest");
  const dialogOpen = useHashParam("dialog");
  const [data] = useAnswer(() => api.story.overview(), [version], { onError: (e) => showBanner.error(e) });
  // {kind: "quest" | "act", actId?, item?}: the one-line dialog asking for a name.
  const [naming, setNaming] = useState(null);
  const go = (id) => setHashParams({ quest: id }, { push: true });
  const close = () => setHashParams({ quest: null });

  const named = (name) => {
    if (naming.kind === "act") {
      return (naming.item ? api.story.acts.save({ id: naming.item.id, name }) : api.story.acts.save({ name }))
        .then(() => { showBanner.done(naming.item ? t("renamed the act") : t("made the act")); onChanged(); });
    }
    if (naming.item) {
      return api.story.quests.save({ id: naming.item.id, name }).then(() => { showBanner.done(t("renamed the quest")); onChanged(); });
    }
    return api.story.quests.save({ name, ...(naming.actId ? { act_id: naming.actId } : {}) })
      .then((quest) => { onChanged(); go(quest.id); });
  };

  if (dialogOpen) {
    return html`<div class="stage story-place"><div class="stage-body story-body">
      <${DialogPage} key=${dialogOpen} dialogId=${dialogOpen} version=${version} onChanged=${onChanged}
        onBack=${() => setHashParams({ dialog: null, view: null })}
        onOpenQuest=${(id) => setHashParams({ dialog: null, view: null, quest: id })}
        onOpenDialog=${(id) => setHashParams({ dialog: id, view: null }, { push: true })} />
    </div></div>`;
  }

  const counts = data ? data.counts : null;
  const quests = data ? data.acts.flatMap((a) => a.quests) : [];
  const current = quests.find((q) => q.id === open) || null;
  const addQuest = () => setNaming({ kind: "quest", actId: current ? current.act_id : null });

  return html`<div class="stage story-place">
    <${PageHead} title=${t("story")} place=${placeItem("story")}
      count=${counts && `${tn(counts.acts, "{n} act", "{n} acts")} · ${tn(counts.quests, "{n} quest", "{n} quests")} · ${tn(counts.steps, "{n} step", "{n} steps")}`}
      hint=${t("what the game tells, and what each beat still needs")}>
      <button type="button" class="btn filled small" disabled=${data === null} onClick=${addQuest}><${IconPlus} size="md" /> ${t("quest")}</button>
      <button type="button" class="btn tonal small" disabled=${data === null} onClick=${() => setNaming({ kind: "act" })}><${IconPlus} size="md" /> ${t("act")}</button>
      <span class="grow"></span>
      ${counts && html`<${OwedChip} count=${counts.owed} title=${t("what the catalog still lacks for the story")} />`}
      <${Segmented} label=${t("view")} value=${view} onChange=${(v) => setHashParams({ view: v === "map" ? "map" : null })}
        options=${[
          { value: "outline", label: html`<${IconList} size="sm" /> ${t("outline")}`, title: t("outline") },
          { value: "map", label: html`<${IconLink} size="sm" /> ${t("map")}`, title: t("map") },
        ]} />
    <//>
    <div class="stage-body story-body">
      ${data === null
        ? html`<${Loading}>${t("reading the story…")}<//>`
        : view === "map"
        ? html`<${StoryMap} version=${version} current=${open} onOpen=${(id) => { setHashParams({ view: null }); go(id); }} onChanged=${onChanged} />`
        : counts.quests === 0
        ? html`<${EmptyState} icon=${IconStory} title=${t("no quests yet")}
            action=${html`<button type="button" class="btn filled" onClick=${addQuest}>${t("make a quest")}</button>`}>${t(
              "A quest is a few steps the player goes through: each says where it happens, who is in it, and what it needs and gives. The catalog then shows what each still lacks.",
            )}<//>`
        : html`<div class="story-split">
            <${Outline} acts=${data.acts} current=${open} onOpen=${go}
              onAdd=${(kind, actId) => setNaming({ kind, actId })}
              onRename=${(kind, item) => setNaming({ kind, item })}
              onChanged=${(removedId) => { if (removedId && removedId === open) close(); onChanged(); }} />
            ${open
              ? html`<${QuestCard} key=${open} questId=${open} version=${version} acts=${data.acts} characters=${data.characters}
                  onOpen=${go} onOpenDialog=${(id) => setHashParams({ dialog: id }, { push: true })}
                  onChanged=${onChanged} onRemoved=${() => { close(); onChanged(); }} />`
              : html`<${EmptyState} icon=${IconStory} title=${t("pick a quest")}>${t("Click a quest on the left to read it here, step by step.")}<//>`}
          </div>`}
    </div>
    ${naming && html`<${NameDialog} title=${naming.kind === "act" ? (naming.item ? t("rename the act") : t("new act")) : naming.item ? t("rename the quest") : t("new quest")}
      label=${naming.kind === "act" ? t("act name") : t("quest name")} max=${120} value=${naming.item ? naming.item.name : ""}
      yes=${naming.item ? t("rename") : naming.kind === "act" ? t("make the act") : t("make the quest")}
      onYes=${named} onClose=${() => setNaming(null)} />`}
  </div>`;
}

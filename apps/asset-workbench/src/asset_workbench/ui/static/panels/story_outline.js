"use strict";

// The outline down the left of the story place (story canvas 2026-10-29, 1D): the acts as group
// heads, each quest a row under its act with its steps' pips, its kind and count, and what it owes.
// A click opens the quest on the right; ⋯ renames or removes; a row is dragged by its handle to
// reorder within its act, an act likewise among the acts. An act folds by its chevron.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowRight, IconChevronDown, IconChevronRight, IconGrip, IconPencil, IconPlus } from "../ui/icons.js";
import { ItemMenu } from "../shared/item_menu.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { StepPips } from "../shared/catalog_status.js";
import { OwedChip } from "../shared/owed.js";

const KIND_WORDS = { main: () => t("main"), side: () => t("side"), barks: () => t("barks") };

// Drag to reorder within one group: `onDrop(group, from, to)` takes positions in the order shown.
function useDrag(onDrop) {
  const [state, setState] = useState(null);
  return (group, at) => ({
    over: !!state && state.group === group && state.over === at && state.from !== at,
    start: (e) => { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(at)); setState({ group, from: at, over: at }); },
    hover: (e) => { if (state?.group !== group) return; e.preventDefault(); if (state.over !== at) setState({ ...state, over: at }); },
    drop: (e) => { e.preventDefault(); if (state?.group === group && state.from !== at) onDrop(group, state.from, at); setState(null); },
    end: () => setState(null),
  });
}

const moved = (ids, from, to) => { const next = [...ids]; const [one] = next.splice(from, 1); next.splice(to, 0, one); return next; };

export function Outline({ acts, current, onOpen, onAdd, onRename, onChanged }) {
  const showBanner = useBanner();
  const [folded, setFolded] = useState(() => new Set());
  const [removing, setRemoving] = useState(null); // {kind, item}
  const flip = (id) => setFolded((now) => { const next = new Set(now); if (next.has(id)) next.delete(id); else next.add(id); return next; });
  const drag = useDrag((group, from, to) => {
    const done = group === "acts"
      ? api.story.acts.reorder(moved(acts.map((a) => a.id), from, to))
      : api.story.quests.reorder({ act_id: group, ids: moved(acts.find((a) => a.id === group).quests.map((q) => q.id), from, to) });
    done.then(() => onChanged()).catch((e) => showBanner.error(e));
  });
  const remove = () => {
    const { kind, item } = removing;
    return (kind === "act" ? api.story.acts.remove(item.id) : api.story.quests.remove(item.id))
      .then(() => { showBanner.done(t("removed {name}", { name: item.name })); onChanged(kind === "quest" ? item.id : null); })
      .catch((e) => { showBanner.error(e); return false; });
  };

  return html`<div class="story-outline" aria-label=${t("the outline")}>
    <div class="cat-row">
      <span class="hint">${t("an act is a group; a quest is the thing")}</span>
      <span class="grow"></span>
      <span class="hint">${t("drag to reorder")}</span>
    </div>
    <div class="story-tree" role="tree">
      ${acts.map((act, i) => {
        const d = drag("acts", i);
        const open = !folded.has(act.id);
        return html`<div key=${act.id} class=${"story-act-group" + (d.over ? " drop" : "")} role="treeitem" aria-expanded=${open}
          draggable="true" onDragStart=${d.start} onDragOver=${d.hover} onDrop=${d.drop} onDragEnd=${d.end}>
          <div class="story-act">
            <span class="story-grip" aria-hidden="true" title=${t("drag to reorder")}><${IconGrip} size="xs" /></span>
            <button type="button" class="story-fold" aria-label=${open ? t("fold {name}", { name: act.name }) : t("unfold {name}", { name: act.name })}
              onClick=${() => flip(act.id)}>${open ? html`<${IconChevronDown} size="xs" />` : html`<${IconChevronRight} size="xs" />`}</button>
            <span class="micro">${t("act {n}", { n: i + 1 })}</span>
            <b class="story-act-name">${act.name}</b>
            <span class="hint">${tn(act.quests.length, "{n} quest", "{n} quests")}</span>
            <span class="grow"></span>
            <${OwedChip} count=${act.owed} />
            <${ItemMenu} label=${t("more for {name}", { name: act.name })} items=${[
              { id: "quest", label: t("+ quest in this act"), icon: html`<${IconPlus} size="md" />`, onPick: () => onAdd("quest", act.id) },
              { id: "rename", label: t("rename…"), icon: html`<${IconPencil} size="md" />`, onPick: () => onRename("act", act) },
            ]} onRemove=${() => setRemoving({ kind: "act", item: act })} />
          </div>
          ${open && html`<div class="story-quests" role="group">
            ${act.quests.map((q, at) => {
              const qd = drag(act.id, at);
              return html`<div key=${q.id} class=${"story-quest" + (q.id === current ? " on" : "") + (qd.over ? " drop" : "")} role="treeitem" aria-selected=${q.id === current}
                draggable="true" onDragStart=${(e) => { e.stopPropagation(); qd.start(e); }} onDragOver=${qd.hover} onDrop=${(e) => { e.stopPropagation(); qd.drop(e); }} onDragEnd=${qd.end}>
                <span class="story-grip" aria-hidden="true" title=${t("drag to reorder")}><${IconGrip} size="xs" /></span>
                <button type="button" class="story-quest-open" onClick=${() => onOpen(q.id)}>
                  <${StepPips} states=${q.states} label=${tn(q.steps, "{n} step", "{n} steps")} />
                  <span class="story-quest-name"><b>${q.name}</b>
                    <span class="hint">${KIND_WORDS[q.kind] ? KIND_WORDS[q.kind]() : q.kind} · ${tn(q.steps, "{n} step", "{n} steps")}</span></span>
                </button>
                <${OwedChip} count=${q.owed} />
                <${ItemMenu} label=${t("more for {name}", { name: q.name })} items=${[
                  { id: "open", label: t("open"), icon: html`<${IconArrowRight} size="md" />`, onPick: () => onOpen(q.id) },
                  { id: "rename", label: t("rename…"), icon: html`<${IconPencil} size="md" />`, onPick: () => onRename("quest", q) },
                ]} onRemove=${() => setRemoving({ kind: "quest", item: q })} />
              </div>`;
            })}
            ${act.quests.length === 0 && html`<button type="button" class="story-quest story-quest-empty" onClick=${() => onAdd("quest", act.id)}>${t("no quests in this act yet · + quest")}</button>`}
          </div>`}
        </div>`;
      })}
    </div>
    ${removing && html`<${RemoveDialog} what=${removing.item.name} kind=${removing.kind === "act" ? t("act") : t("quest")}
      goes=${removing.kind === "act"
        ? [[t("quests"), removing.item.quests.length], [t("steps"), removing.item.quests.reduce((n, q) => n + q.steps, 0)]]
        : [[t("steps"), removing.item.steps]]}
      stays=${t("The catalog's characters, areas and pictures stay.")}
      onConfirm=${remove} onClose=${() => setRemoving(null)} />`}
  </div>`;
}

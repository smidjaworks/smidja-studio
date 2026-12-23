// An item's history, for the viewer and the library drawer: the chain of what it was made
// from, back to the prompt that started it, and a strip of what was made from it. Every
// step opens; one that is no longer held shows from the snapshot taken when it was used.
// Opening goes through `openHistoryItem`, which the App answers (it may switch places).
// What the history says in words is history_model.ts's.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { EmptyState } from "../ui/empty.js";
import { ClampText } from "../ui/clamp_text.js";
import { IconClock } from "../ui/icons.js";
import * as api from "../lib/api.js";
import { joined } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { sourceOf } from "./sources.js";
import { Thumb as Picture } from "./thumb.js";
import { t, tn, tw, errorText } from "../lib/i18n.js";
import {
  STATE_WORDS, chainOf, countMade, forward, groupsOf, kindWord, metaLine, nameOf, countedKinds, roleWords, when,
} from "./history_model.js";
import type { HistoryLink, HistoryNode, MadeGroup } from "./history_model.js";

export const OPEN_ITEM_EVENT = "open-history-item";

// Ask the App to go to an item of a history: a render, a library entry or a frame set. A kept
// picture is named by its id alone (a toast's "show it").
export function openHistoryItem(node: HistoryNode | { kind: "library"; id: string }): void {
  window.dispatchEvent(new CustomEvent(OPEN_ITEM_EVENT, { detail: node }));
}

// Past this many steps back the chain folds, the newest few shown.
const FOLD_AFTER = 4;
const MADE_SHOWN = 12;

type OpenNode = (node: HistoryNode) => void;

function Thumb({ node, size }: { node: HistoryNode; size: number }): JSX.Element {
  return <span class={"hist-thumb k-" + sourceOf(node).media(node)} style={`--hist-thumb:${size}px`}>
    <Picture item={node} src={node.thumb || ""} />
  </span>;
}

// One step of the chain: the item, how long ago, and a way to it.
function Step({ node, onOpen }: { node: HistoryNode; onOpen: OpenNode }): JSX.Element {
  const isGone = node.state === "gone";
  return <div class={"hist-card" + (isGone ? " gone" : node.state === "on disk" ? " on-disk" : "")}>
    <button type="button" class="hist-card-main" disabled={isGone}
      title={isGone ? t("this is no longer anywhere; the snapshot is what was kept") : t("open this {kind}", { kind: tw(kindWord(node)) })}
      onClick={() => onOpen(node)}>
      <Thumb node={node} size={40} />
      <span class="hist-card-text">
        <span class="hist-card-title one-line"><b>{tw(kindWord(node))}</b> <span class="mono">{nameOf(node)}</span></span>
        <span class="hist-card-meta one-line">{tw(STATE_WORDS[node.state]) || metaLine(node)}</span>
      </span>
      <span class="hist-card-when mono">{when(node.at)}</span>
    </button>
    {node.state === "on disk" && <a class="hist-file" target="_blank" rel="noopener"
      href={api.lineage.fileUrl(node.kind, node.id, node.project)}>{t("open the file")}</a>}
  </div>;
}

type HistoryBlockProps = { name: string; summary?: string; isBusy?: boolean; children?: ComponentChildren };

// The panel's frame: its heading, with the summary at its end.
function HistoryBlock({ name, summary = "", isBusy = false, children }: HistoryBlockProps): JSX.Element {
  return <section class="lbx-block hist" aria-label={name} aria-busy={isBusy ? "true" : undefined}>
    <div class="lbx-block-head">
      <span class="lbx-label">{name}</span><span class="grow"></span>
      {summary && <span class="hint hist-summary">{summary}</span>}
    </div>
    {children}
  </section>;
}

type ChainProps = { levels: HistoryLink[][]; shownLevels: HistoryLink[][]; isFolded: boolean; prompt: string; onUnfold: () => void; onOpen: OpenNode };

// The chain back, newest first: each level's role and its steps, folded past FOLD_AFTER, and the
// prompt it started from.
function Chain({ levels, shownLevels, isFolded, prompt, onUnfold, onOpen }: ChainProps): JSX.Element {
  return <ol class="hist-chain" aria-label={t("made from")}>
    {shownLevels.map((links, depth) => <li key={depth} class="hist-level">
      <span class="hist-role">{roleWords(links[0])}</span>
      {links.map((link) => <Step key={link.node.key} node={link.node} onOpen={onOpen} />)}
      {links.length > 1 && depth < shownLevels.length - 1 && <span class="hist-branch hint">
        {t("the chain goes on from the first; open another to see its own")}</span>}
    </li>)}
    {isFolded && <li class="hist-level hist-fold">
      <button type="button" class="btn text small" onClick={onUnfold}>
        {tn(levels.length - shownLevels.length, "{n} earlier step", "{n} earlier steps")}</button></li>}
    {prompt && <li class="hist-level hist-root">
      <span class="hist-role">{t("from the prompt")}</span>
      <ClampText className="hist-prompt" text={prompt} lines={3} /></li>}
  </ol>;
}

// One thing made from the item, in a group's strip.
function MadeTile({ link, onOpen }: { link: HistoryLink; onOpen: OpenNode }): JSX.Element {
  const node = link.node;
  const isGone = node.state === "gone";
  return <li>
    <button type="button" class={"hist-tile" + (isGone ? " gone" : "")}
      disabled={isGone} onClick={() => onOpen(node)}
      title={`${tw(kindWord(node))} ${nameOf(node)}${isGone ? " " + t("(gone)") : ""}`}>
      <Thumb node={node} size={64} />
      {countMade(node) > 0 && <span class="hist-tile-more" title={t("made from it in turn")}>+{countMade(node)}</span>}
      <span class="hist-tile-name mono">{nameOf(node)}</span>
      <span class="hist-tile-when">{when(node.at)}</span>
    </button>
  </li>;
}

function Group({ group, onOpen }: { group: MadeGroup; onOpen: OpenNode }): JSX.Element {
  return <div class="hist-group">
    <span class="hist-group-label"><span class="hist-role">{forward(group.role)}</span>
      <b>{countedKinds(group.links[0].node, group.links.length)}</b></span>
    <ul class="hist-strip">
      {group.links.slice(0, MADE_SHOWN).map((link) => <MadeTile key={link.node.key} link={link} onOpen={onOpen} />)}
      {group.links.length > MADE_SHOWN && <li class="hist-tile-rest hint">{t("and {n} more", { n: group.links.length - MADE_SHOWN })}</li>}
    </ul>
  </div>;
}

// What was made from the item, grouped by how it was used and what it is.
function Made({ made, onOpen }: { made: HistoryLink[]; onOpen: OpenNode }): JSX.Element {
  return <div class="hist-made">
    <div class="lbx-label">{t("made from this")}</div>
    {groupsOf(made).map((group) => <Group key={group.key} group={group} onOpen={onOpen} />)}
  </div>;
}

// The item's history as asked, and whether the chain back is shown whole; it folds again for
// another item.
function useHistory(kind: string, id: string, project: string | null) {
  const history = useAnswer(() => api.lineage.history(kind, id, project), [kind, id, project]);
  const [isUnfolded, setUnfolded] = useState(false);
  useEffect(() => setUnfolded(false), [kind, id, project]);
  return { history, isUnfolded, unfold: () => setUnfolded(true) };
}

type HistoryProps = {
  kind: string;
  id: string;
  project?: string | null;
  onOpen?: OpenNode;
  empty?: ComponentChildren;
  part?: "both" | "back";
};

// `part`: "both" (the chain back and what was made from it) or "back" (the viewer's *made from*
// tab: the chain alone).
export function History({ kind, id, project = null, onOpen = openHistoryItem, empty, part = "both" }: HistoryProps): JSX.Element {
  const name = part === "back" ? t("made from") : t("history");
  const { history, isUnfolded, unfold } = useHistory(kind, id, project);
  if (history.loading)
    return <HistoryBlock name={name} isBusy={true}><div class="hist-skeleton stack gap-6"><span></span><span></span></div></HistoryBlock>;
  if (history.error || !history.answer)
    return <HistoryBlock name={name}><p class="hint">{history.error ? errorText(history.error) : ""}</p></HistoryBlock>;
  const item = history.answer.recorded ? history.answer.item : null;
  const { levels, root } = item ? chainOf(item) : { levels: [], root: null };
  const made = item && part !== "back" ? item.children || [] : [];
  if (!levels.length && !made.length)
    return <HistoryBlock name={name}>
      <EmptyState inline className="hist-empty" icon={IconClock} title={t("no history yet")}>{empty
        || t("Nothing went into this but its prompt, and nothing has been made from it yet.")}</EmptyState>
    </HistoryBlock>;
  const isFolded = !isUnfolded && levels.length > FOLD_AFTER;
  const shownLevels = isFolded ? levels.slice(0, FOLD_AFTER - 1) : levels;
  const summary = joined(
    levels.length ? tn(levels.length, "{n} step back", "{n} steps back") : "",
    made.length ? t("{n} made from it", { n: made.length }) : "",
  );
  const prompt = (!isFolded && root && root !== item && root.kind === "render" && root.prompt) || "";
  return <HistoryBlock name={name} summary={summary}>
    {levels.length > 0 && <Chain levels={levels} shownLevels={shownLevels} isFolded={isFolded} prompt={prompt}
      onUnfold={unfold} onOpen={onOpen} />}
    {made.length > 0 && <Made made={made} onOpen={onOpen} />}
  </HistoryBlock>;
}

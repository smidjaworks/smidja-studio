// What the assets put in the details pane (ui/details_pane.tsx; desktop look canvas 2026-12-04, L1
// and L3), beside the tiles or the table alike. One asset in focus (the cursor's, else the one
// selected): its picture, prompt, facts, star and keep, its tags as the viewer edits them, and
// details ↵ (the viewer), open in…, and show in Explorer while the page is the desktop window. One a
// pipeline made has its prompt in a field, to ask it again with other words (shared/again_words.tsx).
// Several selected: what they share, a strip of three, each fact said once with (all) or counted,
// the tags on all and on some; what is done with them is the selection bar's.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t, tw } from "../../lib/i18n.js";
import { folderName } from "../../lib/format.js";
import { inDesktopWindow } from "../../lib/shell.js";
import { useBanner } from "../../ui/banner.js";
import { DetailsPane } from "../../ui/details_pane.js";
import type { Fact } from "../../ui/facts.js";
import { Thumb } from "../../shared/thumb.js";
import { StarButton } from "../../shared/star_button.js";
import { KeepButton } from "../../shared/lightbox_details.js";
import { TagEditor } from "../../shared/tag_editor.js";
import { OpenIn } from "../../shared/open_in.js";
import { AgainWords } from "../../shared/again_words.js";
import type { MakeAgain } from "../../shared/make_list.js";
import { tagsOf } from "../../shared/filter_bar.js";
import { mediaOf } from "../../shared/pipeline_kind.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { runTitle } from "../../shared/assets_search.js";
import { pipelineTitle } from "../generate_tabs.js";
import { STATES } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { sizeSaid } from "./assets_columns.js";
import type { ColumnContext } from "./assets_columns.js";
import type { States } from "./use_states.js";

const picture = (item: Entry): JSX.Element => <Thumb src={api.library.thumbUrl(item.id, 320)} alt={assetWhat(item)} fallback="" />;
const stateWord = (state: string | null | undefined): string => tw((STATES.find(([id]) => id === (state || "kept")) || [null, ""])[1]);

type Said = (item: Entry) => string;

// What the facts say of one asset, each part by itself, so several can be told the same way.
function factParts({ tabNames, workflows }: Omit<ColumnContext, "list">): [string, Said, boolean][] {
  const pipeline = (item: Entry) => (item.params && item.params.workflow) || "";
  return [
    [t("kind"), (item) => item.kind || t("still"), false],
    [t("size"), sizeSaid, true],
    [t("seed"), (item) => (item.seed != null ? String(item.seed) : ""), true],
    [t("pipeline"), (item) => (pipeline(item) ? pipelineTitle(workflows, pipeline(item)) : ""), false],
    [t("run"), (item) => (item.run ? runTitle(item.run, item.tab, tabNames) : ""), false],
    [t("state"), (item) => stateWord(item.state), false],
  ];
}

// One value for every one of them, "kept (all)"; else each with how many say it, "kept 2 · to review 1".
function sharedValue(items: ReadonlyArray<Entry>, said: Said): string | null {
  const counts = new Map<string, number>();
  for (const item of items) { const value = said(item); if (value) counts.set(value, (counts.get(value) || 0) + 1); }
  if (counts.size === 0) return null;
  const [first] = counts.keys();
  if (counts.size === 1 && counts.get(first) === items.length) return t("{value} (all)", { value: first });
  return [...counts].map((pair) => pair.join(" ")).join(" · ");
}

// Asks the server to show the file in Explorer (the desktop window only).
function useReveal() {
  const showBanner = useBanner();
  return (item: Entry) => api.editors.reveal({ kind: "library", id: item.id }).catch((error) => showBanner.error(error));
}

// Its prompt to change and render again, for one a pipeline made with words it recorded; else null.
function againWordsOf(item: Entry, workflows: ColumnContext["workflows"], againOf: AssetsPaneProps["againOf"]): JSX.Element | null {
  const again = againOf?.(item);
  if (!again || again.why || !item.prompt) return null;
  const params = item.params || {};
  const made = params.made_with as { picture?: unknown } | null | undefined;
  const workflow = typeof params.workflow === "string" ? params.workflow : "";
  return <AgainWords key={item.id} prompt={item.prompt} pipeline={workflow ? pipelineTitle(workflows, workflow) : ""} isFromPicture={!!made?.picture} again={again} />;
}

type OneProps = ColumnContext & { item: Entry; at: number; states: States; open: boolean; onFold: () => void; onDetails: (at: number) => void; againOf?: AssetsPaneProps["againOf"] };

function OneAsset({ item, at, list, states, tabNames, workflows, open, onFold, onDetails, againOf }: OneProps): JSX.Element {
  const reveal = useReveal();
  const known = [...new Set([...list.counts.tags.map(([tag]) => tag), ...list.all.flatMap(tagsOf)])];
  const facts: Fact[] = factParts({ tabNames, workflows }).map(([term, said, mono]) => [term, said(item) || null, { mono }]);
  facts.push([t("file"), folderName(item.file), { mono: true, wide: true, title: item.file }]);
  const words = againWordsOf(item, workflows, againOf);
  return <DetailsPane label={t("details pane")} open={open} onFold={onFold} foldKey="i" more={words}
    pictures={[picture(item)]} title={item.label || assetWhat(item)} hint={!words && item.prompt && item.prompt !== item.label ? item.prompt : null} facts={facts}
    marks={<><StarButton inline on={!!item.starred} label={assetWhat(item)} onClick={() => list.marked.apply([item.id], { starred: !item.starred })} />
      <KeepButton isKept={item.state === "kept"} onKeep={() => states.toggleKeep(item)} /></>}
    tags={<TagEditor key={item.id} tags={tagsOf(item)} suggestions={known} suggest={mediaOf(item) === "image" ? { library_id: item.id } : null}
      onAdd={(tag) => list.marked.apply([item.id], { add_tags: [tag] })} onAddAll={(tags) => list.marked.apply([item.id], { add_tags: tags })}
      onRemove={(tag) => list.marked.apply([item.id], { remove_tags: [tag] })} />}
    actions={<>
      <button type="button" class="btn tonal small" onClick={() => onDetails(at)}>{t("details")} <kbd>↵</kbd></button>
      {item.exists !== false && <OpenIn target={{ kind: "library", id: item.id }} file={item.file} wide />}
      {inDesktopWindow() && <button type="button" class="btn tonal small" onClick={() => reveal(item)}>{t("show in Explorer")}</button>}
    </>} />;
}

// The tags on every one of them, then those on only some.
function SharedTags({ items }: { items: ReadonlyArray<Entry> }): JSX.Element | null {
  const counts = new Map<string, number>();
  for (const tag of items.flatMap(tagsOf)) counts.set(tag, (counts.get(tag) || 0) + 1);
  if (counts.size === 0) return null;
  const tags = [...counts].sort((a, b) => b[1] - a[1]);
  const onAll = tags.filter(([, count]) => count === items.length), onSome = tags.filter(([, count]) => items.length > count);
  return <>
    {onAll.length > 0 && <div class="dpane-tag-row"><span class="hint">{t("on all")}</span>{onAll.map(([tag]) => <span key={tag} class="tag-chip">{tag}</span>)}</div>}
    {onSome.length > 0 && <div class="dpane-tag-row"><span class="hint">{t("on some")}</span>{onSome.map(([tag, count]) => <span key={tag} class="tag-chip dpane-some">{tag} {count}</span>)}</div>}
  </>;
}

type ManyProps = ColumnContext & { items: Entry[]; open: boolean; onFold: () => void };

function ManyAssets({ items, tabNames, workflows, open, onFold }: ManyProps): JSX.Element {
  const facts: Fact[] = factParts({ tabNames, workflows }).map(([term, said, mono]) => [term, sharedValue(items, said), { mono }]);
  return <DetailsPane label={t("details pane")} open={open} onFold={onFold} foldKey="i"
    pictures={items.slice(0, 3).map(picture)} title={t("{n} selected", { n: items.length })} facts={facts}
    tags={<SharedTags items={items} />} note={t("act on them in the bar below")} />;
}

// `againOf` says whether a row can be asked again and what asks it (stages/assets/use_handoffs.tsx).
type AssetsPaneProps = ColumnContext & { cursor: number | null; states: States; onDetails: (at: number) => void; againOf?: ((item: Entry) => MakeAgain) | null };

export function AssetsPane(props: AssetsPaneProps): JSX.Element {
  const { list, cursor } = props;
  const { seeing, laid, marked } = list;
  const chosen = marked.bulk.items as Entry[];
  if (chosen.length > 1) return <ManyAssets {...props} items={chosen} open={seeing.isPaneOpen} onFold={seeing.togglePane} />;
  const focused = (cursor !== null ? laid.ordered[cursor] : undefined) ?? chosen[0];
  if (!focused) {
    return <DetailsPane label={t("details pane")} open={seeing.isPaneOpen} onFold={seeing.togglePane} foldKey="i"
      empty={<p class="hint">{t("Click one, or move to it with the arrows, to see what it is here.")}</p>} />;
  }
  return <OneAsset {...props} item={focused} at={laid.ordered.indexOf(focused)} open={seeing.isPaneOpen} onFold={seeing.togglePane} />;
}

// The row over the catalog's page: its tabs in their three groups (things, views, setup), with counts, and a "to do" chip that opens the gap list.
// It sits where a project's steps sit, so the catalog reads as a place of its own like the others.

import type { JSX } from "preact";
import { TAB_GROUPS } from "./state.js";
import type { CatalogData, CatalogState } from "./state.js";
import { SEP, Tabs } from "../../ui/tabs.js";
import { t, tw } from "../../lib/i18n.js";

type CatalogTabsProps = { catalog: CatalogState };

const countsOf = (data: CatalogData | null): Record<string, number> =>
  (data
    ? { characters: data.characters.length, backgrounds: data.backgrounds.length, assets: data.assets.length, gaps: data.summary.gaps }
    : {});

export function CatalogTabs({ catalog }: CatalogTabsProps): JSX.Element {
  const { data, tab, setTab } = catalog;
  const counts = countsOf(data);
  return (
    <>
      <Tabs className="cat-tabs" label={t("catalog")} value={tab} onChange={setTab}
        tabs={TAB_GROUPS.flatMap((group, at) => [...(at ? [SEP] : []),
          ...group.map(([id, name]) => [id, <>{tw(name)}{counts[id] != null && <span class="n mono">{counts[id]}</span>}</>] as const)])} />
      <span class="grow"></span>
      {data && <ToDo data={data} onGaps={() => setTab("gaps")} />}
    </>
  );
}

type ToDoProps = { data: CatalogData; onGaps: () => void };

function ToDo({ data, onGaps }: ToDoProps): JSX.Element | null {
  const { summary } = data;
  if (summary.gaps > 0) {
    return (
      <button type="button" class="cat-todo" title={t("open the gap list")} onClick={onGaps}>
        <b>{summary.gaps}</b> {t("to do")} <span class="sep-dot">·</span> <b>{summary.must}</b> {t("must")}</button>
    );
  }
  return summary.characters + summary.backgrounds + summary.assets > 0 ? <span class="cat-todo quiet">{t("nothing is missing")}</span> : null;
}

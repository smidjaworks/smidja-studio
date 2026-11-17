// The guide as a place of the rail (design canvas 2026-11-17, T3), at its foot below game:
// #/guide, and #/guide?page=<page>&at=<heading id> for a page and section of it (the address's
// query, as every place keeps what it shows; the frame writes it as it moves, so a reload or a
// link returns there). The palette's "go to the guide" opens it; the guide drawer's "open as a
// page →" opens it at the drawer's page.
//
// A side list beside the page: the guide's search (GuideSearch), then *start here* (the overview,
// and every run step by step), *runs, with video* (each run of the guide with its length, from
// the guide's search index) and *places* (every place of the rail on now, at the page that tells
// of it: nav.json's `guide`). Beside it the page itself (GuideFrame, as the drawer shows it), under
// a head with the page's name, back, forward and the start (GuideNav) and "open in a window ↗".

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { t, tw } from "../lib/i18n.js";
import { playText } from "../lib/format.js";
import { GUIDE_HOME, GUIDE_RUNS, guideUrl, placeOfUrl } from "../lib/guide_link.js";
import type { GuidePlace } from "../lib/guide_link.js";
import { useGuideEntries } from "../lib/guide_search.js";
import { navItems, setHashParams, useHashParam } from "../lib/route.js";
import { PageHead } from "../ui/page_head.js";
import { Tabs } from "../ui/tabs.js";
import { IconExternal } from "../ui/icons.js";
import { GuideFrame, showIn } from "./guide_frame.js";
import type { GuideShown } from "./guide_frame.js";
import { GuideNav, useGuideTrail } from "./guide_nav.js";
import { GuideSearch } from "./guide_search.js";

// A side list's row stands for a place in the guide: "app-generate", or "guide#make-her-walk".
const idOf = (place: GuidePlace): string => place.page + (place.anchor ? "#" + place.anchor : "");
const placeOfId = (id: string): GuidePlace => {
  const [page, anchor] = id.split("#");
  return anchor ? { page, anchor } : { page };
};

type SideTab = readonly [string, JSX.Element | string];

// The side list's rows, under their heads: the start, the runs, the places.
function useSideTabs(): ReadonlyArray<SideTab | string> {
  const runs = useGuideEntries().value.filter((entry) => entry.seconds !== undefined);
  return [
    t("start here"),
    [idOf(GUIDE_HOME), t("what Smidja Studio is")],
    [idOf(GUIDE_RUNS), t("every run, step by step")],
    t("runs, with video"),
    ...runs.map((run): SideTab => [idOf({ page: run.page, anchor: run.anchor }),
      <span class="guide-side-run">{run.title}<span class="guide-side-len mono">{playText(run.seconds)}</span></span>]),
    t("places"),
    ...navItems().filter((item) => item.id !== "guide").map((item): SideTab => [idOf(item.guide), tw(item.label)]),
  ];
}

// The row lit: the run or the page shown.
function litId(tabs: ReadonlyArray<SideTab | string>, shown: GuidePlace | null): string {
  if (!shown) return "";
  const ids = new Set(tabs.flatMap((tab) => (typeof tab === "string" ? [] : [tab[0]])));
  return ids.has(idOf(shown)) ? idOf(shown) : shown.page;
}

function GuideSide({ shown, onGo }: { shown: GuidePlace | null; onGo: (place: GuidePlace) => void }): JSX.Element {
  const tabs = useSideTabs();
  return (
    <aside class="guide-side">
      <p class="guide-side-title">{t("guide")}</p>
      <GuideSearch onPick={onGo} />
      <Tabs vertical label={t("the guide's pages")} value={litId(tabs, shown)} onChange={(id) => onGo(placeOfId(id))} tabs={tabs} />
    </aside>
  );
}

// Where the address asks the page to be: its page and section, the overview when it names none.
function useAskedPlace(): GuidePlace {
  const page = useHashParam("page");
  const at = useHashParam("at");
  if (!page) return GUIDE_HOME;
  return at ? { page, anchor: at } : { page };
}

export function GuideView(): JSX.Element {
  const asked = useAskedPlace();
  const frameRef = useRef<HTMLIFrameElement | null>(null);
  const trail = useGuideTrail(frameRef);
  const [shown, setShown] = useState<GuideShown>({ url: guideUrl(asked), name: "" });
  const handleShown = (now: GuideShown) => {
    setShown(now);
    trail.visited(now.url);
    const place = placeOfUrl(now.url);
    if (place) setHashParams({ page: place.page, at: place.anchor ?? null });
  };
  const go = (place: GuidePlace) => showIn(frameRef.current, guideUrl(place));
  return (
    <div class="guide-place">
      <GuideSide shown={placeOfUrl(shown.url)} onGo={go} />
      <div class="guide-main">
        <PageHead title={shown.name || t("guide")} hint={t("the docs and the guide's runs")}>
          <GuideNav trail={trail} /><span class="grow" />
          <a class="btn text small" href={shown.url} target="_blank" rel="noopener">{t("open in a window")} <IconExternal size="sm" /></a>
        </PageHead>
        <GuideFrame frameRef={frameRef} src={guideUrl(asked)} asked={0} onShown={handleShown} />
      </div>
    </div>
  );
}

// The guide as a place of the rail (design canvas 2026-11-17, T3), at its foot below game:
// #/guide, and #/guide?page=<page>&at=<heading id> for a page and section of it (the address's
// query, as every place keeps what it shows; the frame writes it as it moves, so a reload or a
// link returns there). The palette's "go to the guide" opens it; the guide drawer's "open as a
// page →" opens it at the drawer's page.
//
// The page itself (GuideFrame, as the drawer shows it) the full width, under a head with the
// page's name, back, forward and the start (GuideNav), the guide's search (GuideSearch) and "open
// in a window ↗". The one list of the guide's pages is the site's own, inside the frame (canvas
// 1Ds4D4v2, G2): a page chosen there moves the address like any other.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { GUIDE_HOME, guideUrl, placeOfUrl } from "../lib/guide_link.js";
import type { GuidePlace } from "../lib/guide_link.js";
import { setHashParams, useHashParam } from "../lib/route.js";
import { PageHead } from "../ui/page_head.js";
import { GuideFrame, showIn } from "./guide_frame.js";
import { GuideNav, OpenInWindow, useGuideShown } from "./guide_nav.js";
import { GuideSearch } from "./guide_search.js";

// Where the address asks the page to be: its page and section, the overview when it names none.
function useAskedPlace(): GuidePlace {
  const page = useHashParam("page");
  const at = useHashParam("at");
  if (!page) return GUIDE_HOME;
  return at ? { page, anchor: at } : { page };
}

export function GuideView(): JSX.Element {
  const asked = useAskedPlace();
  // Where the frame is, written to the address.
  const { frameRef, trail, shown, handleShown } = useGuideShown(guideUrl(asked), (now) => {
    const place = placeOfUrl(now.url);
    if (place) setHashParams({ page: place.page, at: place.anchor ?? null });
  });
  const go = (place: GuidePlace) => showIn(frameRef.current, guideUrl(place));
  return (
    <div class="guide-place">
      <PageHead title={shown.name || t("guide")} hint={t("the docs and the guide's runs")}>
        <GuideNav trail={trail} />
        <GuideSearch onPick={go} />
        <span class="grow" />
        <OpenInWindow url={shown.url} />
      </PageHead>
      <GuideFrame frameRef={frameRef} src={guideUrl(asked)} asked={0} onShown={handleShown} />
    </div>
  );
}

// The guide inside the app (design canvas 2026-11-16, TC; 2026-11-17, T1): the guide's pages
// (docs/guide/, which the project site shows too), served by the workbench under /guide/
// (features/core/routes/guide.py), in a drawer over the window's right edge, opened at the
// section a HelpTip's "read more in the guide →" names, at the page of the place shown from its
// "?" or F1, or at the overview from the palette's "open the guide".
//
// Its head: back, forward and the guide's start (GuideNav, which follow where the page has been in
// the drawer), the page's name, "open as a page →" (the guide place at the same page, which closes
// the drawer), "open in a window ↗" (the same page in a browser tab, with the guide's side list
// and links) and close. Under it a search of the whole guide (GuideSearch), then the page itself
// (GuideFrame, which the guide place shows too; Escape inside it closes the drawer).

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { guideUrl, placeOfUrl } from "../lib/guide_link.js";
import type { GuidePlace } from "../lib/guide_link.js";
import { Drawer } from "../ui/drawer.js";
import { IconExternal } from "../ui/icons.js";
import { GuideFrame, showIn } from "./guide_frame.js";
import type { GuideShown } from "./guide_frame.js";
import { GuideNav, useGuideTrail } from "./guide_nav.js";
import { GuideSearch } from "./guide_search.js";

type GuideDrawerProps = { place: GuidePlace; asked: number; open: boolean; onClose: () => void; onAsPage: (place: GuidePlace) => void };

// "open as a page →" and "open in a window ↗", for the page the frame shows.
function DrawerActions({ shown, onAsPage }: { shown: GuideShown; onAsPage: () => void }): JSX.Element {
  return (
    <>
      <button type="button" class="btn text small" onClick={onAsPage}>{t("open as a page →")}</button>
      <a class="btn text small" href={shown.url} target="_blank" rel="noopener">{t("open in a window")} <IconExternal size="sm" /></a>
    </>
  );
}

export function GuideDrawer({ place, asked, open, onClose, onAsPage }: GuideDrawerProps): JSX.Element {
  const frameRef = useRef<HTMLIFrameElement | null>(null);
  const url = guideUrl(place);
  const [shown, setShown] = useState<GuideShown>({ url, name: "" });
  const trail = useGuideTrail(frameRef);
  const handleShown = (now: GuideShown) => { setShown(now); trail.visited(now.url); };
  const handleAsPage = () => { onClose(); onAsPage(placeOfUrl(shown.url) ?? place); };
  return (
    <Drawer open={open} autoFocus className="guide-drawer" title={t("guide")} hint={shown.name} label={t("the guide")}
      lead={<GuideNav trail={trail} />} actions={<DrawerActions shown={shown} onAsPage={handleAsPage} />}
      closeLabel={t("close the guide")} onClose={onClose}>
      <GuideSearch onPick={(hit) => showIn(frameRef.current, guideUrl(hit))} />
      <GuideFrame frameRef={frameRef} src={url} asked={asked} onEscape={onClose} onShown={handleShown} />
    </Drawer>
  );
}

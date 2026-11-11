// What the sheet page reads from the server: the layout and the preview for the knobs (and one
// frame before and after pixel snap while it is on), asked again as the knobs turn; and the
// saved sheet's animations, read again after each save and each time the animations view opens.

import { useEffect, useState } from "../../../vendor/hooks.module.js";
import type { RefObject } from "preact";
import { useBanner } from "../../../ui/banner.js";
import * as api from "../api.js";
import { useLatestAsk } from "../../../lib/hooks.js";
import { useKnobs } from "../stage_hooks.js";
import { DEFAULTS, joinedBody, payload } from "./pack_model.js";
import type { Joining, Layout, PackKnobs } from "./pack_model.js";

// An object URL kept in state, the one it replaces let go of.
const swap = (url: string | null) => (old: string | null) => {
  if (old) URL.revokeObjectURL(old);
  return url;
};

// A picture asked for the knobs that are no longer the newest: let go of, not drawn.
const keptIf = (isLatest: () => boolean, url: string): string | null => {
  if (isLatest()) return url;
  URL.revokeObjectURL(url);
  return null;
};

// The knobs (remembered under "pack.knobs") and what they lay out. `joining` holds the sets on
// the sheet, which every layout is asked with; it is kept with the sheet, not with the knobs.
export function usePackLayout(joining: RefObject<Joining>) {
  const showBanner = useBanner();
  const [layout, setLayout] = useState<Layout | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  // One frame before and after pixel snap, while it is on.
  const [snapPair, setSnapPair] = useState<string | null>(null);
  // A knob turned while an answer is on its way asks again; only the newest ask is drawn.
  const latestAsk = useLatestAsk();
  const knobs = useKnobs(
    DEFAULTS,
    async (next: PackKnobs) => {
      const isLatest = latestAsk();
      const body = { ...payload(next), ...joinedBody(joining.current!) };
      try {
        const laidOut = await api.pack.layout(body);
        if (isLatest()) setLayout(laidOut);
      } catch (error) {
        if (isLatest()) { setLayout(null); showBanner.error(error as Error); }
        return;
      }
      if (!isLatest()) return;
      try {
        const url = keptIf(isLatest, await api.pack.preview(body));
        if (url) setPreview(swap(url));
      } catch (error) {
        if (isLatest()) showBanner.error(error as Error);
      }
      if (!isLatest()) return;
      if (!next.pixel_snap) { setSnapPair(null); return; }
      try {
        const url = keptIf(isLatest, await api.pack.snapPreview(body));
        if (url) setSnapPair(swap(url));
      } catch (error) {
        if (isLatest()) showBanner.error(error as Error);
      }
    },
    { initial: true, key: "pack.knobs" },
  );
  return { ...knobs, layout, preview, snapPair };
}

// The saved sheet's animation names (null while there is no saved sheet) and its revision: the
// animations view is made again when it changes (a save here, a flip's copies put on the sheet,
// or the sheet written from another tab), never on a stale one. Read again after each save, and
// each time the animations view is opened.
export function useSavedAnimations(saves: number, viewing: boolean) {
  const [animations, setAnimations] = useState<string[] | null>(null);
  const [revision, setRevision] = useState<string | null>(null);
  const read = () =>
    api.animate.state()
      .then((data: { sheet: string | null; animations: { name: string }[]; revision: string }) => {
        setAnimations(data.sheet ? data.animations.map((a) => a.name) : null);
        setRevision(data.revision);
      })
      .catch(() => { setAnimations(null); setRevision((now) => now ?? ""); });
  useEffect(() => { read(); }, [saves, viewing]);
  return { animations, revision, read };
}

// What the prompts step says of the rows handed to it (state/prompt_offer.ts): prompts from the
// assets' "more like this", or a variant with its picture as the row's source; the toast can
// render the one row.

import { useRef } from "../../vendor/hooks.module.js";
import { pad } from "../../lib/format.js";
import { useBanner } from "../../ui/banner.js";
import { t } from "../../lib/i18n.js";
import type { PromptOffer } from "../../state/prompt_offer.js";
import type { RowRenderState } from "../../shared/row_render.js";

// How long the variant's toast stays: there is a button on it.
const VARIANT_MS = 15000;

export type Offered = (offers: PromptOffer[], at: number) => void;
type Toast = ReturnType<typeof useBanner>;

// Rows from the assets: one says which row it is and where it landed, and can be rendered at once.
function fromAssets(showBanner: Toast, offers: PromptOffer[], at: number, renderAt: (at: number) => void): void {
  const [first] = offers;
  const where = first.origin?.where ?? "";
  if (offers.length > 1) {
    showBanner.done(t("{n} prompts from the assets are rows {first} to {last}, {where}. Change them, then render.",
      { n: offers.length, first: pad(at + 1), last: pad(at + offers.length), where }), { ms: VARIANT_MS });
    return;
  }
  showBanner.done(t("{what}’s prompt is row {row}, {where}. Change it, then render.", { what: first.origin?.seed ?? "", row: pad(at + 1), where }),
    { ms: VARIANT_MS, action: { label: t("render it"), onClick: () => { renderAt(at); } } });
}

// `at` is the row the first offer became. "render it" renders that row as the list stands then.
export function useOffered(rr: RowRenderState): Offered {
  const showBanner = useBanner();
  const latest = useRef(rr);
  latest.current = rr;
  const renderAt = (at: number) => { latest.current.renderOne(at); };
  return (offers, at) => {
    const [offer] = offers;
    if (offer.origin) { fromAssets(showBanner, offers, at, renderAt); return; }
    if (!offer.source) {
      showBanner.done(t("added the prompt from the details view; render it from its row"));
      return;
    }
    const row = pad(at + 1);
    showBanner.done(t("a variant is row {row}: its picture as the source, its prompt as the words. Change them, then render.", { row }),
      { ms: VARIANT_MS, action: { label: t("render it"), onClick: () => renderAt(at) } });
  };
}

// What the prompts step says of a row handed to it (state/prompt_offer.ts): a prompt from the
// details view, or a variant with its picture as the row's source, which the toast can render.

import { useRef } from "../../vendor/hooks.module.js";
import { pad } from "../../lib/format.js";
import { useBanner } from "../../ui/banner.js";
import { t } from "../../lib/i18n.js";
import type { PromptOffer } from "../../state/prompt_offer.js";
import type { RowRenderState } from "../../shared/row_render.js";

// How long the variant's toast stays: there is a button on it.
const VARIANT_MS = 15000;

export type Offered = (offer: PromptOffer, at: number) => void;

// `at` is the row the offer became. "render it" renders that row as the list stands then.
export function useOffered(rr: RowRenderState): Offered {
  const showBanner = useBanner();
  const latest = useRef(rr);
  latest.current = rr;
  return (offer, at) => {
    if (!offer.source) {
      showBanner.done(t("added the prompt from the details view; render it from its row"));
      return;
    }
    const row = pad(at + 1);
    showBanner.done(t("a variant is row {row}: its picture as the source, its prompt as the words. Change them, then render.", { row }),
      { ms: VARIANT_MS, action: { label: t("render it"), onClick: () => { latest.current.renderOne(at); } } });
  };
}

// Copying, said: a copy leaves nothing to see, so it is told apart from a click that did nothing,
// and a browser that refuses the clipboard says so too.

import { copyText } from "../lib/download.js";
import { t } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";

// `copy(text)` puts it on the clipboard, says "copied" (or `said`), and answers whether it landed.
export function useCopy(): (text: string, said?: string) => Promise<boolean> {
  const showBanner = useBanner();
  return async (text, said) => {
    const isCopied = await copyText(text);
    if (isCopied) showBanner.done(said ?? t("copied"));
    else showBanner.error(t("could not copy"));
    return isCopied;
  };
}

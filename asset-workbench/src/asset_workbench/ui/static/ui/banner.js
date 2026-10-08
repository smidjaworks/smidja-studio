"use strict";

// One line of news at the bottom of the screen: what was written, or what
// went wrong. There is exactly one, held by the provider at the root, and
// every page and stage reaches it through useBanner(). Errors stay longer,
// because they ask for something.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";

const BannerContext = createContext(() => {});

export function BannerProvider({ children }) {
  const [banner, setBanner] = useState(null);

  useEffect(() => {
    if (!banner) return undefined;
    const timer = setTimeout(() => setBanner(null), banner.error ? 10000 : 6000);
    return () => clearTimeout(timer);
  }, [banner]);

  // An Error shows its message and counts as an error unless told
  // otherwise; a string is news unless told otherwise.
  const show = useCallback((what, error = what instanceof Error) => {
    setBanner({ text: what instanceof Error ? what.message : String(what), error });
  }, []);

  return html`<${BannerContext.Provider} value=${show}>
    ${children}
    ${banner &&
    html`<div class=${"snackbar" + (banner.error ? " error" : "")}>${banner.text}</div>`}
  <//>`;
}

// The function that shows a line: showBanner(text) or showBanner(error).
export function useBanner() {
  return useContext(BannerContext);
}

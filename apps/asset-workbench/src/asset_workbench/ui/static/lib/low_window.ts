// Whether the window is too low for two docks of a panel to be read one over the other: under it a
// PanelTabs opens one at a time (`oneOpen`), so the open one has the height. A window this low is
// every laptop's; a tall one shows both. The places rail packs itself at a lower limit of its own (style.css, 940px).

import { useEffect, useState } from "../vendor/hooks.module.js";

const LOW = "(max-height: 999px)";

const query = (): MediaQueryList | null => (typeof matchMedia === "function" ? matchMedia(LOW) : null);

export function useLowWindow(): boolean {
  const [isLow, setLow] = useState(() => !!query()?.matches);
  useEffect(() => {
    const low = query();
    if (!low) return undefined;
    const hear = (): void => setLow(low.matches);
    low.addEventListener("change", hear);
    hear();
    return () => low.removeEventListener("change", hear);
  }, []);
  return isLow;
}

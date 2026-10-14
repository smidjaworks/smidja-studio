"use strict";

// The catalog's data and its tab, held above both the row that shows the tabs and the page that shows
// the tab, so the two cannot disagree. Every change goes to the server and the whole catalog is read
// again, so the matrix, the gap list and the counts on the tabs always show the same numbers.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";

const TAB_KEY = "asset-workbench:catalog-tab";

export const TABS = [
  ["coverage", "Coverage"],
  ["characters", "Characters"],
  ["backgrounds", "Backgrounds"],
  ["assets", "Assets"],
  ["gaps", "Gaps"],
  ["setup", "Setup"],
];

function stored() {
  try {
    const value = localStorage.getItem(TAB_KEY);
    return TABS.some(([id]) => id === value) ? value : "coverage";
  } catch (error) {
    return "coverage"; // storage can be blocked; the tab simply opens on coverage
  }
}

// `enabled` is whether the catalog is the place on show; nothing is fetched while it is not. There is
// one catalog for every project, so opening another project does not read it again.
export function useCatalog(enabled) {
  const showBanner = useBanner();
  const [data, setData] = useState(null);
  const [matrix, setMatrix] = useState(null);
  const [tab, setTabState] = useState(stored);

  const reload = () =>
    Promise.all([api.catalog.read(), api.catalog.coverage()])
      .then(([read, covered]) => { setData(read); setMatrix(covered); })
      .catch((error) => showBanner(error, true));

  useEffect(() => {
    if (!enabled) return;
    setData(null);
    setMatrix(null);
    reload();
  }, [enabled]);

  // Run a change, then read everything again. A refusal is shown and resolves to undefined.
  const act = (promise, message) =>
    promise
      .then((result) => { if (message) showBanner(message); return reload().then(() => result); })
      .catch((error) => showBanner(error, true));

  const setTab = (name) => {
    setTabState(name);
    try {
      localStorage.setItem(TAB_KEY, name);
    } catch (error) {
      // not remembered, and nothing else depends on it
    }
  };

  return { data, matrix, tab, setTab, reload, act };
}

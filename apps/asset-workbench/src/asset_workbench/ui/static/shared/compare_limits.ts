// How many pictures compare takes side by side (compare_view.tsx), for whatever offers it: fewer
// have nothing beside them, more leave no room to see one.

import { t } from "../lib/i18n.js";

export const COMPARE_MIN = 2;
export const COMPARE_MAX = 4;

// Why compare is off for `count` pictures; "" when it takes them.
export const compareRefusal = (count: number): string =>
  (count > COMPARE_MAX ? t("compare takes {min} to {max} renders", { min: COMPARE_MIN, max: COMPARE_MAX }) : "");

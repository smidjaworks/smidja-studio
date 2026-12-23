// The assets opened on one item, whatever its review state: a take, a clip, what a render made.

import { placeHref } from "../lib/route.js";

export const openInAssets = (id: string): void => { location.hash = placeHref("assets", { state: "all", item: id }); };

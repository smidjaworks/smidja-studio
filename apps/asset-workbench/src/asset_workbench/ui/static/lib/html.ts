// htm bound to preact's h: the tagged template every `.js` component left writes its markup in.
// Bound once, in one place, so every module shares it; a `.tsx` module writes JSX instead.
import htm from "../vendor/htm.module.js";
import { h } from "../vendor/preact.module.js";

export const html = htm.bind(h);

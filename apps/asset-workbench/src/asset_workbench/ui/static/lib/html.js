// @ts-check
"use strict";

// htm bound to preact's h: the tagged template every component writes its
// markup in. Bound once, in one place, so every module shares it.
import htm from "../vendor/htm.module.js";
import { h } from "../vendor/preact.module.js";

export const html = htm.bind(h);

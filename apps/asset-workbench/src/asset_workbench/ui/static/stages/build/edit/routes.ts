// Edit's routes (stages/build/api.js `edit`), as edit's modules call them: the same functions,
// typed by the schema's bodies and answers (types/api.d.ts), which the page's models are.

import * as api from "../api.js";

// What a save laid on the frames, which its version says it was made by (the background removal).
export type Made = NonNullable<BodyOf<"saveCutouts">["made"]>;

export const routes = api.edit;

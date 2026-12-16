// What *again, new seed…* says of a render's request (`made_with`): the pictures that went in, and
// its settings as words. The request itself is the server's to replay (features/make/again.py).

import { t } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { isKeptId } from "./kept_sources.js";
import { pipelineName } from "./describe_pick.js";

export type Made = NonNullable<Answer<"getMadeWith">["made_with"]>;

// A slot that holds no picture of its own: the edited picture again, or nothing.
const NOT_OTHERS = ["picture", "none"];

// The picture it was made of (an edit's, a view's, a move's), and the others beside it, each once.
export function picturesOf(made: Made): { main: string | null; others: string[] } {
  const slots = Object.values(made.slots ?? {}).filter((id) => !NOT_OTHERS.includes(id));
  const given = [...new Set([...Object.values(made.sources ?? {}), ...slots])];
  const main = made.picture ?? given[0] ?? null;
  return { main, others: given.filter((id) => id !== main) };
}

// A picture that went in: a held render, or one kept in the project's references (`ref:<name>`).
export const sourceUrl = (id: string, w: number): string =>
  (isKeptId(id) ? api.prompts.referenceUrl("references/" + id.slice("ref:".length), w) : api.generate.thumbUrl(id, w));

const sizeWords = (size: string | undefined): string =>
  (!size ? "" : size === "source" ? t("as the source") : size.replace(/x/i, "×"));

// Each changed setting, `steps 12`.
const changedWords = (made: Made): string[] =>
  Object.values(made.overrides ?? {}).flatMap((widgets) => Object.entries(widgets).map(([name, value]) => `${name} ${value}`));

export function madeFacts(made: Made): string[] {
  return [
    pipelineName(made.workflow).replace(/\.json$/, ""),
    made.max_side ? t("sent at {n} px", { n: made.max_side }) : "",
    sizeWords(made.size),
    ...changedWords(made),
    made.snap || made.snap_to?.length ? t("snapped to its colours") : "",
    made.skip_enhancer ? t("enhancer skipped") : "",
  ].filter(Boolean);
}

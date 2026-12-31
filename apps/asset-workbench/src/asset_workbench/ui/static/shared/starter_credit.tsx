// Where the bundled starters come from, said wherever they are listed (game › pipelines and
// settings › models): Comfy Org's workflow templates, under the MIT licence. Which starter is which
// template: starters/README.md.

import type { JSX } from "preact";
import { IconExternal } from "../ui/icons.js";
import { t, tx } from "../lib/i18n.js";

const TEMPLATES = "https://github.com/Comfy-Org/workflow_templates";

export function StarterCredit(): JSX.Element {
  const source = <a href={TEMPLATES} target="_blank" rel="noopener noreferrer">{t("ComfyUI workflow templates")} <IconExternal size="sm" /></a>;
  return <>{tx("The starter pipelines are from Comfy Org's {source}, under the MIT licence.", { source })}</>;
}

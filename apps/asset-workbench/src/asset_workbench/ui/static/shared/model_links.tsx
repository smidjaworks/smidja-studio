// A model's two links, its own page and its licence's text, opened outside the workbench: the
// models list in settings and game › licences' models view draw them alike (canvas 2026-11-21, D).

import type { JSX } from "preact";
import { IconExternal } from "../ui/icons.js";
import { chipOf } from "./licences_model.js";
import type { FileVerdict } from "./licences_model.js";
import { t } from "../lib/i18n.js";

type LinksProps = { name: string; page?: string; url?: string };

export function ModelLinks({ name, page, url }: LinksProps): JSX.Element {
  return <span class="lic-links">
    {page && <a href={page} target="_blank" rel="noopener noreferrer" aria-label={t("{name}'s page", { name })}>{t("model page")} <IconExternal size="sm" /></a>}
    {url && <a href={url} target="_blank" rel="noopener noreferrer" aria-label={t("{name}'s licence", { name })}>{t("licence")} <IconExternal size="sm" /></a>}
  </span>;
}

type VerdictProps = { verdict: FileVerdict; region: string; terms?: string; credit?: string };

// A model's verdict as a chip, with its condition under it when it has one (a credit, a cap).
export function ModelVerdict({ verdict, region, terms, credit }: VerdictProps): JSX.Element | null {
  const chip = chipOf(verdict, region);
  if (!chip) return null;
  const condition = credit ? t("show {credit} in your credits", { credit }) : verdict === "condition" ? terms : null;
  return <span class="lic-made">
    <span class={"chip " + chip.tone} title={terms}>{chip.word}</span>
    {condition && <span class="hint">{condition}</span>}
  </span>;
}

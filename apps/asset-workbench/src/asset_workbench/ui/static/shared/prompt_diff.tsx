// What changed from one prompt to another, word by word: added words underlined, removed ones
// struck. The prompt library's versions and the writer's chat both draw it.

import type { JSX } from "preact";
import { diffWords } from "../lib/diff.js";
import { t } from "../lib/i18n.js";

type PromptDiffProps = { before: string; after: string; className?: string; label?: string };

export function PromptDiff({ before, after, className = "plib-text", label = t("what changed from this version to now") }: PromptDiffProps): JSX.Element {
  return <div class={className} aria-label={label}>
    {diffWords(before, after).map((part, i) => part.kind === "same"
      ? <span key={i}>{part.text} </span>
      : part.kind === "add" ? <ins key={i}>{part.text} </ins> : <del key={i}>{part.text} </del>)}
  </div>;
}

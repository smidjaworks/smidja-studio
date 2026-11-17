// A section of a character's details that folds to one line (FoldSection): its title and what it
// holds, e.g. "items · 2 of 4 slots filled". Open until folded; each section's fold is remembered
// for every character and project (`catalog.character.fold.<id>`).

import type { ComponentChildren, JSX } from "preact";
import { FoldSection } from "../../ui/fold_section.js";
import { usePref } from "../../lib/prefs.js";

type CatFoldProps = { id: string; title: string; summary: string; className?: string; children?: ComponentChildren };

export function CatFold({ id, title, summary, className = "", children }: CatFoldProps): JSX.Element {
  const [open, setOpen] = usePref(`catalog.character.fold.${id}`, true, { valid: (value) => typeof value === "boolean", scope: "global" });
  return (
    <FoldSection title={title} summary={summary} open={open} onOpen={setOpen} className={"cat-section cat-fold-section" + (className ? " " + className : "")}>
      {children}
    </FoldSection>
  );
}

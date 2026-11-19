// A section of a character's details that folds to one line (FoldSection): its title and what it
// holds, e.g. "items · 2 of 4 slots filled". Open until folded, or folded until opened where
// `isOpenAtFirst` is false (references, items); each section's fold is remembered for every
// character and project (`useFolds`, one key a section, since the sections are drawn apart). A
// fold remembered before under `catalog.character.fold.<id>` is where it starts.

import type { ComponentChildren, JSX } from "preact";
import { FoldSection, useFolds } from "../../ui/fold_section.js";
import { pref } from "../../lib/prefs.js";

type CatFoldProps = { id: string; title: string; summary: string; isOpenAtFirst?: boolean; className?: string; children?: ComponentChildren };

const isBoolean = (value: unknown): boolean => typeof value === "boolean";

export function CatFold({ id, title, summary, isOpenAtFirst = true, className = "", children }: CatFoldProps): JSX.Element {
  const { fold } = useFolds(`catalog.character.folds.${id}`, { openAtFirst: () => pref(`catalog.character.fold.${id}`, isOpenAtFirst, isBoolean) });
  const { open, onOpen } = fold(id);
  return (
    <FoldSection title={title} summary={summary} open={open} onOpen={onOpen} className={"cat-section cat-fold-section" + (className ? " " + className : "")}>
      {children}
    </FoldSection>
  );
}

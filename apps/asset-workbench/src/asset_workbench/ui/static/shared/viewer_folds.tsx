// The viewer's details as folds (viewer folds canvas 2026-12-20, A2): file, metadata, tags, prompt,
// negative prompt and parameters each fold to a line saying what it holds. Which are open when the
// viewer opens is a setting (settings › tiles and viewer › open at first, lib/show_parts.ts); one
// opened or folded here stays so while the viewer is open, the next picture too.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { openAtFirst } from "../lib/show_parts.js";
import { FoldSection } from "../ui/fold_section.js";

// Which folds are open, and how to open or fold one.
export type ViewerFolds = { isOpen: (id: string) => boolean; setOpen: (id: string, open: boolean) => void };

// The folds of one opening of the viewer, starting as the setting says.
export function useViewerFolds(): ViewerFolds {
  const [opened, setOpened] = useState<ReadonlySet<string>>(() => new Set(openAtFirst()));
  const setOpen = (id: string, open: boolean): void => setOpened((was: ReadonlySet<string>) => {
    const next = new Set(was);
    if (open) next.add(id);
    else next.delete(id);
    return next;
  });
  return { isOpen: (id) => opened.has(id), setOpen };
}

type ViewerFoldProps = { id: string; folds: ViewerFolds; title: string; summary: string; aside?: ComponentChildren; children: ComponentChildren };

export function ViewerFold({ id, folds, title, summary, aside = null, children }: ViewerFoldProps): JSX.Element {
  return (
    <FoldSection title={title} summary={summary} open={folds.isOpen(id)} onOpen={(open) => folds.setOpen(id, open)}
      aside={aside} className={`lbx-fold lbx-fold-${id}`}>
      {children}
    </FoldSection>
  );
}

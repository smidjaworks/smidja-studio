// Work that lives only on this page and that a reload would throw away: a catalog character's
// form typed into and not saved, the steps the story's writer wrote and nobody added yet. Whoever
// holds such work says so here once (`guardUnload`), and while any of them holds some the browser
// asks before the page is reloaded, closed or sent elsewhere. The browser's own question is the
// only one a page may ask then, and it shows only after the page was clicked or typed into.
//
//   guardUnload(() => drafts.size > 0);

const holders = new Set<() => boolean>();

export const holdsUnsaved = (): boolean => [...holders].some((holds) => holds());

function askBeforeLeaving(event: BeforeUnloadEvent): void {
  if (!holdsUnsaved()) return;
  event.preventDefault();
  event.returnValue = ""; // what older browsers read as "ask"
}

if (typeof window !== "undefined") window.addEventListener("beforeunload", askBeforeLeaving);

// `holds` answers whether its work would be lost now. Returns how to stop being asked.
export function guardUnload(holds: () => boolean): () => void {
  holders.add(holds);
  return () => { holders.delete(holds); };
}

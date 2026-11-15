// The viewer's "make from this" block (make from canvas 2026-11-15, 1B): the make list
// (make_list.tsx) as one small tonal button per entry, at the top of the details tab, so a
// picture need not go back to its tile's menu to become something. An entry that cannot run on
// this item is disabled, the why in its title. A place adds "add to the catalog…" after them.

import type { JSX } from "preact";
import { useBanner } from "../ui/banner.js";
import { t } from "../lib/i18n.js";
import { listedMakes, runMake, whyNot } from "./make_list.js";
import type { MakeContext, MakeSubject } from "./make_list.js";

// What a viewer is told of an item: the pictures the list acts on (the item), the place's
// context, and its "add to the catalog…", where it has one.
export type MakeOffer = { subjects: MakeSubject[]; context?: MakeContext; onCatalog?: (() => void) | null };

type MakeBlockProps = MakeOffer & { onPicked?: (() => void) | null };

// `onPicked()` runs before an entry starts (the viewer closes, so the dialog is not under it).
export function MakeBlock({ subjects, context = {}, onCatalog = null, onPicked = null }: MakeBlockProps): JSX.Element {
  const showBanner = useBanner();
  const pick = (id: string) => {
    if (onPicked) onPicked();
    runMake("make:" + id, subjects, context).catch((error) => showBanner.error(error));
  };
  return (
    <section class="lbx-block lbx-make" aria-label={t("make from this")}>
      <div class="lbx-label">{t("make from this")}</div>
      <div class="lbx-make-row">
        {listedMakes(context).map((entry) => {
          const why = whyNot(entry, subjects, context);
          return <button type="button" key={entry.id} class="btn tonal small" disabled={!!why} title={why || ""}
            onClick={() => pick(entry.id)}>{entry.label()}</button>;
        })}
        {onCatalog && <button type="button" class="btn tonal small"
          onClick={() => { if (onPicked) onPicked(); onCatalog(); }}>{t("add to the catalog…")}</button>}
      </div>
    </section>
  );
}

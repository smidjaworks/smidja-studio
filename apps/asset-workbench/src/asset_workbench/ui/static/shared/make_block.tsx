// The viewer's "change it · make from it" block (TODO canvas 2026-11-16 (2), VB; before it make
// from canvas 2026-11-15, 1B): *edit…*, the one filled button, opens the picture's edit page where
// the place has one; beside it a `SplitButton` runs the entry used last (remembered for the
// person, `viewer.make_last`) and its caret opens every entry of the make list (make_list.tsx)
// grouped as *change it* (edit…, recolour), *make from it* (change view, make moves, the missing
// directions) and *send to* (add to the catalog, where the place has it),
// the one used last ticked. An entry that cannot run on this item is disabled, the why under it.

import type { ComponentChildren, JSX } from "preact";
import { useBanner } from "../ui/banner.js";
import { SplitButton } from "../ui/menus.js";
import { IconChecklist, IconPencil } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { usePref } from "../lib/prefs.js";
import { listedMakes, runMake, whyNot } from "./make_list.js";
import type { MakeContext, MakeSubject } from "./make_list.js";

// What a viewer is told of an item: the pictures the list acts on (the item), the place's
// context, its "add to the catalog…" and its edit page, where it has them.
export type MakeOffer = { subjects: MakeSubject[]; context?: MakeContext; onCatalog?: (() => void) | null; onEdit?: (() => void) | null };

type MakeBlockProps = MakeOffer & { onPicked?: (() => void) | null };

// The group each entry of the list stands under in the caret's menu.
const CHANGES = new Set(["edit", "recolour"]);
// *Again* stands over the groups: it makes the same thing, not another.
const AGAIN = "again";
const groupOf = (id: string): string | undefined => (id === AGAIN ? undefined : id === "catalog" ? t("send to") : CHANGES.has(id) ? t("change it") : t("make from it"));
const CATALOG = "catalog";
const FIRST = "edit";
// A way remembered from before the list's *a variant…* became *edit…* (TODO canvas 2026-11-18, E1).
const BEFORE: Record<string, string> = { variant: "edit" };

type Way = { id: string; label: string; icon: ComponentChildren; why: string | null };

// The ways, in the menu's order: what changes it, what is made from it, where it is sent.
function waysOf({ subjects, context = {}, onCatalog = null }: MakeOffer): Way[] {
  const listed = listedMakes(context).map((entry): Way => ({ id: entry.id, label: entry.label(), icon: entry.icon(), why: whyNot(entry, subjects, context) }));
  const catalog: Way[] = onCatalog ? [{ id: CATALOG, label: t("add to the catalog…"), icon: <IconChecklist size="md" />, why: null }] : [];
  const rank = (way: Way) => (way.id === AGAIN ? -1 : way.id === CATALOG ? 2 : CHANGES.has(way.id) ? 0 : 1);
  return [...listed, ...catalog].sort((a, b) => rank(a) - rank(b));
}

// `onPicked()` runs before an entry starts (the viewer closes, so the dialog is not under it).
export function MakeBlock(props: MakeBlockProps): JSX.Element {
  const { subjects, context = {}, onCatalog = null, onEdit = null, onPicked = null } = props;
  const showBanner = useBanner();
  const [last, setLast] = usePref<string>("viewer.make_last", FIRST, { scope: "global" });
  const ways = waysOf(props);
  const lastWay = ways.find((way) => way.id === (BEFORE[last] ?? last)) ||ways.find((way) => way.id === FIRST) || ways[0];
  const run = (id: string) => {
    setLast(id);
    if (onPicked) onPicked();
    if (id === CATALOG) { if (onCatalog) onCatalog(); return; }
    runMake("make:" + id, subjects, context).catch((error) => showBanner.error(error));
  };
  return (
    <section class="lbx-block lbx-make" aria-label={t("change it · make from it")}>
      <div class="lbx-label">{t("change it · make from it")}</div>
      <div class="lbx-make-row">
        {onEdit && <button type="button" class="btn filled" onClick={onEdit}>
          <IconPencil size="sm" /> {t("open in the editor →")}</button>}
        {lastWay && <SplitButton label={lastWay.label} onClick={() => run(lastWay.id)} disabled={!!lastWay.why} title={lastWay.why || ""}
          menuLabel={t("every way to change it or make from it")} onPick={run}
          items={ways.map((way) => ({ id: way.id, label: way.label, icon: way.icon, group: groupOf(way.id), disabled: !!way.why, desc: way.why || undefined, on: way.id === lastWay.id }))} />}
      </div>
    </section>
  );
}

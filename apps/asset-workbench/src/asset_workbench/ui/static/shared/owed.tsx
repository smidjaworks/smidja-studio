// What the catalog still owes a thing of the story (story canvas 2026-10-29, 1D and 5A): one shared
// way to say it wherever it shows.
//
// `OwedChip` is the count on a row, a card or a node: a warn-toned chip (`.owed-chip`) with the
// number; given `onClick` it is a button (it opens the owed list), else a plain tag. With a count
// of zero it draws a small tick instead, so a row that owes nothing reads as done.
//
// `OwedStrip` is the list itself (`.owed-strip`): each owed thing as a chip with its kind's icon
// and name, a button that makes it where `onMake(item)` can (a background, a portrait, an area in
// the catalog); a flag nobody gives is not made, only named. An item is the server's `Owed`:
// `{kind: "background" | "portrait" | "flag" | "character" | "area" | "dialog", id, name}`, the
// last three what a dialog's line can owe (a speaker no character is named as, a background
// naming an area the catalog lacks, a jump to a dialog that is not there).

import type { ComponentType, JSX } from "preact";
import { classes } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { IconCheck, IconFlag, IconImage, IconQuote, IconUser } from "../ui/icons.js";
import type { IconProps } from "../ui/icons.js";

export type Owed = Schema<"Owed">;

type OwedKind = { Icon: ComponentType<IconProps>; title: (name: string) => string; makes: boolean };

const KINDS: Record<string, OwedKind> = {
  background: { Icon: IconImage, title: (name) => t("{name} has no background with a picture yet: add one in the catalog", { name }), makes: true },
  portrait: { Icon: IconUser, title: (name) => t("{name} has no portrait yet: make one in the catalog", { name }), makes: true },
  flag: { Icon: IconFlag, title: (name) => t("no quest gives {name} yet: give it in a step of some quest", { name }), makes: false },
  character: { Icon: IconUser, title: (name) => t("{name} is not a character of the catalog yet: make one there", { name }), makes: true },
  area: { Icon: IconImage, title: (name) => t("{name} is not an area yet: add it in the catalog", { name }), makes: true },
  dialog: { Icon: IconQuote, title: (name) => t("no dialog is named {name}: name one so, or write it", { name }), makes: false },
};

type OwedChipProps = { count: number; title?: string; onClick?: (() => void) | null; className?: string };

export function OwedChip({ count, title, onClick, className = "" }: OwedChipProps): JSX.Element {
  const chipClass = classes("owed-chip", !count && "none", className);
  const words = count ? tn(count, "{n} owed", "{n} owed") : t("nothing owed");
  const body = count ? <span class="mono">{count}</span> : <IconCheck size="xs" />;
  if (onClick && count) {
    return <button type="button" class={chipClass} title={title || words} aria-label={words} onClick={onClick}>{body}</button>;
  }
  return <span class={chipClass} title={title || words} role="img" aria-label={words}>{body}</span>;
}

type OwedItemProps = { item: Owed; onMake?: ((item: Owed) => void) | null };

// One owed thing: a button that makes it where it can be made, else only its name.
function OwedItem({ item, onMake }: OwedItemProps): JSX.Element {
  const kind = KINDS[item.kind] || KINDS.flag;
  const title = kind.title(item.name);
  const body = <><kind.Icon size="xs" /><span>{item.name}</span></>;
  return kind.makes && onMake
    ? <button type="button" class="owed-chip wide" title={title} onClick={() => onMake(item)}>{body}</button>
    : <span class="owed-chip wide" title={title}>{body}</span>;
}

type OwedStripProps = { items: Owed[]; onMake?: ((item: Owed) => void) | null; label?: string; showLabel?: boolean };

// `showLabel` false leaves the word out, where a caption above already says it.
export function OwedStrip({ items, onMake, label = t("owed"), showLabel = true }: OwedStripProps): JSX.Element | null {
  if (!items.length) return null;
  return <div class="owed-strip" role="group" aria-label={label}>
    {showLabel && <span class="micro">{label}</span>}
    {items.map((item) => <OwedItem key={item.kind + item.id} item={item} onMake={onMake} />)}
  </div>;
}

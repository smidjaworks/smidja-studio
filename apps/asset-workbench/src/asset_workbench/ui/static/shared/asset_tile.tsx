// The tile of one asset: a render waiting for review, a kept picture, a sheet. ImageTile's card
// with the caption, badges, *open in* in the picture's corner and the ⋯ menu at the caption's end
// (gallery tiles canvas 2026-10-22: A3 + B1; one row since 2026-11-16). Which parts
// it says is the place's choice (assets canvas 2026-10-31, 7A: `parts`, from lib/show_parts.js):
// title, seed, kind, date, size, file size and tab are the caption's words, one after another;
// kept and star are the keep toggle and the star. With every word off it is the bare picture.

import type { ComponentChildren, JSX } from "preact";
import { t, tn } from "../lib/i18n.js";
import { bytesText, dayText, sizeText } from "../lib/format.js";
import { ImageTile } from "./imagetile.js";
import type { CardProps } from "./imagetile.js";
import { ItemMenu } from "./item_menu.js";
import type { ItemAction } from "./item_menu.js";
import { OpenIn } from "./open_in.js";
import type { OpenTarget } from "./open_in.js";

export type Asset = {
  id: string;
  seed?: number | null;
  width?: number | null;
  height?: number | null;
  count?: number | null;
  label?: string | null;
  kind?: string | null;
  media?: string | null;
  exists?: boolean;
  created?: string | number | null;
  project?: string | null;
  starred?: boolean | null;
  tags?: string[] | null;
  prompt?: string | null;
  file?: string | null;
  file_size?: number | null;
  tab?: string | null;
  params?: { width?: number | null; height?: number | null } | null;
};

// Sheets and animations come out of the build steps and say so in words; a clip or a track
// wears the media badge.
const BUILT = new Set(["sheet", "animation"]);
// The caption's words, in the order they are said.
const WORDS = ["title", "seed", "kind", "date", "size", "file_size", "tab"];

// What a tile says an asset is: its seed (unless `seed` is false), else its size, its frames,
// its label, its kind. Menus and labels name an asset by it.
export function assetWhat(item: Asset, { seed = true }: { seed?: boolean } = {}): string {
  if (seed && item.seed != null) return t("seed {seed}", { seed: item.seed });
  if (item.width) return sizeText(item.width, item.height);
  if (item.count) return tn(item.count, "{n} frames", "{n} frames");
  return item.label || item.kind || t("from disk");
}

// One part of the caption, or null when the asset has nothing to say for it.
function said(item: Asset, part: string, tabName: (tab: string) => string): string | null {
  const params = item.params || {};
  if (part === "title") return item.label || item.prompt || null;
  if (part === "seed") return item.seed != null ? t("seed {seed}", { seed: item.seed }) : null;
  if (part === "kind") return item.kind || t("still");
  if (part === "date") return item.created != null ? dayText(item.created) : null;
  if (part === "size") return sizeText(item.width || params.width, item.height || params.height) || null;
  if (part === "file_size") return item.file_size != null ? bytesText(item.file_size) : null;
  if (part === "tab") return item.tab ? tabName(item.tab) : null;
  return null;
}

// The caption's words for the parts asked: [part, text] for each the asset has something to say
// for. Words asked for and none to say (a sheet has no seed): what it is, so the tile is never
// blank unless every word is off.
function captionWords(item: Asset, parts: Set<string>, tabName: (tab: string) => string): [string, string][] {
  const asked = WORDS.filter((part) => parts.has(part));
  const words = asked
    .map((part): [string, string | null] => [part, said(item, part, tabName)])
    .filter((word): word is [string, string] => !!word[1]);
  if (asked.length && !words.length) words.push(["what", assetWhat(item, { seed: false })]);
  return words;
}

type CaptionProps = { item: Asset; words: [string, string][] };

function Caption({ item, words }: CaptionProps): JSX.Element {
  return <>{words.map(([part, text], i) => <span key={part}
    class={(i === 0 ? "name" : "tile-part") + " tile-" + part + (["seed", "size", "file_size", "date"].includes(part) ? " mono" : "")}
    title={part === "title" ? text : item.project || undefined}>{text}</span>)}</>;
}

// Props, beyond ImageTile's card (`at`, `cursor`, `selected`, `kept`, `playSrc`, `onClick`,
// `onOpen`, `dblOpen`, `onSelect`, `onStar`, `onKeep`):
//   item, src     the asset and its thumbnail
//   parts         what the place shows (lib/show_parts.ts); `marks` draws keep and star
//   tabName       a generate tab's name by its id, for the `tab` part
//   focus         its drawer is open
//   target        what OpenIn opens ({kind, id}); not drawn while the file is missing
//   menu, onRemove  the ⋯ menu's own lines, and its remove…
//   overlay       the page's own marks on the picture (the pipeline and busy badges)
type AssetTileProps = Omit<CardProps, "item" | "caption" | "badge" | "open" | "tools"> & {
  item: Asset;
  src: string;
  parts: Set<string>;
  tabName?: (tab: string) => string;
  focus?: boolean;
  target?: OpenTarget | null;
  menu?: ReadonlyArray<ItemAction | null | undefined | false>;
  onRemove?: (() => void) | null;
  overlay?: ComponentChildren;
};

export function AssetTile({
  item, src, parts, tabName = (tab) => tab, focus = false, target = null, menu = [], onRemove = null,
  overlay = null, className = "", onStar, onKeep, ...card
}: AssetTileProps): JSX.Element {
  const isMissing = item.exists === false;
  const words = captionWords(item, parts, tabName);
  const hasMarks = parts.has("marks");
  const badge = item.kind && BUILT.has(item.kind)
    ? <span class={"kind-badge kind-" + item.kind}>{item.kind}</span>
    : undefined;
  return <ImageTile {...card} item={item} src={src}
    onStar={hasMarks ? onStar : undefined} onKeep={hasMarks ? onKeep : undefined}
    className={[className, isMissing && "missing", focus && "focus", !words.length && "bare"].filter(Boolean).join(" ")}
    badge={badge}
    overlay={<>{overlay}{isMissing && <span class="missing-tag">{t("file missing")}</span>}</>}
    caption={<Caption item={item} words={words} />}
    open={target && !isMissing && <OpenIn target={target} file={item.file} />}
    tools={<ItemMenu label={t("more for {name}", { name: assetWhat(item) })} items={menu} onRemove={onRemove} />} />;
}

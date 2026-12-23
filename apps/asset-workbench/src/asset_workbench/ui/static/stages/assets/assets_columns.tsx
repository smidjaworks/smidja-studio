// The details view's columns (desktop look canvas 2026-12-04, L4-L11): the picture, then what
// show… ticks, in its order (title, seed, kind, made, size, file size, pipeline, tab, and kept and
// star as a state column and a star), with what the layout adds: by look the look, by sweep each
// setting swept. A column is shown while its part is ticked; kind also while more than one kind
// is shown, and size while a track is (its play and length stand there, so `p` plays it).

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t, tc, tn, tw } from "../../lib/i18n.js";
import { bytesText, dayText, joined, sizeText } from "../../lib/format.js";
import { IconStar } from "../../ui/icons.js";
import type { Column } from "../../ui/data_table.js";
import { Thumb } from "../../shared/thumb.js";
import { StarButton } from "../../shared/star_button.js";
import { mediaOf } from "../../shared/pipeline_kind.js";
import { useClipHover } from "../../shared/clip_hover.js";
import { TrackLine, TrackWave } from "../../shared/track_player.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { assetKindWord } from "../../shared/sources.js";
import { pipelineTitle } from "../generate_tabs.js";
import { STATES, SWEPT, sweptLabels, sweptValue } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";

type Workflow = Parameters<typeof pipelineTitle>[0][number];
export type ColumnContext = { list: AssetsList; tabNames: Record<string, string>; workflows: ReadonlyArray<Workflow> };
type AssetColumn = Column<Entry>;

// What size says for each kind: a picture's pixels, a sheet's frames and pixels, an
// animation's frames. A clip's length is not in the list the server sends.
export function sizeSaid(item: Entry): string {
  const params = item.params || {};
  const pixels = sizeText(item.width || params.width, item.height || params.height);
  const frames = item.count ? tn(item.count, "{n} frames", "{n} frames") : "";
  if (item.kind === "sheet") return joined(frames, pixels);
  if (item.kind === "animation") return frames || pixels;
  return pixels;
}

// The row's picture at the row's size: a clip plays over it while pointed at, as on a tile; a
// track is its waveform.
function RowPicture({ item }: { item: Entry }): JSX.Element {
  const media = mediaOf(item);
  const clip = useClipHover(media === "video" ? api.library.imageUrl(item.id) : null, item.prompt || undefined);
  return <span class="dt-pic" {...clip.on}>
    {media === "audio" ? <TrackWave src={api.library.imageUrl(item.id)} />
      : <Thumb src={api.library.thumbUrl(item.id, 160)} alt="" fallback="" />}
    {clip.layer}{clip.mark}
    {item.state === "to_review" && <span class="review-dot" title={t("to review")}></span>}
  </span>;
}

const text = (value: string | null | undefined, mono = false): JSX.Element =>
  <span class={"dt-text" + (mono ? " mono" : "")} title={value || undefined}>{value || "—"}</span>;

// A track's size is its play and length; anything else's what fits its kind.
const SizeCell = ({ item }: { item: Entry }): JSX.Element => (mediaOf(item) === "audio"
  ? <TrackLine id={item.id} src={api.library.imageUrl(item.id)} label={item.label || assetWhat(item)} />
  : text(sizeSaid(item), true));

const stateWord = (state: string | null | undefined): string => tw((STATES.find(([id]) => id === (state || "kept")) || [null, ""])[1]);

// A column's name in words, as its heading says it (the sort menu's *by …*).
export function columnName(column: string): string {
  if (column.startsWith(SWEPT)) return column.slice(SWEPT.length);
  const names: Record<string, () => string> = {
    title: () => t("title"), seed: () => t("seed"), kind: () => t("kind"), date: () => tc("column", "made"), size: () => t("size"),
    file_size: () => t("file size"), pipeline: () => t("pipeline"), tab: () => t("tab"), state: () => t("state"), star: () => t("star"), look: () => t("look"),
  };
  return names[column] ? names[column]() : column;
}

// The columns of one show… part.
function partColumns(part: string, { list, tabNames, workflows }: ColumnContext): AssetColumn[] {
  const pipelineOf = (item: Entry) => (item.params && item.params.workflow) || null;
  if (part === "title") return [{ id: "title", label: t("title"), sortable: true, cell: (item) => text(item.label || item.prompt || assetWhat(item)) }];
  if (part === "seed") return [{ id: "seed", label: t("seed"), width: "96px", sortable: true, cell: (item) => text(item.seed != null ? String(item.seed) : "", true) }];
  if (part === "kind") return [{ id: "kind", label: t("kind"), width: "88px", sortable: true, cell: (item) => text(assetKindWord(item.kind) || t("still")) }];
  if (part === "date") return [{ id: "date", label: tc("column", "made"), width: "88px", sortable: true, cell: (item) => text(item.created ? dayText(item.created) : "", true) }];
  if (part === "size") return [{ id: "size", label: t("size"), width: "150px", sortable: true, cell: (item) => <SizeCell item={item} /> }];
  if (part === "file_size") return [{ id: "file_size", label: t("file size"), width: "84px", sortable: true, cell: (item) => text(item.file_size != null ? bytesText(item.file_size) : "", true) }];
  if (part === "pipeline") return [{ id: "pipeline", label: t("pipeline"), width: "140px", sortable: true, cell: (item) => text(pipelineOf(item) ? pipelineTitle(workflows, pipelineOf(item)!) : "") }];
  if (part === "tab") return [{ id: "tab", label: t("tab"), width: "90px", sortable: true, cell: (item) => text(item.tab ? tabNames[item.tab] || item.tab : "") }];
  if (part !== "marks") return [];
  return [
    { id: "state", label: t("state"), width: "88px", sortable: true, cell: (item) => <span class={"pstate " + (item.state || "kept")}>{stateWord(item.state)}</span> },
    { id: "star", label: <IconStar size="sm" />, name: t("star"), width: "40px", sortable: true,
      cell: (item) => <StarButton inline on={!!item.starred} label={assetWhat(item)} onClick={() => list.marked.apply([item.id], { starred: !item.starred })} /> },
  ];
}

// The parts shown as columns: show…'s ticks, kind while several kinds are shown, size while a track is.
function partsShown(list: AssetsList): Set<string> {
  const shown = new Set(list.parts);
  const rows = list.laid.ordered;
  if (new Set(rows.map((item) => item.kind || "still")).size > 1) shown.add("kind");
  if (rows.some((item) => mediaOf(item) === "audio")) shown.add("size");
  return shown;
}

// What the layout adds after the title: the look a row is in, or each setting a sweep swept.
function layoutColumns(list: AssetsList): AssetColumn[] {
  const { lookLayout, sweeps, ordered } = list.laid;
  if (lookLayout) {
    const lookOf = new Map(lookLayout.groups.flatMap((group) => group.items.map((item) => [item.id, group.name] as const)));
    return [{ id: "look", label: t("look"), width: "120px", cell: (item) => text(lookOf.get(item.id) || "") }];
  }
  if (!sweeps) return [];
  return sweptLabels(ordered).map((label) => ({ id: SWEPT + label, label, width: "90px", sortable: true,
    cell: (item: Entry) => text(sweptValue(item, label)?.toString() ?? "", true) }));
}

export function assetColumns(context: ColumnContext, order: ReadonlyArray<string>): AssetColumn[] {
  const shown = partsShown(context.list);
  const picture: AssetColumn = { id: "picture", label: "", name: t("picture"), className: "dt-pic-col", cell: (item) => <RowPicture item={item} /> };
  const parts = order.filter((part) => shown.has(part)).flatMap((part) => partColumns(part, context));
  const at = parts.findIndex((column) => column.id === "title") + 1;
  return [picture, ...parts.slice(0, at), ...layoutColumns(context.list), ...parts.slice(at)];
}

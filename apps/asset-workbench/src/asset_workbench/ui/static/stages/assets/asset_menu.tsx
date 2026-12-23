// A right-click's menu on the assets (assets menu canvas 2026-12-16, 1B), on a tile or a row of
// the details view: what the place does with the one clicked, or with everything selected when it
// is one of them. It is the board's ContextMenu, with the same make list in it, so a picture's
// menu reads the same in both; the four the selection bar says are the bar's words here too. Every
// row wears an icon (TODO canvas 2026-12-19, 8), the make list's own among them. Several have
// *deselect* before the last part, so remove stays last.

import type { JSX } from "preact";
import { ContextMenu } from "../../ui/menus.js";
import { IconCheck, IconColumns, IconDice, IconDownload, IconExpand, IconExternal, IconLayers, IconRuler, IconSparkles, IconStar, IconTrash, IconUndo, IconX } from "../../ui/icons.js";
import { firstKeyOf } from "../../lib/keymap.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { REMOVE } from "../../shared/item_menu.js";
import { exportMenu } from "../../shared/exportdialog.js";
import type { ExportWay } from "../../shared/exportdialog.js";
import { isVerb, makeVerb } from "../../shared/make_list.js";
import { useOpenIn } from "../../shared/open_in.js";
import { compareRefusal } from "../../shared/compare_limits.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { Handoffs } from "./use_handoffs.js";
import type { States } from "./use_states.js";
import type { Viewer } from "./use_viewer.js";

type Place = { list: AssetsList; viewer: Viewer; states: States; handoffs: Handoffs };
type Programs = ReturnType<typeof useOpenIn>;
// A row and what picking it does; a submenu's rows have none.
type Row = Exclude<MenuItem, "divider"> & { onPick?: () => void };

// One asset: the viewer, and the programs that open its kind of file.
function openRows([item]: Entry[], { list, viewer }: Place, programs: Programs): Row[] {
  const { offered } = programs;
  return [
    { id: "open", label: t("open"), key: firstKeyOf("assets", "details"), icon: <IconExpand size="md" />, onPick: () => viewer.setOpen(list.laid.ordered.indexOf(item)) },
    ...(offered.length && item.exists !== false ? [{ id: "open-in", label: t("open in"), icon: <IconExternal size="md" />, items: programRows(programs) }] : []),
  ];
}

// The submenu of *open in*: the programs, by name, the last one used ticked.
function programRows({ offered, last }: Programs): MenuItem[] {
  return offered.map((row) => ({ id: "open-in:" + row.id, label: row.name, on: row.id === last?.id }));
}

// The same asset once more, with another seed; and its words to the prompts step of the pipeline
// that made it (TODO canvas 2026-12-19, 11a).
function againRows([item]: Entry[], place: Place): Row[] {
  const { why, open } = place.handoffs.againOf(item);
  return [{ id: "again", label: t("again, new seed"), key: firstKeyOf("assets", "again"), icon: <IconDice size="md" />,
    disabled: !!why, desc: why ?? undefined, onPick: open }, ...moreRows([item], place)];
}

// "more like this…": one prompt row per asset, each in a tab on the pipeline that made it.
function moreRows(chosen: Entry[], { handoffs }: Place): Row[] {
  if (!handoffs.canMoreLike) return [];
  const isWordless = chosen.every((item) => !item.prompt);
  const to = chosen.length === 1 ? handoffs.moreTo(chosen[0]) : null;
  return [{ id: "more", label: chosen.length === 1 ? t("more like this…") : t("more like these {n}…", { n: chosen.length }),
    icon: <IconSparkles size="md" />, disabled: isWordless, desc: isWordless ? t("no recorded prompt to make more of") : undefined,
    title: to ? t("its prompt to the prompts step of {pipeline}, the pipeline that made it", { pipeline: to.pipeline })
      : t("a prompt row for each, in a tab on the pipeline that made it"), onPick: () => handoffs.moreLike(chosen) }];
}

// Several: what takes them together.
function togetherRows(chosen: Entry[], place: Place): Row[] {
  const { handoffs } = place;
  const refusal = compareRefusal(chosen.length);
  return [
    { id: "compare", label: t("compare {n}", { n: chosen.length }), icon: <IconColumns size="md" />, disabled: !!refusal,
      desc: refusal || undefined, onPick: () => handoffs.toCompare(chosen) },
    { id: "match", label: t("match size to one picture…"), icon: <IconRuler size="md" />, onPick: () => handoffs.toMatch(chosen) },
    ...moreRows(chosen, place),
    ...(handoffs.canBuild ? [{ id: "build", label: t("build sprites →"), icon: <IconLayers size="md" />, onPick: () => { handoffs.toBuild(chosen); } }] : []),
  ];
}

// Keep, the star, the catalog and the export.
function keepRows(chosen: Entry[], { states, handoffs }: Place): Row[] {
  const isKept = chosen.every((item) => item.state === "kept");
  const isStarred = chosen.every((item) => item.starred);
  const toCatalog = handoffs.keepFor(chosen).filter((row) => row.id !== "drop");
  return [
    { id: "keep", label: isKept ? t("un-keep") : t("keep"), key: firstKeyOf("assets", "keep"), icon: <IconCheck size="md" />,
      onPick: () => { states.toggleState(chosen, "kept"); } },
    { id: "star", label: isStarred ? t("unstar") : t("star"), key: firstKeyOf("assets", "star"), icon: <IconStar size="md" />,
      onPick: () => { states.toggleStar(chosen); } },
    ...toCatalog.map(({ id, label, icon, onPick }) => ({ id, label, icon, onPick })),
    { id: "export", label: t("export"), icon: <IconDownload size="md" />,
      items: exportMenu(true).map((row) => (row === "divider" ? row : { ...row, id: "export:" + row.id })) },
  ];
}

// Put aside, and removed for good, which asks first.
function awayRows(chosen: Entry[], { states }: Place): Row[] {
  const isDropped = chosen.every((item) => item.state === "dropped");
  return [
    { id: "drop", label: isDropped ? t("restore") : t("drop"), key: firstKeyOf("assets", "drop"), icon: isDropped ? <IconUndo size="md" /> : <IconX size="md" />,
      onPick: () => { states.toggleState(chosen, "dropped"); } },
    { id: "remove", label: chosen.length === 1 ? tw(REMOVE) : t("remove {n}…", { n: chosen.length }), key: firstKeyOf("assets", "remove"),
      icon: <IconTrash size="md" />, danger: true, onPick: () => states.setRemoving(chosen) },
  ];
}

// Several: the selection let go, the bar's x and escape in the menu (TODO 2026-12-22, 5).
function letGoRows(chosen: Entry[], { list }: Place): Row[] {
  if (chosen.length < 2) return [];
  return [{ id: "deselect", label: t("deselect"), key: firstKeyOf("assets", "clear"), icon: <IconX size="md" />,
    onPick: () => list.marked.bulk.onClear() }];
}

// The rows with a line between the parts.
function withLines(parts: Row[][]): MenuItem[] {
  return parts.filter((part) => part.length > 0).flatMap((part, at) => [
    ...(at > 0 ? ["divider" as const] : []),
    ...part.map(({ onPick: _onPick, ...row }) => row),
  ]);
}

type AssetMenuProps = Place & { at: { x: number; y: number }; onClose: () => void };

export function AssetMenu({ at, onClose, ...place }: AssetMenuProps): JSX.Element | null {
  const chosen = place.list.marked.bulk.items;
  const programs = useOpenIn({ kind: "library", id: chosen[0]?.id ?? "" }, chosen[0]?.file);
  if (!chosen.length) return null;
  const isOne = chosen.length === 1;
  const makes = place.handoffs.makesFor(chosen).map((row) => ({ ...row, label: isVerb(row.id) ? makeVerb(row.id) : row.label, group: isOne ? row.group : t("make from these {n}", { n: chosen.length }) }));
  const parts = [isOne ? openRows(chosen, place, programs) : [], isOne ? againRows(chosen, place) : [], makes, isOne ? [] : togetherRows(chosen, place),
    keepRows(chosen, place), letGoRows(chosen, place), awayRows(chosen, place)];
  const handlePick = (id: string) => {
    if (id.startsWith("open-in:")) programs.open(id.slice("open-in:".length));
    else if (id.startsWith("export:")) place.handoffs.exportAs(id.slice("export:".length) as ExportWay, chosen);
    else parts.flat().find((row) => row.id === id)?.onPick?.();
  };
  return <ContextMenu key={`${at.x},${at.y}`} at={at} label={isOne ? t("more for {name}", { name: assetWhat(chosen[0]) }) : t("selected images")}
    head={isOne ? null : tn(chosen.length, "{n} selected", "{n} selected")} items={withLines(parts)} onPick={handlePick} onClose={onClose} />;
}

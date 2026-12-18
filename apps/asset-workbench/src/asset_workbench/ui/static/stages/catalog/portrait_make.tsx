// make ▾ under a character's saved portrait (its details view, a base's or a variation's): the make
// list (shared/make_list.tsx), the same entries as a tile's menu, with the catalog's own lines.

import type { JSX } from "preact";
import { MenuButton } from "../../ui/menus.js";
import { useBanner } from "../../ui/banner.js";
import { makeItems, runMake } from "../../shared/make_list.js";
import type { MakeContext, MakeSubject } from "../../shared/make_list.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { linkThumb, useLibrary } from "./portrait.js";
import { missingCells } from "./cell_drawer.js";
import { openDirections } from "./directions.js";
import type { Act, CatalogData, Character, OpenSet } from "./state.js";

type MoveResult = { name: string };

// The sheet a move set made, opened in the build half of the open project.
export function useOpenSheet(onOpenSet?: OpenSet): (result: MoveResult, stage: string) => void {
  const showBanner = useBanner();
  return (result, stage) => { api.projects.list()
    .then((d) => {
      const here = (d.entries || []).find((e) => e.is_active);
      if (here && onOpenSet) onOpenSet({ project_path: here.path, set: result.name }, stage);
    })
    .catch((error: Error) => showBanner.error(error)); };
}

type PortraitMakeProps = { data: CatalogData; live: Character; owed: string[]; act: Act; onOpenSet?: OpenSet };

// The portrait as the make list reads it; one that is not a picture in assets has nothing to start from.
function portraitSubject(live: Character, byId: ReturnType<typeof useLibrary>["byId"]): MakeSubject {
  const ref = live.portrait ? live.portrait.ref : "";
  return { key: "library:" + ref, name: live.name, library: ref, step: "portrait", isPicture: true,
    seed: byId.get(ref)?.seed ?? null, thumb: linkThumb(live.portrait, byId, 320) };
}

// make ▾ under a saved portrait: the make list (shared/make_list.tsx), the same entries as a
// tile's menu, with the catalog's own lines under change view and make moves. A portrait that is
// not a picture in assets keeps the entries, disabled, with the why.
export function PortraitMake({ data, live, owed, act, onOpenSet }: PortraitMakeProps): JSX.Element {
  const showBanner = useBanner();
  const { byId } = useLibrary();
  const isInAssets = !!live.portrait && live.portrait.kind === "library" && live.portrait.ok !== false;
  const openSheet = useOpenSheet(onOpenSet);
  const refresh = () => { act(Promise.resolve(), null); };
  // The moves with sides to make from one they have; a character facing one way has none.
  const cells = live.directions > 1 ? missingCells(data, live) : null;
  const context: MakeContext = {
    directions: cells && { open: cells.length ? () => openDirections(cells[0].open) : null },
    character: { id: live.id, name: live.name, directions: live.directions, owed },
    blocked: isInAssets ? null : t("the portrait is not a picture in assets; link one from assets first"),
    hints: { ...(cells && cells.length ? { directions: cells.map((cell) => tn(cell.count, "{type}: {n} side", "{type}: {n} sides", { type: cell.type })).join(" · ") } : {}),
      rotate: t("the other sides of the portrait, as references"),
      moves: owed.length ? tn(owed.length, "{n} owed: {names}", "{n} owed: {names}", { names: owed.join(", ") }) : t("a clip per move, onto one sheet") },
    rotate: { onAdded: refresh },
    moves: { onOpen: openSheet, onClosed: refresh },
    recolour: { onMade: refresh },
  };
  const subjects = [portraitSubject(live, byId)];
  return <MenuButton caret className="grow" label={t("make")} title={t("make more from the portrait")} items={makeItems(subjects, context)}
    onPick={(id) => { runMake(id, subjects, context).catch((error) => showBanner.error(error)); }} />;
}

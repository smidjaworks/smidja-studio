// The ways on from a character's slot, the same on the reel's stage and on a sheet card (canvas
// AGq8XE5ZR9MD7tpmjruUWp). On a sheet card all of it is a right-click's menu, no buttons; on the reel's
// stage *edit* is a button of its own beside ⋯ (`SlotButtons`), the rest the menu under ⋯ or a
// right-click: the player, its frames in edit and in pick, its sheet, the scene step, the slot's
// drawer, another file. `useSlotMenu` holds the menu, the player and the assign dialog open over
// the view; `ways.over` draws them.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { IconArrowRight, IconBrush, IconChecklist, IconColumns, IconFolder, IconLayers, IconMore, IconPlay } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { ContextMenu } from "../../ui/menus.js";
import { underButton, useAssign } from "../../shared/assign_dialog.js";
import type { Point } from "../../shared/assign_dialog.js";
import { useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { SlotPlayer, sceneOf, setOf } from "./slot_player.js";
import type { SetWay } from "./slot_player.js";
import type { Act, CatalogAnimation, CatalogData, CatalogDrawer, Character, OpenSet } from "./state.js";

// One slot as the menu names it: whose anim type and direction, the row it has, and its name.
export type SlotAt = { typeId: string; direction: string; slot: CatalogAnimation | undefined; label: string };
type Shown = SlotAt & { at: Point };

type SlotMenuProps = {
  data: CatalogData;
  character: Character;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
};

// The steps a slot's frame set opens on, by the menu's row.
const STEP_OF: Record<string, string> = { edit: "edit", pick: "pick", sheet: "pack" };

function rowsOf(shown: SlotAt, byId: LibraryById, canOpenSets: boolean): MenuItem[] {
  const frames = setOf(shown.slot, byId);
  const scene = sceneOf(shown.slot, byId);
  const ofSet = { disabled: !frames.lineage, desc: frames.why || "" };
  return [
    { id: "play", label: t("open the player"), icon: <IconPlay size="md" /> },
    ...(canOpenSets ? [
      "divider" as const,
      { id: "edit", label: t("edit its frames →"), icon: <IconBrush size="md" />, ...ofSet },
      { id: "pick", label: t("pick its frames →"), icon: <IconChecklist size="md" />, disabled: !frames.lineage },
      { id: "sheet", label: t("open the sheet →"), icon: <IconColumns size="md" />, disabled: !frames.lineage },
      { id: "scene", label: t("open in the scene →"), icon: <IconLayers size="md" />, disabled: !scene.lineage, desc: scene.why || "" },
    ] : []),
    "divider",
    { id: "slot", label: t("open the slot"), icon: <IconArrowRight size="md" /> },
    { id: "assign", label: t("assign another file…"), icon: <IconFolder size="md" /> },
  ];
}

export function useSlotMenu({ data, character, act, open, onOpenSet }: SlotMenuProps) {
  const [menu, setMenu] = useState<Shown | null>(null);
  const [playing, setPlaying] = useState<SlotAt | null>(null);
  const { dialog, assign } = useAssign(act);
  const { byId } = useLibrary();
  const openSet = (way: SetWay, step: string) => { if (way.lineage && onOpenSet) onOpenSet(way.lineage, step); };
  const pick = (shown: SlotAt, id: string) => {
    if (id === "play") setPlaying(shown);
    else if (id === "scene") openSet(sceneOf(shown.slot, byId), "compose");
    else if (id === "slot") open({ kind: "cell", ownerId: character.id, typeId: shown.typeId });
    else if (id === "assign") assign({ character, animTypeId: shown.typeId, directions: [shown.direction] });
    else openSet(setOf(shown.slot, byId), STEP_OF[id]);
  };
  const over = (
    <>
      {dialog}
      {menu && <ContextMenu at={menu.at} label={menu.label} items={rowsOf(menu, byId, !!onOpenSet)} onPick={(id) => pick(menu, id)}
        onClose={() => setMenu(null)} />}
      {playing && <SlotPlayer data={data} character={character} typeId={playing.typeId} direction={playing.direction}
        act={act} open={open} onOpenSet={onOpenSet} onClose={() => setPlaying(null)} />}
    </>
  );
  return {
    over, assign, byId,
    play: setPlaying,
    // null while the page cannot open frame sets: nothing to offer then.
    edit: onOpenSet ? (shown: SlotAt) => pick(shown, "edit") : null,
    openMenu: (shown: SlotAt, at: Point) => setMenu({ ...shown, at }),
  };
}

export type SlotWays = ReturnType<typeof useSlotMenu>;

// The two buttons beside a slot: *edit*, greyed with the reason when its frame set is not known,
// and ⋯, the menu.
export function SlotButtons({ shown, ways, label }: { shown: SlotAt; ways: SlotWays; label?: string }): JSX.Element {
  const frames = setOf(shown.slot, ways.byId);
  const { edit } = ways;
  return (
    <span class="slot-buttons">
      {edit && <button type="button" class="btn tonal small" disabled={!frames.lineage} onClick={() => edit(shown)}
        title={frames.lineage ? t("open {set} in edit", { set: frames.lineage.set }) : frames.why}><IconBrush size="sm" /> {label ?? t("edit")}</button>}
      <IconButton icon={IconMore} label={t("more for {name}", { name: shown.label })} aria-haspopup="menu"
        onClick={(event) => ways.openMenu(shown, underButton(event))} />
    </span>
  );
}

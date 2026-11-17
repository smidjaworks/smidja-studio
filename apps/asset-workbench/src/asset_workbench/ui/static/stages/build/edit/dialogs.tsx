// What the edit stage opens over itself: the host's normalise dialog, recolour's "new set…", a right-click menu (the
// frame's, a tile's, a mark's or a layer's) and the "turn by…" dialog.

import type { JSX } from "preact";
import { ContextMenu, findItem } from "../../../ui/menus.js";
import { slotOf } from "./model/layout.js";
import { exportStore } from "./store.js";
import { layerMenu } from "./layer_menu.js";
import { TurnDialog } from "./transform_dialog.js";
import { RecolourDialog } from "./recolour_dialog.js";
import { recolourSets } from "./colour_acts.js";
import { batchOf } from "./editor_derived.js";
import type { EditMenu } from "./menus.js";
import type { MenuAsk } from "./frame_menus.js";
import type { Editor } from "./editor.js";
import type { Frame } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

type EditorProps = { editor: Editor };

// A layer row's menu: the layer, and the frames a clear lands on.
function layerMenuOf(e: Editor, id: string): EditMenu {
  const { store, checked, active, frame, work } = e;
  const slot = slotOf(store.layout, id);
  if (!slot) return { label: t("layer menu"), head: null, items: [] };
  const others = [...checked].filter((i) => i !== active);
  const { layering } = work;
  return layerMenu({
    slot, solo: e.solo === slot.id, canMerge: layering.canMerge(slot.id), canRemove: layering.canRemove(slot.id),
    checked: others.length, busy: e.busy,
  }, {
    ...layering,
    rename: (layerId) => e.setNameAsk({ id: layerId, n: Date.now() }),
    solo: (layerId) => e.setSolo((was) => (was === layerId ? null : layerId)),
    clearHere: (layerId) => { if (frame) layering.clear(layerId, [frame]); },
    clearChecked: (layerId) => layering.clear(layerId, [frame, ...others.map((i) => store.frames.get(i))].filter((f): f is Frame => !!f)),
  });
}

const menuOf = (e: Editor, menu: MenuAsk): EditMenu => (menu.on === "layer" ? layerMenuOf(e, menu.id) : e.work.menus.menuProps(menu));

type MenuProps = { editor: Editor; menu: MenuAsk };

function EditContextMenu({ editor: e, menu }: MenuProps): JSX.Element {
  const shown = menuOf(e, menu);
  const handlePick = (id: string) => {
    const item = findItem(menuOf(e, menu).items, id);
    if (item && "run" in item && typeof item.run === "function") item.run();
  };
  return <ContextMenu at={menu.at} label={shown.label} head={shown.head} items={shown.items} onClose={() => e.setMenu(null)} onPick={handlePick} />;
}

function Normalising({ editor: e }: EditorProps): JSX.Element | null {
  const { Normalise } = e;
  if (!e.normalising || !Normalise) return null;
  return <Normalise character={e.settings.character} standing={e.standing || null} frames={e.frames} revision={e.stage.revision}
    hands={() => exportStore(e.store)} busy={e.busy} onClose={() => e.setNormalising(false)} onKnobs={e.setCharacter}
    onNormalise={async (knobs) => {
      await e.work.actions.derive({ op: "normalise", normalise: knobs }, true);
      e.setNormalising(false);
    }} />;
}

// "recolour · new set…": which sets, under what name, with what besides.
function Recolouring({ editor: e }: EditorProps): JSX.Element | null {
  if (!e.recolouring || !e.colours.table) return null;
  return <RecolourDialog colours={e.colours} display={e.display.current} busy={e.busy} onClose={() => e.setRecolouring(false)}
    onMake={(name, sets, options) => recolourSets(e, name, sets, options)} />;
}

function Turning({ editor: e }: EditorProps): JSX.Element | null {
  const { turnAsk, frame, settings } = e;
  if (!turnAsk) return null;
  return <TurnDialog count={turnAsk.every ? e.frames.length : turnAsk.indices ? turnAsk.indices.length : batchOf(e).batchCount}
    choose={!!turnAsk.every} edges={settings.transform.edges} pixels={settings.transform.pixels}
    onClose={() => e.setTurnAsk(null)}
    onApply={(spec, knobs) => {
      e.setSettings({ transform: knobs });
      // From the frame's menu, on the selection as the keys would; from a tile's, on the frames it names.
      const on = turnAsk.every ? "every" : !turnAsk.indices && frame && frame.selection ? "selection" : "frame";
      e.work.transforming.apply(spec, on, turnAsk.indices || null, knobs);
    }} />;
}

export function EditDialogs({ editor: e }: EditorProps): JSX.Element {
  return (
    <>
      <Normalising editor={e} />
      <Recolouring editor={e} />
      {e.menu && <EditContextMenu editor={e} menu={e.menu} />}
      <Turning editor={e} />
    </>
  );
}

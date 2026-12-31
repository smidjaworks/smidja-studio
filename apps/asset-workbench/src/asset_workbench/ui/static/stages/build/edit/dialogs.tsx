// What the edit stage opens over itself: the host's normalise dialog, recolour's "new set…", "crop…", the
// name a take saved as a new set is given ("save as a new set…"), a right-click menu (the frame's, a
// tile's, a mark's or a layer's), the "turn by…" dialog and the ask before frames are removed.

import type { JSX } from "preact";
import { ContextMenu, findItem } from "../../../ui/menus.js";
import { slotOf } from "./model/layout.js";
import { exportStore } from "./store.js";
import { layerMenu } from "./layer_menu.js";
import { TurnDialog } from "./transform_dialog.js";
import { RemoveFramesDialog } from "./remove_frames_dialog.js";
import { removalNumber } from "./remove_frames.js";
import { RecolourDialog } from "./recolour_dialog.js";
import { CropDialog } from "./crop_dialog.js";
import { recolourSets } from "./colour_acts.js";
import { batchOf, shownUrl, thumbOf } from "./editor_derived.js";
import { newSetName } from "./editor_panel.js";
import { NameDialog } from "../../../shared/name_dialog.js";
import { SET_NAME_MAX } from "../../../shared/replace_set.js";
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
  return <Normalise character={e.settings.character} standing={e.standing || null} revision={e.stage.revision}
    pictureOf={(index, width) => shownUrl(e.store, index, width)}
    set={e.version ? e.version.set : null}
    hands={() => exportStore(e.store)} busy={e.busy} onClose={() => e.setNormalising(false)} onKnobs={e.setCharacter}
    next={e.version ? e.version.next : null}
    onNewSet={(knobs, goal) => {
      e.setNormalising(false);
      e.setNewSetAsk({ body: { op: "normalise", normalise: knobs }, name: newSetName(e, `h${goal}`) });
    }}
    onNormalise={async (knobs) => {
      await e.work.actions.derive({ op: "normalise", normalise: knobs }, true);
      e.setNormalising(false);
    }} />;
}

// "save as a new set…": the take's name asked for, then made as a set of its own through the host's
// derive (the set open now stays as it is); a refusal (a name taken) is said in the dialog.
function NewSetNaming({ editor: e }: EditorProps): JSX.Element | null {
  const ask = e.newSetAsk;
  if (!ask) return null;
  return <NameDialog title={t("save as a new set")} label={t("new set's name")} max={SET_NAME_MAX} value={ask.name} suggested yes={t("make the set")}
    onClose={() => e.setNewSetAsk(null)}
    onYes={(name) => e.work.actions.derive({ ...ask.body, into: "set", name }, true)}>
    <p class="hint">{t("the set open now stays as it is; the new one is made from it and opened")}</p>
  </NameDialog>;
}

// "recolour · new set…": which sets, under what name, with what besides.
function Recolouring({ editor: e }: EditorProps): JSX.Element | null {
  if (!e.recolouring || !e.colours.table) return null;
  return <RecolourDialog colours={e.colours} display={e.display.current} busy={e.busy} onClose={() => e.setRecolouring(false)}
    onMake={(name, sets, options) => recolourSets(e, name, sets, options)} />;
}

// "crop…": the set cut to one box, as its next version through the host's derive (or a new set, named).
function Cropping({ editor: e }: EditorProps): JSX.Element | null {
  const ask = e.cropAsk;
  if (!ask || !e.onDerive) return null;
  return <CropDialog ask={ask} set={e.version ? e.version.set : null} resample={e.settings.character.resample === "smooth" ? "smooth" : "nearest"} count={e.frames.length} checked={[...e.checked]}
    revision={e.stage.revision} pictureOf={(index, width) => shownUrl(e.store, index, width)} hands={() => exportStore(e.store)} busy={e.busy} onClose={() => e.setCropAsk(null)}
    onCrop={async (body) => {
      await e.work.actions.derive(body, true);
      e.setCropAsk(null);
    }}
    onNewSet={(body) => {
      e.setCropAsk(null);
      e.setNewSetAsk({ body, name: newSetName(e, "crop") });
    }} />;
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

// "remove frame 2 from <set>?": a tile's menu or Del on the filmstrip asked (remove_frames.ts).
function RemovingFrames({ editor: e }: EditorProps): JSX.Element | null {
  const { removeAsk, saveChoice } = e;
  if (!removeAsk || !saveChoice) return null;
  return <RemoveFramesDialog frames={e.frames} indices={removeAsk} thumbOf={(index) => thumbOf(e.store, index)} choice={saveChoice}
    saves={removalNumber(e.versions, saveChoice.next)} onRemove={() => e.work.menus.removeFrames(removeAsk)}
    onClose={() => e.setRemoveAsk(null)} />;
}

export function EditDialogs({ editor: e }: EditorProps): JSX.Element {
  return (
    <>
      <Normalising editor={e} />
      <Recolouring editor={e} />
      <Cropping editor={e} />
      <NewSetNaming editor={e} />
      {e.menu && <EditContextMenu editor={e} menu={e.menu} />}
      <Turning editor={e} />
      <RemovingFrames editor={e} />
    </>
  );
}

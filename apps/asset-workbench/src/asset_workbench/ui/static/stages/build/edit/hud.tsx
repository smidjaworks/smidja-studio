// The chips in the canvas's top-left corner: the frame's size and, while the size tab is open, the
// size a resize would give it, a hidden or soloed layer, the selection, the character's height, recolour's preview, and the pixel readout the
// pointer writes as it moves.

import type { JSX } from "preact";
import { IconX } from "../../../ui/icons.js";
import { percent } from "../sizes.js";
import { slotOf } from "./model/layout.js";
import type { Editor } from "./editor.js";
import { t, tn } from "../../../lib/i18n.js";
import { sizeText } from "../../../lib/format.js";
import { IconButton } from "../../../ui/icon_button.js";

const stop = (event: Event) => event.stopPropagation();

type HudProps = { editor: Editor; current: string };

// A hidden layer the tools paint on, and a layer shown on its own.
function LayerNotes({ editor: e, current }: HudProps): JSX.Element {
  const { store, solo } = e;
  const activeSlot = slotOf(store.layout, store.layout.active);
  const soloSlot = solo ? slotOf(store.layout, solo) : null;
  return (
    <>
      {activeSlot && !activeSlot.visible && current !== "hand" &&
        <span class="hud-chip layer-note warn" onPointerDown={stop}>
          {t("{name} is hidden; strokes won't show", { name: activeSlot.name })}
          <button type="button" class="hud-link" onClick={() => e.work.layering.toggle(activeSlot.id)}>{t("show it")}</button>
        </span>}
      {soloSlot &&
        <span class="hud-chip layer-note" onPointerDown={stop}>
          {t("showing only {name}", { name: soloSlot.name })}
          <button type="button" class="hud-link" onClick={() => e.setSolo(null)}>{t("show all")}</button>
        </span>}
    </>
  );
}

type EditorProps = { editor: Editor };

function SelectionChip({ editor: e }: EditorProps): JSX.Element {
  return (
    <span class="hud-chip selected" onPointerDown={stop}>
      <button type="button" class="sel-count" title={t("pixels selected on this frame; click for the selection tab")}
        onClick={() => e.showTab("selection")}>{t("{n} px selected", { n: e.frame ? e.frame.selectionCount : 0 })}</button>
      <IconButton icon={IconX} size="xs" look="deselect" label={t("deselect")} hint={t("deselect (ctrl+d)")} onClick={e.work.selecting.dropSelection} />
    </span>
  );
}

// How tall the character is in this frame, against the set's median; click for the guides.
function SizeChip({ editor: e }: EditorProps): JSX.Element | null {
  const here = e.survey && e.survey.frames[e.active];
  if (!here || !(here.height > 0)) return null;
  return (
    <button type="button" class={"hud-chip size-chip" + (here.off ? " warn" : "")}
      title={t("how tall the character is in this frame, against the set's median; click for the guides")}
      onPointerDown={stop} onClick={() => e.setSettings({ guides: !e.settings.guides })}>
      {t("character {n} px", { n: here.height })}{here.off ? " · " + t("{pct} of the set", { pct: percent(here.drift) }) : ""}
    </button>
  );
}

// A look in hand: the canvas shows what it would do, which the frames do not have yet.
function RecolourChip({ editor: e }: EditorProps): JSX.Element | null {
  const { colours } = e;
  if (!colours.paint) return null;
  const isShown = colours.isPreviewing && !colours.isBefore;
  return (
    <button type="button" class={"hud-chip recolour-chip" + (isShown ? " on" : "")} aria-pressed={isShown} onPointerDown={stop}
      title={t("the look in hand, shown on the canvas; click to turn the preview on or off, hold O for the frame as it is")}
      onClick={() => colours.setPreviewing(!colours.isPreviewing)}>
      {isShown ? t("recolour preview") : t("recolour preview off")}{colours.worn ? ` · ${colours.worn}` : ""}
    </button>
  );
}

// The canvas waiting would cut into the character: allowed, and said.
function CutChip({ editor: e }: EditorProps): JSX.Element | null {
  const { cuts, frameCount } = e.sizing;
  if (!cuts) return null;
  return <span class="hud-chip canvas-cuts">{frameCount > 1 ? t("cuts the character on {n} of {count}", { n: cuts, count: frameCount }) : t("cuts the character")}</span>;
}

// The strays on this frame, and those kept, while their tab is on screen.
function StrayChips({ editor: e }: EditorProps): JSX.Element | null {
  const { here } = e.strays;
  if (!here || !here.cut) return null;
  return (
    <>
      <span class="hud-chip">{tn(here.finds.length, "{n} stray", "{n} strays")}</span>
      {here.kept.length > 0 && <span class="hud-chip">{t("{n} kept", { n: here.kept.length })}</span>}
    </>
  );
}

export function HudChips({ editor: e, current }: HudProps): JSX.Element {
  const { frame, resizeInfo } = e;
  const to = resizeInfo && resizeInfo.to;
  const size = to ? sizeText(to[0], to[1]) : "";
  return (
    <div class="hud top-left">
      {frame && <span class="hud-chip">{sizeText(frame.width, frame.height)}</span>}
      {e.isSizeShown && size &&
        <button type="button" class="hud-chip saved-size" title={e.isResizePreview ? t("the size in the size tab; resize makes it") : t("the size every frame is saved at")}
          onPointerDown={stop} onClick={() => e.showTab("size")}>{e.isResizePreview ? t("preview {size}", { size }) : `→ ${size}`}</button>}
      <LayerNotes editor={e} current={current} />
      {frame && frame.selection && <SelectionChip editor={e} />}
      <SizeChip editor={e} />
      <CutChip editor={e} />
      <RecolourChip editor={e} />
      <StrayChips editor={e} />
      <span class="hud-chip readout" ref={e.readoutEl} style="visibility:hidden">
        <i class="readout-swatch" ref={e.readoutSwatch}></i><span ref={e.readoutText}></span>
      </span>
    </div>
  );
}

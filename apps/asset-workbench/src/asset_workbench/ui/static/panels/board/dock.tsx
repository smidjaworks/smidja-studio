// The board's dock (board add canvas 2026-10-26, D): one bar floating at the canvas' foot with what
// can be put on the board (each kind's adds, kinds.tsx), the model's makes ("talk to the board…";
// dock_makes.ts), then the zoom.
// The empty board's buttons are the same adds and makes (AddButtons).

import type { JSX } from "preact";
import { IconZoomIn, IconZoomOut } from "../../ui/icons.js";
import { ExperimentalMark } from "../../ui/experimental_mark.js";
import { dockMakes } from "./dock_makes.js";
import type { DockMake } from "./dock_makes.js";
import { knob } from "../../lib/knobs.js";
import { ADDS } from "./kinds.js";
import type { KindAdd } from "./kinds.js";
import { t, tw } from "../../lib/i18n.js";

const tipOf = (add: KindAdd): string => tw(add.desc) + (add.key ? ` · ${add.key}` : "");

type BoardDockProps = {
  onAdd: (id: string) => void;
  onMake: (id: DockMake["id"]) => void;
  zoom: number;
  onZoom: (factor: number) => void;
  onFit: () => void;
  canFit: boolean;
};

// onAdd(id) puts an add in the middle of the view; onMake(id) opens the chat.
export function BoardDock({ onAdd, onMake, zoom, onZoom, onFit, canFit }: BoardDockProps): JSX.Element {
  const step = () => knob<number>("canvas", "zoom_step");
  return (
    <div class="bd-dock">
      <div class="bd-dock-adds" role="toolbar" aria-label={t("add to the board")}>
        {ADDS.map((add) => <button key={add.id} type="button" class="bd-tool" title={tipOf(add)} onClick={() => onAdd(add.id)}>
          <add.icon size="md" />{tw(add.label)}</button>)}
        <span class="bd-dock-rule"></span>
        {dockMakes().map((make) => <button key={make.id} type="button" class="bd-tool" title={tw(make.desc)} onClick={() => onMake(make.id)}>
          <make.icon size="md" />{tw(make.label)}<ExperimentalMark item={make} size="icon" /></button>)}
      </div>
      <span class="bd-dock-rule"></span>
      <div class="bd-dock-zoom" role="group" aria-label={t("zoom")}>
        <button type="button" class="bd-tool icon" aria-label={t("zoom out")} title={t("zoom out")} onClick={() => onZoom(1 / step())}><IconZoomOut size="md" /></button>
        <span class="mono">{Math.round(zoom * 100)}%</span>
        <button type="button" class="bd-tool icon" aria-label={t("zoom in")} title={t("zoom in")} onClick={() => onZoom(step())}><IconZoomIn size="md" /></button>
        <button type="button" class="bd-tool" title={t("fit the board · F")} disabled={!canFit} onClick={onFit}>{t("fit")}</button>
      </div>
    </div>
  );
}

type AddButtonsProps = { onAdd: (id: string) => void; onMake: (id: DockMake["id"]) => void };

// The empty board's buttons: the dock's adds, then the model's makes ("talk to the board…") as the
// filled button, with what it does for a board that holds nothing yet. No make is on: only the adds.
export function AddButtons({ onAdd, onMake }: AddButtonsProps): JSX.Element {
  const makes = dockMakes();
  return (
    <>
      <span class="bd-empty-actions">
        {ADDS.map((add) => <button key={add.id} type="button" class="btn tonal" title={tipOf(add)} onClick={() => onAdd(add.id)}>
          <add.icon size="md" />{tw(add.label)}</button>)}
        {makes.map((make) => <button key={make.id} type="button" class="btn filled" title={tw(make.desc)} onClick={() => onMake(make.id)}>
          <make.icon size="md" />{tw(make.label)}</button>)}
      </span>
      {makes.length > 0 && <span class="hint">{t("talk to the board: say what the game is about, and its model starts the board with a few notes and a palette")}</span>}
    </>
  );
}

// The board's dock (board add canvas 2026-10-26, D): one bar floating at the canvas' foot with what
// can be put on the board (each kind's adds, kinds.tsx), then the zoom, then the chat's button
// (chat_entry.ts; pressed while the chat shows): the chat is a sheet at the foot, where the dock is.
// The empty board's buttons are the same adds, then the chat (AddButtons; chat_entry.ts).

import type { JSX } from "preact";
import { IconExpand, IconZoomIn, IconZoomOut } from "../../ui/icons.js";
import { ExperimentalMark } from "../../ui/experimental_mark.js";
import { chatEntry } from "./chat_entry.js";
import { keyOf } from "../../lib/keymap.js";
import { knob } from "../../lib/knobs.js";
import { ADDS } from "./kinds.js";
import type { KindAdd } from "./kinds.js";
import { t, tw } from "../../lib/i18n.js";

const tipOf = (add: KindAdd): string => tw(add.desc) + (add.key ? ` · ${add.key}` : "");

type BoardDockProps = {
  onAdd: (id: string) => void;
  zoom: number;
  onZoom: (factor: number) => void;
  onFit: () => void;
  canFit: boolean;
  // The chat: whether it shows, and the press that opens or closes it (undocking a pinned one).
  chat: { isShown: boolean; onToggle: () => void };
};

// onAdd(id) puts an add in the middle of the view.
export function BoardDock({ onAdd, zoom, onZoom, onFit, canFit, chat }: BoardDockProps): JSX.Element {
  const step = () => knob<number>("canvas", "zoom_step");
  const entry = chatEntry();
  return (
    <div class="bd-dock">
      <div class="bd-dock-adds" role="toolbar" aria-label={t("add to the board")}>
        {ADDS.map((add) => <button key={add.id} type="button" class="bd-tool" title={tipOf(add)} onClick={() => onAdd(add.id)}>
          <add.icon size="md" />{tw(add.label)}</button>)}
      </div>
      <span class="bd-dock-rule"></span>
      <div class="bd-dock-zoom" role="group" aria-label={t("zoom")}>
        <button type="button" class="bd-tool icon" aria-label={t("zoom out")} title={t("zoom out")} onClick={() => onZoom(1 / step())}><IconZoomOut size="md" /></button>
        <span class="mono">{Math.round(zoom * 100)}%</span>
        <button type="button" class="bd-tool icon" aria-label={t("zoom in")} title={t("zoom in")} onClick={() => onZoom(step())}><IconZoomIn size="md" /></button>
        <button type="button" class="bd-tool icon" aria-label={t("fit the board")} title={t("fit the board · F")} disabled={!canFit} onClick={onFit}><IconExpand size="md" /></button>
      </div>
      {entry && <>
        <span class="bd-dock-rule"></span>
        <button type="button" class="bd-tool icon bd-chat-btn" aria-pressed={chat.isShown} aria-label={tw(entry.label)}
          title={`${tw(entry.desc)} · ${keyOf("board", "chat")}`} onClick={chat.onToggle}>
          <entry.icon size="md" /><ExperimentalMark item={entry} size="icon" /></button>
      </>}
    </div>
  );
}

type AddButtonsProps = { onAdd: (id: string) => void; onChat: () => void };

// The empty board's buttons: the dock's adds, then the chat ("talk to the board…") as the filled
// button, with what it does for a board that holds nothing yet. The chat off: only the adds.
export function AddButtons({ onAdd, onChat }: AddButtonsProps): JSX.Element {
  const chat = chatEntry();
  return (
    <>
      <span class="bd-empty-actions">
        {ADDS.map((add) => <button key={add.id} type="button" class="btn tonal" title={tipOf(add)} onClick={() => onAdd(add.id)}>
          <add.icon size="md" />{tw(add.label)}</button>)}
        {chat && <button type="button" class="btn filled" title={tw(chat.desc)} onClick={onChat}>
          <chat.icon size="md" />{tw(chat.label)}</button>}
      </span>
      {chat && <span class="hint">{t("talk to the board: say what the game is about, and its model starts the board with a few notes and a palette")}</span>}
    </>
  );
}

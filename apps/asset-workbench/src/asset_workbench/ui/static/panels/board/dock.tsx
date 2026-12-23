// The board's dock (board add canvas 2026-10-26, D): one bar floating at the canvas' foot with what
// can be put on the board (each kind's adds, kinds.tsx; what is kept is one *add…*, which opens the
// shelf beside the board, shelf.tsx), then the chat's button with its label
// (chat_entry.ts; pressed while the chat shows), then the zoom: the chat is a sheet at the foot, where
// the dock is.
// The empty board's buttons are the same adds, then the chat (AddButtons; chat_entry.ts).

import type { JSX } from "preact";
import { IconExpand, IconZoomIn, IconZoomOut } from "../../ui/icons.js";
import { ExperimentalMark } from "../../ui/experimental_mark.js";
import { chatEntry } from "./chat_entry.js";
import { keyOf, withKey } from "../../lib/keymap.js";
import { knob } from "../../lib/knobs.js";
import { ADD_KEPT, DOCK_ADDS } from "./kinds.js";
import type { KindAdd } from "./kinds.js";
import { t, tw } from "../../lib/i18n.js";
import { IconButton } from "../../ui/icon_button.js";

const tipOf = (add: KindAdd): string => withKey(tw(add.desc), add.key ?? "");

type BoardDockProps = {
  onAdd: (id: string) => void;
  zoom: number;
  onZoom: (factor: number) => void;
  onFit: () => void;
  canFit: boolean;
  // Whether the shelf shows: its button is pressed.
  isShelfOpen: boolean;
  // The chat: whether it shows, and the press that opens or closes it (undocking a pinned one).
  chat: { isShown: boolean; onToggle: () => void };
};

// onAdd(id) puts an add in free space near the middle of the view.
export function BoardDock({ onAdd, zoom, onZoom, onFit, canFit, isShelfOpen, chat }: BoardDockProps): JSX.Element {
  const step = () => knob<number>("canvas", "zoom_step");
  const entry = chatEntry();
  return (
    <div class="bd-dock">
      <div class="bd-dock-adds" role="toolbar" aria-label={t("add to the board")}>
        {DOCK_ADDS.map((add) => <button key={add.id} type="button" class="bd-tool" title={tipOf(add)} aria-pressed={add.id === ADD_KEPT.id ? isShelfOpen : undefined} onClick={() => onAdd(add.id)}>
          <add.icon size="md" />{tw(add.label)}</button>)}
      </div>
      {entry && <button type="button" class="bd-tool bd-chat-btn" aria-pressed={chat.isShown}
        title={withKey(tw(entry.desc), keyOf("board", "chat"))} onClick={chat.onToggle}>
        <entry.icon size="md" />{tw(entry.label)}<ExperimentalMark item={entry} size="icon" /></button>}
      <span class="bd-dock-rule"></span>
      <div class="bd-dock-zoom" role="group" aria-label={t("zoom")}>
        <IconButton icon={IconZoomOut} look="bd-tool icon" label={t("zoom out")} onClick={() => onZoom(1 / step())} />
        <span class="mono">{Math.round(zoom * 100)}%</span>
        <IconButton icon={IconZoomIn} look="bd-tool icon" label={t("zoom in")} onClick={() => onZoom(step())} />
        <IconButton icon={IconExpand} look="bd-tool icon" label={t("fit the board")} hint={withKey(t("fit the board"), keyOf("board", "fit"))} disabled={!canFit} onClick={onFit} />
      </div>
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
        {DOCK_ADDS.map((add) => <button key={add.id} type="button" class="btn tonal" title={tipOf(add)} onClick={() => onAdd(add.id)}>
          <add.icon size="md" />{tw(add.label)}</button>)}
        {chat && <button type="button" class="btn filled" title={tw(chat.desc)} onClick={onChat}>
          <chat.icon size="md" />{tw(chat.label)}</button>}
      </span>
      {chat && <span class="hint">{t("talk to the board: say what the game is about, and its model starts the board with a few notes and a palette")}</span>}
    </>
  );
}

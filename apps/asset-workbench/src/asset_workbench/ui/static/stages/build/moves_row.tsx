// A move's row on make moves' first step (moves_ask.tsx): chosen, its name, its length, how it
// moves; unfolded (make from canvas 2026-11-15, 3A), the whole text its clip is asked with and
// what the clip should not show.

import type { JSX } from "preact";
import { Check, Segmented } from "../../ui/toggles.js";
import { TextArea } from "../../ui/fields.js";
import { SentText } from "../../ui/sent_text.js";
import { IconChevronDown, IconChevronRight } from "../../ui/icons.js";
import { t } from "../../lib/i18n.js";
import { LENGTHS, MAX_SENT } from "./moves_model.js";
import type { AnimType } from "./moves_model.js";
import type { Ask } from "./moves_ask.js";

type RowProps = { type: AnimType; ask: Ask };

// The chevron that unfolds a row to what is sent for it.
function SentFold({ type, ask }: RowProps): JSX.Element {
  const isOpen = !!ask.row(type.id).open;
  const words = isOpen ? t("fold what is sent for {move}", { move: type.name }) : t("show what is sent for {move}", { move: type.name });
  return (
    <button type="button" class="icon-btn move-fold" aria-expanded={isOpen} aria-label={words} title={words}
      onClick={() => ask.setRow(type.id, { open: !isOpen })}>
      {isOpen ? <IconChevronDown size="sm" /> : <IconChevronRight size="sm" />}
    </button>
  );
}

// What is sent for a move, whole, and what its clip should not show (a pipeline with a
// negative prompt only).
function MoveSent({ type, ask }: RowProps): JSX.Element {
  const row = ask.row(type.id);
  return (
    <div class="move-sent">
      <SentText title={t("what is sent · {move}", { move: type.name })} composed={ask.sent(type.id)} own={row.sent}
        maxLength={MAX_SENT} onOwn={(sent) => ask.setRow(type.id, { sent })}
        hint={t("the character, how it moves and the ticks, as one text · yours once you change it")} />
      {ask.negative && <div class="rot-field"><span class="sent-text-cap">{t("not wanted")}</span>
        <TextArea bare rows={2} label={t("not wanted in {move}", { move: type.name })} value={row.unwanted || ""}
          placeholder={ask.negative.value} onInput={(e) => ask.setRow(type.id, { unwanted: e.currentTarget.value })} /></div>}
    </div>
  );
}

export function MoveRowLine({ type, ask }: RowProps): JSX.Element {
  const row = ask.row(type.id);
  return (
    <div role="listitem" class={"move-item" + (row.on ? "" : " off") + (row.open ? " open" : "")}>
      <div class="move-row">
        <Check ariaLabel={type.name} checked={row.on}
          // Check's change comes from its checkbox
          onChange={(e) => ask.setRow(type.id, { on: (e.currentTarget as HTMLInputElement).checked })} />
        <span class="move-name"><b>{type.name}</b><span>{type.loops ? t("loops") : t("once")}</span></span>
        {ask.isLengthy
          ? <Segmented className="move-length" label={t("{move} length", { move: type.name })} value={row.length}
              onChange={(length: number) => ask.setRow(type.id, { length })} options={LENGTHS.map((count) => [count, `${count} s`])} />
          : <span class="hint">{t("the pipeline's length")}</span>}
        <TextArea bare rows={1} label={t("how {move} moves", { move: type.name })} value={row.text}
          onInput={(e) => ask.setRow(type.id, { text: e.currentTarget.value })} />
        <SentFold type={type} ask={ask} />
      </div>
      {row.open && <MoveSent type={type} ask={ask} />}
    </div>
  );
}

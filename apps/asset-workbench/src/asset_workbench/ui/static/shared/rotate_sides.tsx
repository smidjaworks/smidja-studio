// Change view's sides (change view canvas, C2a): the direction pad round a small thumb of the
// picture and, beside it, a row per chosen side with its own words (left empty, the side's own
// are sent: rotate_model.ts `instructionOf`) and an × that leaves it out; *another direction…*
// adds one more row, a direction named by hand.

import type { JSX } from "preact";
import { TextField } from "../ui/fields.js";
import { IconButton } from "../ui/icon_button.js";
import { IconPlus, IconX } from "../ui/icons.js";
import { t, tn } from "../lib/i18n.js";
import { DirectionArrow, DirectionPad } from "./direction_pad.js";
import { Thumb } from "./thumb.js";
import { SIDES } from "./views.js";
import { AT, OTHER, hasOtherRow, rowsOf, sideText, toggledSide, withWords, withoutOther, wordsOf } from "./rotate_model.js";
import type { Rotate } from "./rotate_dialog.js";

type SidesProps = { rotate: Rotate };
type RowProps = { rotate: Rotate; id: string };

const PAD_SIDES = SIDES.map((side) => ({ id: side.id, text: side.text, at: AT[side.id] }));

function LeaveOut({ name, onClick }: { name: string; onClick: () => void }): JSX.Element {
  const label = t("leave {side} out", { side: name });
  return <IconButton icon={IconX} size="sm" label={label} onClick={onClick} />;
}

// The longest words one side is asked with.
const SIDE_WORDS_MAX = 400;

// A chosen side: its arrow and name, its own words, and the × that leaves it out.
function SideRow({ rotate, id }: RowProps): JSX.Element {
  const { session, update } = rotate;
  const name = sideText(id);
  return (
    <div class="rot-row">
      <span class="rot-row-name"><DirectionArrow at={AT[id]} size="sm" />{name}</span>
      <TextField bare ariaLabel={t("{side} · what to ask for", { side: name })} value={wordsOf(session, id)} maxLength={SIDE_WORDS_MAX}
        placeholder={t("the {side} view of the same character", { side: name })}
        onInput={(event) => { const words = event.currentTarget.value; update((now) => withWords(now, id, words)); }} />
      <LeaveOut name={name} onClick={() => update((now) => toggledSide(now, id))} />
    </div>
  );
}

// The direction written by hand: its name, then its own words (left empty, the name is the view).
function OtherRow({ rotate }: SidesProps): JSX.Element {
  const { session, update } = rotate;
  return (
    <div class="rot-row other">
      <TextField bare autoFocus ariaLabel={t("other direction")} value={session.other} maxLength={SIDE_WORDS_MAX}
        placeholder={t("e.g. seen from above, looking down")} onInput={(event) => update({ other: event.currentTarget.value })} />
      <TextField bare ariaLabel={t("{side} · what to ask for", { side: t("other") })} value={wordsOf(session, OTHER)} maxLength={SIDE_WORDS_MAX}
        placeholder={t("the same character, seen that way")}
        onInput={(event) => { const words = event.currentTarget.value; update((now) => withWords(now, OTHER, words)); }} />
      <LeaveOut name={t("other")} onClick={() => update(withoutOther)} />
    </div>
  );
}

// A row per chosen side, in the pad's order, then the direction written by hand or the button that adds it.
function SideRows({ rotate }: SidesProps): JSX.Element {
  const { session, update } = rotate;
  const rows = rowsOf(session);
  return (
    <div class="field rot-rows">
      <span>{t("what to ask for, side by side · left empty, the side's own words are sent")}</span>
      {!rows.length && !hasOtherRow(session) && <p class="hint">{t("choose the sides to render on the pad; each one chosen gets a row here")}</p>}
      {rows.map((id) => <SideRow key={id} rotate={rotate} id={id} />)}
      {hasOtherRow(session) ? <OtherRow rotate={rotate} />
        : <button type="button" class="btn text rot-more" onClick={() => update({ hasOther: true })}><IconPlus size="sm" />{t("another direction…")}</button>}
    </div>
  );
}

// The pad with its caption, and the rows beside it.
export function RotateSides({ rotate }: SidesProps): JSX.Element {
  const { session, source, update } = rotate;
  return (
    <div class="rot-sides">
      <div class="field rot-pad">
        <span>{`${t("sides to render")} · ${tn(session.chosen.length, "{n} chosen", "{n} chosen")}`}</span>
        <DirectionPad label={t("directions")} sides={PAD_SIDES} chosen={session.chosen} here={session.faces}
          onToggle={(id) => update((now) => toggledSide(now, id))} centre={<Thumb src={source.thumb} alt="" lazy={false} />} />
      </div>
      <SideRows rotate={rotate} />
    </div>
  );
}

// The pick step's band on a set just made from a clip (pick from a clip canvas 2026-11-22, P1):
// one line under the set bar saying what was made and from what, with the ways on. *change the
// range…* removes the set and goes back to the clip, open, to set its range again; *remove <set>*
// removes it and goes back to where the person was; *or a new version of <set>* (one per set made
// from the same clip before) removes it and opens that set, whose picks are its next version. The
// note (shared/clip_pick.ts) goes once the picks are saved, or the band is dismissed.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { IconX } from "../../ui/icons.js";
import { t, tn, tx } from "../../lib/i18n.js";
import { holdClipPick } from "../../shared/clip_pick.js";
import type { ClipPick, PlaceBack } from "../../shared/clip_pick.js";

type ClipBandProps = {
  note: ClipPick;
  // Back to a place (the assets), once the set is gone.
  onBack: (back: PlaceBack) => void;
  // The sets read again, once another one is open.
  onOpened: () => void;
};

// The set made goes; then back, or on to the set named.
function useBandActions({ note, onBack, onOpened }: ClipBandProps) {
  const action = useAction();
  const drop = () => api.build.remove(note.set).then(() => { holdClipPick(null); });
  const back = (to: PlaceBack) => action.run(() => drop().then(() => onBack(to)));
  const into = (name: string) => action.run(() => drop().then(() => api.build.open(name)),
    { say: t("opened {name}; the picks you save are its next version", { name }), onDone: onOpened });
  return { busy: action.busy, back, into };
}

// What was made: the set, the clip's frames it holds, and what to do.
function MadeLine({ note }: { note: ClipPick }): JSX.Element {
  const params = { name: <b>{note.set}</b>, range: <span class="mono">{note.range}</span>,
    count: tn(note.frames, "{n} frame", "{n} frames") };
  return <span class="clip-band-text">{note.range
    ? tx("made {name} from frames {range} of the clip, {count}. Keep the ones you want.", params)
    : tx("made {name} from the clip, {count}. Keep the ones you want.", params)}</span>;
}

export function ClipPickBand(props: ClipBandProps): JSX.Element {
  const { note } = props;
  const { busy, back, into } = useBandActions(props);
  return (
    <div class="clip-band" role="status">
      <MadeLine note={note} />
      <button type="button" class="btn text small" disabled={busy} title={t("removes {name} and opens the clip, to set its range again", { name: note.set })}
        onClick={() => back(note.again)}>{t("change the range…")}</button>
      <button type="button" class="btn text small" disabled={busy} onClick={() => back(note.back)}>
        {t("remove {name}", { name: note.set })}</button>
      {note.earlier.map((each) => <button key={each} type="button" class="btn text small" disabled={busy}
        title={t("removes {name} and picks from {set}'s own frames instead", { name: note.set, set: each })}
        onClick={() => into(each)}>{t("or a new version of {name}", { name: each })}</button>)}
      <button type="button" class="icon-btn" aria-label={t("dismiss")} title={t("dismiss")} disabled={busy}
        onClick={() => holdClipPick(null)}><IconX size="sm" /></button>
    </div>
  );
}

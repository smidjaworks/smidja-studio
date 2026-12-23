// The sounds of a shelf (shelf.tsx): the tracks kept in assets as rows to listen to, each a name over
// the shared `TrackLine` (play, its waveform, its length) with *add* at its end. A row is dragged
// onto the canvas as a picture's tile is. It searches the name, the caption and the tags, and shows
// all of them, the sung, the instrumental or the starred.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { joined } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { CouldNotLoad, EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { TextField } from "../ui/fields.js";
import { IconVolume } from "../ui/icons.js";
import { Segmented } from "../ui/toggles.js";
import { applyFilter } from "./filter_bar.js";
import { mediaOf } from "./pipeline_kind.js";
import { nameOf, ofLibrary } from "./picker_model.js";
import type { PickerItem } from "./picker_model.js";
import { isRepeat } from "./shelf.js";
import { holds } from "./shelf_drag.js";
import { isSung } from "./song.js";
import { TrackLine } from "./track_player.js";
import { t } from "../lib/i18n.js";

type Show = "all" | "sung" | "instrumental" | "starred";

// A track's lyrics are a field PickerItem leaves undeclared (unknown), hence the cast.
const hasSong = (item: PickerItem): boolean => isSung(item.lyrics as string | undefined);
const SHOWS: Record<Show, (item: PickerItem) => boolean> = {
  all: () => true, sung: hasSong, instrumental: (item) => !hasSong(item), starred: (item) => !!item.starred,
};

const readSounds = () => api.library.list()
  .then((answer) => ofLibrary(answer.entries.filter((entry) => entry.exists !== false)).filter((item) => mediaOf(item) === "audio"));

const counted = (label: string, n: number): JSX.Element => <>{label} <span class="mono">{n}</span></>;

function SoundShow({ sounds, show, onShow }: { sounds: PickerItem[]; show: Show; onShow: (show: Show) => void }): JSX.Element {
  const labels: [Show, string][] = [["all", t("all")], ["sung", t("sung")], ["instrumental", t("instrumental")], ["starred", t("starred")]];
  return <Segmented label={t("show")} value={show} onChange={onShow}
    options={labels.map(([value, label]) => ({ value, label: counted(label, sounds.filter(SHOWS[value]).length) }))} />;
}

type SoundRowProps = { item: PickerItem; isHere: boolean; onAdd: () => void };

function SoundRow({ item, isHere, onAdd }: SoundRowProps): JSX.Element {
  const name = nameOf(item);
  const facts = joined(hasSong(item) ? t("sung") : t("instrumental"), isHere && t("on this board"));
  return (
    <li class="shelf-sound" draggable onDragStart={holds({ what: "sound", kind: item.from, id: item.id })}>
      <span class="shelf-sound-head"><b class="shelf-sound-name" title={item.prompt || name}>{name}</b><span class="hint">{facts}</span></span>
      <span class="shelf-sound-line">
        <TrackLine id={"shelf-" + item.id} src={api.library.imageUrl(item.id)} label={name} />
        <button type="button" class="btn tonal small" aria-label={t("add {name}", { name })}
          onClick={(event) => { if (!isRepeat(event)) onAdd(); }}>{t("add")}</button>
      </span>
    </li>
  );
}

type ShelfSoundsProps = { isHere: (id: string) => boolean; onAdd: (item: PickerItem) => void };

export function ShelfSounds({ isHere, onAdd }: ShelfSoundsProps): JSX.Element {
  const read = useAnswer(readSounds, []);
  const [text, setText] = useState("");
  const [show, setShow] = useState<Show>("all");
  const sounds = read.answer;
  if (read.error && !sounds) return <CouldNotLoad inline title={t("could not read the sounds")} error={read.error} onRetry={read.reload} />;
  if (!sounds) return <Loading inline>{t("reading the sounds…")}</Loading>;
  if (!sounds.length) {
    return <EmptyState inline icon={IconVolume}
      title={t("no sounds kept in assets yet; keep a track made on an audio pipeline, or add sound files there")} />;
  }
  const shown = applyFilter(sounds.filter(SHOWS[show]), { starredOnly: false, tags: [], text });
  return (
    <>
      <TextField bare type="search" ariaLabel={t("find by name, caption or tag")} placeholder={t("find by name, caption or tag")}
        value={text} onInput={(event) => setText(event.currentTarget.value)} />
      <SoundShow sounds={sounds} show={show} onShow={setShow} />
      {shown.length === 0
        ? <NoMatch inline title={t("no sound matches")} onClear={() => { setText(""); setShow("all"); }} />
        : <ul class="shelf-sounds">{shown.map((item) => <SoundRow key={item.key} item={item} isHere={isHere(item.id)} onAdd={() => onAdd(item)} />)}</ul>}
    </>
  );
}

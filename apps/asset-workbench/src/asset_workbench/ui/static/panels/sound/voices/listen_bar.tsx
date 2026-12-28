// *ListenBar* (voices canvas 2026-12-27): a dialog's lines heard in order, one bar docked where the
// selection bar docks. A line with no take in use is passed over. The one before, pause, the next;
// which line it is, how far along, and an x that ends it.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import * as api from "../../../lib/api.js";
import { playText } from "../../../lib/format.js";
import { t } from "../../../lib/i18n.js";
import { PlayButton } from "../../../shared/play_controls.js";
import { useAudio } from "../../../shared/track_audio.js";
import { IconButton } from "../../../ui/icon_button.js";
import { IconChevronLeft, IconChevronRight, IconX } from "../../../ui/icons.js";
import { ProgressBar } from "../../../ui/progress_bar.js";
import type { Line, Take } from "./model.js";

export type Heard = { line: Line; take: Take };

// The lines with a take in use, each with the first of them.
export const heardIn = (lines: ReadonlyArray<Line>): Heard[] => lines.flatMap((line) => {
  const take = line.takes.find((each) => each.picked && !each.dropped);
  return take ? [{ line, take }] : [];
});

// The pane follows what is heard, but not while a line is being written in it.
const isWritingLine = (): boolean => !!document.activeElement?.matches(".line-pane input, .line-pane textarea");

type ListenBarProps = { heard: Heard[]; nameOf: (characterId: string) => string; onClose: () => void; onLine: (id: string) => void };

export function ListenBar({ heard, nameOf, onClose, onLine }: ListenBarProps): JSX.Element {
  const [at, setAt] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audio = useAudio(audioRef, { canLoop: false });
  const { line, take } = heard[at];
  const total = heard.reduce((sum, each) => sum + each.take.seconds, 0);
  const past = heard.slice(0, at).reduce((sum, each) => sum + each.take.seconds, 0) + audio.state.at;
  useEffect(() => {
    if (!isWritingLine()) onLine(line.id);
    audioRef.current?.play().catch(() => {}); // one it cannot play goes on to the next (onError)
  }, [take.id]);
  const goTo = (next: number): void => { if (next >= heard.length) onClose(); else if (next >= 0) setAt(next); };
  return (
    <div class="bulk" role="group" aria-label={t("listening")}><div class="bulk-row listen-bar">
      <audio ref={audioRef} src={api.voices.takeUrl(take.id)} onEnded={() => goTo(at + 1)} onError={() => goTo(at + 1)}></audio>
      <IconButton icon={IconChevronLeft} label={t("the line before")} disabled={at === 0} onClick={() => goTo(at - 1)} />
      <PlayButton small isPlaying={audio.state.isPlaying} onToggle={audio.toggle} />
      <IconButton icon={IconChevronRight} label={t("the next line")} disabled={at === heard.length - 1} onClick={() => goTo(at + 1)} />
      <b>{t("line {n} of {count}", { n: at + 1, count: heard.length })}</b>
      <span class="hint one-line">{nameOf(line.character_id)} · {line.words}</span>
      <ProgressBar percent={total ? (past / total) * 100 : 0} label={t("how far")} />
      <span class="hint mono">{playText(past)} / {playText(total)}</span>
      <IconButton icon={IconX} label={t("stop listening")} onClick={onClose} />
    </div></div>
  );
}

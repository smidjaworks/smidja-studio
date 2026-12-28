// *ListenBar* (voices canvas 2026-12-27): a dialog's lines, or an action's sounds, heard in order, one
// bar docked where the selection bar docks. The one before, pause, the next; which it is, how far
// along, and an x that ends it.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { trackText } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { PlayButton } from "../../shared/play_controls.js";
import { useAudio } from "../../shared/track_audio.js";
import type { AudioState } from "../../shared/track_audio.js";
import { IconButton } from "../../ui/icon_button.js";
import { IconChevronLeft, IconChevronRight, IconX } from "../../ui/icons.js";
import { ProgressBar } from "../../ui/progress_bar.js";

// One to hear: its row, its file, how long it is where that is known, and what it says of itself.
export type Heard = { row: string; key: string; src: string; seconds: number | null; words: string };
// Heard in order; `press` tells one press of *play* from the next, of the same ones too.
export type Hearing = { heard: Heard[]; press: number };

export type ListenWords = { nth: (n: number, count: number) => string; before: string; next: string };

// The pane follows what is heard, but not while something is being written in it.
const isWriting = (): boolean => !!document.activeElement?.matches(".line-pane input, .line-pane textarea");

// How far along: in seconds of the whole while every length is known, else of the one heard.
function along(heard: Heard[], at: number, { at: now, length }: AudioState): { percent: number; past: number; total: number } {
  const lengths = heard.map((each) => each.seconds);
  if (lengths.every((seconds): seconds is number => seconds !== null)) {
    const sum = (part: number[]): number => part.reduce((total, seconds) => total + seconds, 0);
    const total = sum(lengths);
    const past = sum(lengths.slice(0, at)) + now;
    return { percent: total ? (past / total) * 100 : 0, past, total };
  }
  const total = Number.isFinite(length) ? length : 0;
  return { percent: ((at + (total ? now / total : 0)) / heard.length) * 100, past: now, total };
}

type ListenBarProps = { heard: Heard[]; words: ListenWords; onClose: () => void; onRow: (id: string) => void };

export function ListenBar({ heard, words, onClose, onRow }: ListenBarProps): JSX.Element {
  const [at, setAt] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audio = useAudio(audioRef, { canLoop: false });
  const now = heard[at];
  const { percent, past, total } = along(heard, at, audio.state);
  useEffect(() => {
    if (!isWriting()) onRow(now.row);
    audioRef.current?.play().catch(() => {}); // one it cannot play goes on to the next (onError)
  }, [now.key]);
  const goTo = (next: number): void => { if (next >= heard.length) onClose(); else if (next >= 0) setAt(next); };
  return (
    <div class="bulk" role="group" aria-label={t("listening")}><div class="bulk-row listen-bar">
      <audio ref={audioRef} src={now.src} onEnded={() => goTo(at + 1)} onError={() => goTo(at + 1)}></audio>
      <IconButton icon={IconChevronLeft} label={words.before} disabled={at === 0} onClick={() => goTo(at - 1)} />
      <PlayButton small isPlaying={audio.state.isPlaying} onToggle={audio.toggle} />
      <IconButton icon={IconChevronRight} label={words.next} disabled={at === heard.length - 1} onClick={() => goTo(at + 1)} />
      <b>{words.nth(at + 1, heard.length)}</b>
      <span class="hint one-line">{now.words}</span>
      <ProgressBar percent={percent} label={t("how far")} />
      <span class="hint mono">{trackText(past, total)} / {trackText(total)}</span>
      <IconButton icon={IconX} label={t("stop listening")} onClick={onClose} />
    </div></div>
  );
}

export function useHearing() {
  const [hearing, setHearing] = useState<Hearing | null>(null);
  return {
    hearing,
    hear: (heard: Heard[]): void => setHearing((now: Hearing | null) => (heard.length ? { heard, press: (now?.press ?? 0) + 1 } : null)),
    stopHearing: (): void => setHearing(null),
  };
}

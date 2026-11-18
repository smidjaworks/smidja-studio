// A frame set opened in place (build places rethink canvas 2026-11-17, O): a band under its row,
// so the grid stays in view. It plays the set, its version is chosen in a `VersionSelect` (a choice
// shows that version's frames; *make it the current* on an older one), the frames are a strip, and the
// ways on: open in edit, the full viewer, rename, remove. Enter opens and closes it.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { usePlayer } from "../../lib/player.js";
import { Transport } from "../../shared/anim_play.js";
import { FrameStrip } from "../../shared/viewer_shell.js";
import { Captioned } from "../../ui/fields.js";
import { VersionSelect, useSetVersions } from "../../shared/frameset_versions.js";
import * as api from "../../lib/api.js";
import { sizeLine } from "./frame_sets_model.js";
import type { ListedSet } from "./frame_sets_model.js";
import { t } from "../../lib/i18n.js";

const FPS = 12;
const BIG = 320;
const STRIP = 96;

type Versions = Answer<"getFrameSetVersions">;

type BandVersionsProps = { set: ListedSet; held: Versions; shown: number | null; onShow: (n: number | null) => void; onMakeCurrent: (n: number) => void };

// The version shown (`VersionSelect`, as the set bar and the viewer have it), and on an older one
// *make it the current*.
function BandVersions({ set, held, shown, onShow, onMakeCurrent }: BandVersionsProps): JSX.Element {
  const on = shown ?? held.current;
  return (
    <div class="fs-band-versions">
      <Captioned label={t("version")}>
        <VersionSelect held={held} value={on} thumbOf={(n) => api.framesets.thumbUrl(set.project_path, set.name, 56, 0, n)}
          onChange={(n) => onShow(n === held.current ? null : n)} /></Captioned>
      {on !== held.current && <button type="button" class="btn tonal small" onClick={() => onMakeCurrent(on)}>
        {t("make v{n} the current", { n: on })}</button>}
    </div>
  );
}

type SetBandProps = {
  set: ListedSet;
  onOpen: (set: ListedSet) => void;
  onShow: (set: ListedSet) => void;
  onRename: (set: ListedSet) => void;
  onRemove: (list: ListedSet[]) => void;
  onClose: () => void;
};

export function SetBand({ set, onOpen, onShow, onRename, onRemove, onClose }: SetBandProps): JSX.Element {
  const versions = useSetVersions(set);
  const { frameUrl } = versions;
  const count = Math.max(1, versions.count || 0);
  const player = usePlayer(count, () => 1000 / FPS, { playing: true });
  useEffect(() => { player.setAt(0); }, [versions.on]);
  return (
    <section class="fs-band" aria-label={t("{name}, opened in place", { name: set.name })}>
      <div class="fs-band-play">
        <img class="fs-band-img" src={frameUrl(Math.min(player.at, count - 1), BIG)} alt={t("{name}, frame {n}", { name: set.name, n: player.at + 1 })} />
        <Transport playing={player.playing} onToggle={player.toggle} onStep={player.step}>
          <span class="mono hint">{player.at + 1} / {count} · {FPS} fps</span></Transport>
      </div>
      <div class="fs-band-body">
        <div class="fs-band-head"><b>{set.name}</b> <span class="hint">{t("frame set")} · {sizeLine(set)}{set.origin ? ` · ${t("from {source}", { source: set.origin })}` : ""}{set.from ? ` · ↩ ${set.from}` : ""}</span></div>
        {versions.held && <BandVersions set={set} held={versions.held} shown={versions.shown} onShow={versions.setShown} onMakeCurrent={versions.makeCurrent} />}
        <FrameStrip className="fs-band-strip" count={count} index={Math.min(player.at, count - 1)}
          onPick={player.goTo} cell={(at) => <img loading="lazy" src={frameUrl(at, STRIP)} alt="" />} />
        <div class="fs-band-actions">
          <button type="button" class="btn filled small" onClick={() => onOpen(set)}>{t("open in edit")}</button>
          <button type="button" class="btn tonal small" onClick={() => onShow(set)}>{t("full viewer")}</button>
          {!set.external && <button type="button" class="btn text small" onClick={() => onRename(set)}>{t("rename…")}</button>}
          {!set.external && <button type="button" class="btn text small remove" onClick={() => onRemove([set])}>{t("remove…")}</button>}
          <span class="grow"></span>
          <button type="button" class="btn text small" onClick={onClose}>{t("close")}</button>
        </div>
      </div>
    </section>
  );
}

// How many tiles a row of the grid holds, measured, so a band goes in after the row it opens from.
// `laidOut` names how the grid is laid out (layout, tile size, what it shows): measured again when
// it changes, not on every render.
export function useColumns(gridRef: AnyRef, laidOut: string): number {
  const [columns, setColumns] = useState(4);
  useEffect(() => {
    // The grid's ref is an object ref here (frame_sets.tsx); a callback ref measures nothing.
    const host = gridRef && typeof gridRef === "object" ? (gridRef.current as HTMLElement | null) : null;
    const grid = host && (host.matches(".gallery-grid") ? host : host.querySelector<HTMLElement>(".gallery-grid"));
    if (!grid) return;
    const measure = () => setColumns(Math.max(1, getComputedStyle(grid).gridTemplateColumns.split(" ").filter(Boolean).length));
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(grid);
    return () => watch.disconnect();
  }, [gridRef, laidOut]);
  return columns;
}

// The tiles with the band after the last of the opened set's row (none open: the tiles alone).
export function withBand<T>(sets: T[], opened: T | null, columns: number, tile: (set: T) => JSX.Element, band: JSX.Element | null): JSX.Element[] {
  const tiles = sets.map(tile);
  const at = opened === null ? -1 : sets.indexOf(opened);
  if (at < 0 || band === null) return tiles;
  const rowEnd = Math.min(sets.length - 1, (Math.floor(at / columns) + 1) * columns - 1);
  return [...tiles.slice(0, rowEnd + 1), band, ...tiles.slice(rowEnd + 1)];
}

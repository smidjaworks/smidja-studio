// A frame set opened in place (build places rethink canvas 2026-11-17, O): a band under its row,
// so the grid stays in view. It plays the set, its versions are one row (a click shows that
// version's frames; *make it the current* on an older one), the frames are a strip, and the
// ways on: open in edit, the full viewer, rename, remove. Enter opens and closes it.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { usePlayer } from "../../lib/player.js";
import { Transport } from "../../shared/anim_play.js";
import { FrameStrip } from "../../shared/viewer_shell.js";
import { Segmented } from "../../ui/toggles.js";
import { useBanner } from "../../ui/banner.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { sizeLine } from "./frame_sets_model.js";
import type { ListedSet } from "./frame_sets_model.js";
import { t } from "../../lib/i18n.js";

const FPS = 12;
const BIG = 320;
const STRIP = 96;

type Versions = Answer<"getFrameSetVersions">;

// The set's versions, and the one whose frames are shown (null: the current one).
function useBandVersions(set: ListedSet) {
  const showBanner = useBanner();
  const versions = useAnswer(() => (set.external ? null : api.framesets.versions(set.project_path, set.name)),
    [set.project_path, set.name], { onError: showBanner.error });
  const [shown, setShown] = useState<number | null>(null);
  const held = versions.answer;
  // Nothing chosen is the current version: its frames play, not the set's first.
  const on = held ? (shown ?? held.current) : null;
  const version = held && on !== null ? held.versions.find((each) => each.n === on) ?? null : null;
  const makeCurrent = (n: number) => api.framesets.makeCurrent(set.project_path, set.name, n)
    .then((answer) => { versions.setAnswer(answer); setShown(null); showBanner.done(t("{what} is the current", { what: answer.made.what })); })
    .catch(showBanner.error);
  return { held, shown, on, setShown, count: version ? version.count : set.count, makeCurrent };
}

type BandVersionsProps = { held: Versions; shown: number | null; onShow: (n: number | null) => void; onMakeCurrent: (n: number) => void };

function BandVersions({ held, shown, onShow, onMakeCurrent }: BandVersionsProps): JSX.Element {
  const on = shown ?? held.current;
  const options = [...held.versions].reverse().map((each) => ({ value: String(each.n), label: `v${each.n} ${each.what}` }));
  return (
    <div class="fs-band-versions">
      <span class="cap">{t("versions")}</span>
      <Segmented label={t("versions")} value={String(on)} options={options}
        onChange={(value) => onShow(Number(value) === held.current ? null : Number(value))} />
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
  const versions = useBandVersions(set);
  const count = Math.max(1, versions.count || 0);
  const player = usePlayer(count, () => 1000 / FPS, { playing: true });
  useEffect(() => { player.setAt(0); }, [versions.on]);
  const frameUrl = (at: number, width: number) => api.catalog.framesetThumbUrl(set.project_path, set.name, width, at, versions.on);
  return (
    <section class="fs-band" aria-label={t("{name}, opened in place", { name: set.name })}>
      <div class="fs-band-play">
        <img class="fs-band-img" src={frameUrl(Math.min(player.at, count - 1), BIG)} alt={t("{name}, frame {n}", { name: set.name, n: player.at + 1 })} />
        <Transport playing={player.playing} onToggle={player.toggle} onStep={(by) => { player.setPlaying(false); player.setAt((player.at + by + count) % count); }}>
          <span class="mono hint">{player.at + 1} / {count} · {FPS} fps</span></Transport>
      </div>
      <div class="fs-band-body">
        <div class="fs-band-head"><b>{set.name}</b> <span class="hint">{t("frame set")} · {sizeLine(set)}{set.origin ? ` · ${t("from {source}", { source: set.origin })}` : ""}{set.from ? ` · ↩ ${set.from}` : ""}</span></div>
        {versions.held && <BandVersions held={versions.held} shown={versions.shown} onShow={versions.setShown} onMakeCurrent={versions.makeCurrent} />}
        <FrameStrip className="fs-band-strip" count={count} index={Math.min(player.at, count - 1)}
          onPick={(at) => { player.setPlaying(false); player.setAt(at); }} cell={(at) => <img loading="lazy" src={frameUrl(at, STRIP)} alt="" />} />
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

// The filmstrip's play controls (canvas RpGRbqPZ, E1): the shared Transport with the frame shown
// of those that play on the first row; the fps, its unit beside it, and what plays (all, or the
// checked when two or more are) on the second. They sit at the strip's right end, centred on it,
// and stay put while the tiles scroll.

import type { JSX } from "preact";
import { Transport } from "../../../shared/anim_play.js";
import { Segmented } from "../../../ui/toggles.js";
import { FILM_FPS } from "./film_play.js";
import type { FilmFps, FilmOver, FilmPlay } from "./film_play.js";
import { t } from "../../../lib/i18n.js";

const FPS_OPTIONS: Segment[] = FILM_FPS.map((fps) => [fps, String(fps)]);

export function FilmPlayBar({ film }: { film: FilmPlay }): JSX.Element {
  const overs: Segment[] = [
    ["all", t("all")],
    { value: "checked", label: t("checked"), disabled: !film.canChecked, title: t("check two frames or more to play only them") },
  ];
  return (
    <div class="film-play" role="group" aria-label={t("play the frames")}>
      <Transport playing={film.playing} onToggle={film.toggle} onStep={film.step} keys="k" playKey="k" disabled={film.count < 2}>
        {t("{n}/{count}", { n: film.at + 1, count: film.count })}
      </Transport>
      <div class="film-play-row">
        <span class="film-play-fps">
          <Segmented<FilmFps> label={t("frames per second")} value={film.fps} options={FPS_OPTIONS} onChange={film.setFps} />
          <span class="film-play-unit" aria-hidden="true">{t("fps")}</span>
        </span>
        <Segmented<FilmOver> label={t("what plays")} value={film.canChecked ? film.over : "all"} options={overs} onChange={film.setOver} />
      </div>
    </div>
  );
}

// The filmstrip's head (canvas 6rWxswnqEiCdUcnMXLvfmu, A): one row over the tiles, the same by hand
// and with AI. Left, what is checked: *check ▾* (every frame, the ones off size, the ones not
// cleaned, the checks turned round), the count and *uncheck*. Middle, the set played in place
// (film_play.ts): the shared Transport, quiet, since the page's one filled button is the save. Right,
// the character's height across the set: the median, the frames off it as a chip that checks them,
// *normalise…*, and `…` with what is seldom touched (the guides, measuring at all, the heights copied).

import type { JSX } from "preact";
import { Transport } from "../../../shared/anim_play.js";
import { Chip } from "../../../ui/chip.js";
import { Loading } from "../../../ui/empty.js";
import { IconMore } from "../../../ui/icons.js";
import { Segmented } from "../../../ui/toggles.js";
import { FILM_FPS } from "./film_play.js";
import type { FilmFps, FilmOver, FilmPlay } from "./film_play.js";
import type { Survey } from "./live.js";
import type { MenuButtonType } from "./panel_anchors.js";
import { t, tn } from "../../../lib/i18n.js";

const FPS_OPTIONS: Segment[] = FILM_FPS.map((fps) => [fps, String(fps)]);
// How many frame numbers a menu row lists before it says "…".
const NAMED = 6;

// The checks of the strip: every frame's index, the checked ones, the ways to check many at once.
export type FilmChecks = {
  every: number[];
  checked: Set<number>;
  off: number[];
  uncleaned: number[];
  onCheck: (indices: number[]) => void;
};

// The character's height across the set; `survey` null while it is measured, `isOn` false for a set
// that holds an item or a tile and no character.
export type FilmHeights = {
  isOn: boolean;
  survey: Survey | null;
  guides: boolean;
  onGuides: (guides: boolean) => void;
  onMeasure: (measure: boolean) => void;
  onCopy: () => void;
  // Null where the host makes no version of the set.
  onNormalise: (() => void) | null;
  busy: boolean;
};

// "frames 13 to 15", "frame 4", "frames 2, 5, 9…".
export function framesText(indices: ReadonlyArray<number>): string {
  const numbers = [...indices].sort((a, b) => a - b).map((index) => index + 1);
  if (!numbers.length) return "";
  const [first, last] = [numbers[0], numbers[numbers.length - 1]];
  if (numbers.length === 1) return t("frame {n}", { n: first });
  if (last - first === numbers.length - 1) return t("frames {from} to {to}", { from: first, to: last });
  return t("frames {list}", { list: numbers.slice(0, NAMED).join(", ") + (numbers.length > NAMED ? "…" : "") });
}

function checkItems({ every, checked, off, uncleaned }: FilmChecks): MenuItem[] {
  const others = every.length - checked.size;
  return [
    { id: "every", label: t("every frame"), disabled: checked.size === every.length },
    { id: "off", label: tn(off.length, "the {n} off size", "the {n} off size"), desc: framesText(off) || t("every height is even"), disabled: !off.length },
    { id: "uncleaned", label: tn(uncleaned.length, "the {n} not cleaned", "the {n} not cleaned"),
      desc: t("no background removed and no hand work in this version"), disabled: !uncleaned.length },
    "divider",
    { id: "round", label: t("turn the checks round"), desc: tn(others, "the {n} other", "the {n} others"), disabled: !checked.size || !others },
    { id: "none", label: t("uncheck"), disabled: !checked.size },
  ];
}

function pickChecks({ every, checked, off, uncleaned, onCheck }: FilmChecks, id: string): void {
  if (id === "every") onCheck(every);
  else if (id === "off") onCheck(off);
  else if (id === "uncleaned") onCheck(uncleaned);
  else if (id === "round") onCheck(every.filter((index) => !checked.has(index)));
  else onCheck([]);
}

type MenuProps = { MenuButton: MenuButtonType | null };

function CheckPart({ checks, MenuButton }: MenuProps & { checks: FilmChecks }): JSX.Element {
  const { every, checked, onCheck } = checks;
  return (
    <div class="film-part" role="group" aria-label={t("checked frames")}>
      {MenuButton && <MenuButton label={t("check")} caret title={t("check many frames at once; shift-click checks a range")}
        items={checkItems(checks)} onPick={(id) => pickChecks(checks, id)} />}
      <span class="film-count">{checked.size ? t("{n} of {count} checked", { n: checked.size, count: every.length }) : tn(every.length, "{n} frame", "{n} frames")}</span>
      {checked.size > 0 && <button type="button" class="btn text small" onClick={() => onCheck([])}>{t("uncheck")}</button>}
    </div>
  );
}

function PlayPart({ film }: { film: FilmPlay }): JSX.Element {
  const overs: Segment[] = [
    ["all", t("all")],
    { value: "checked", label: t("checked"), disabled: !film.canChecked, title: t("check two frames or more to play only them") },
  ];
  return (
    <div class="film-part" role="group" aria-label={t("play the frames")}>
      <Transport quiet playing={film.playing} onToggle={film.toggle} onStep={film.step} disabled={film.count < 2}>
        {t("{n} / {count}", { n: film.at + 1, count: film.count })}
      </Transport>
      <Segmented<FilmFps> label={t("frames per second")} value={film.fps} options={FPS_OPTIONS} onChange={film.setFps} />
      <span class="film-unit" aria-hidden="true">{t("fps")}</span>
      <Segmented<FilmOver> label={t("what plays")} value={film.canChecked ? film.over : "all"} options={overs} onChange={film.setOver} />
    </div>
  );
}

// The median, and the frames off it as a chip that checks them (pressed again, it unchecks).
function MedianPart({ survey, checks }: { survey: Survey; checks: FilmChecks }): JSX.Element {
  const { checked, off, onCheck } = checks;
  const isShown = off.length > 0 && checked.size === off.length && off.every((index) => checked.has(index));
  return (
    <>
      <span class="film-unit">{t("height")}</span>
      <span class="film-median" title={t("the median height of the character across the set")}>{t("{n} px", { n: survey.median })}</span>
      {off.length > 0
        ? <Chip className="film-off" on={isShown} title={t("check the frames whose character is off the set's height")}
          onClick={() => onCheck(isShown ? [] : off)}>{t("{n} off size", { n: off.length })}</Chip>
        : <span class="film-unit">{t("even")}</span>}
    </>
  );
}

function moreItems({ isOn, survey, guides }: FilmHeights): MenuItem[] {
  return [
    { id: "guides", label: t("guides on the canvas"), desc: t("the median, the foot line and this frame's box"), check: true, on: isOn && guides, disabled: !isOn },
    { id: "measure", label: t("measure the character"), desc: t("off for an item or a tile set"), check: true, on: isOn },
    { id: "copy", label: t("copy the heights"), desc: t("as a table"), disabled: !survey },
  ];
}

function pickMore(heights: FilmHeights, id: string): void {
  if (id === "guides") heights.onGuides(!heights.guides);
  else if (id === "measure") heights.onMeasure(!heights.isOn);
  else heights.onCopy();
}

function HeightPart({ heights, checks, MenuButton }: MenuProps & { heights: FilmHeights; checks: FilmChecks }): JSX.Element {
  const { isOn, survey, onNormalise, busy } = heights;
  return (
    <div class="film-part" role="group" aria-label={t("character height")}>
      {isOn && (survey ? <MedianPart survey={survey} checks={checks} /> : <Loading inline>{t("measuring the frames…")}</Loading>)}
      {isOn && onNormalise && <button type="button" class="btn tonal small" disabled={busy || !survey} onClick={onNormalise}
        title={t("the target, the anchor and every frame at one height")}>{t("normalise…")}</button>}
      {MenuButton && <MenuButton label={t("more: guides, measuring, copy the heights")} icon={<IconMore size="md" />}
        items={moreItems(heights)} onPick={(id) => pickMore(heights, id)} />}
    </div>
  );
}

type FilmHeadProps = { checks: FilmChecks; film: FilmPlay; heights: FilmHeights; MenuButton: MenuButtonType | null };

export function FilmHead({ checks, film, heights, MenuButton }: FilmHeadProps): JSX.Element {
  return (
    <div class="film-head">
      <CheckPart checks={checks} MenuButton={MenuButton} />
      <span class="vsep"></span>
      <PlayPart film={film} />
      <span class="grow"></span>
      <HeightPart heights={heights} checks={checks} MenuButton={MenuButton} />
    </div>
  );
}

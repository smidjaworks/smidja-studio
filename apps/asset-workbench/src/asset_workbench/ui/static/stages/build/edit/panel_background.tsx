// The panel's background tab: background removal as an explicit action, its method as tiles that
// show the frame keyed each way, the key and the method's own knobs, the seldom-touched ones behind
// "more", and the buttons that compare, preview and remove.

import type { JSX } from "preact";
import { useEffect, useState } from "../../../vendor/hooks.module.js";
import { IconChevronRight, IconContrast, IconGrid } from "../../../ui/icons.js";
import { Check, Segmented, Switch } from "../../../ui/toggles.js";
import { ColorBox } from "../../../ui/color_box.js";
import { Pills } from "./pills.js";
import { checkedOf } from "./inputs.js";
import { Body, Cap, Range } from "./panel_parts.js";
import type { Scope } from "./panel_parts.js";
import type { BgSettings } from "./settings.js";
import type { OnSample } from "./tools/index.js";
import { t, tw, w } from "../../../lib/i18n.js";

// background-remover's methods, and what each is for, in one line.
const METHODS: Record<string, string> = {
  smooth: w("anti-aliased art and video frames: fades and defringes the edge"),
  pixel: w("pixel art: the same key with hard edges, nothing faded"),
  checker: w("a painted transparency checkerboard: both squares go"),
  outline: w("a sprite with a closed dark outline, on any background"),
  halo: w("pixel art with a pale rim: hard key, rim repainted in sprite colours"),
};

type SetBg = (patch: Partial<BgSettings>) => void;
// The frame keyed one method's way (the method tiles' pictures), or null when there is none to key.
type KeyedBy = ((method: string) => Promise<Blob>) | null;

// What the background knobs are set to, in the few words a tab's title has room for.
export function bgSummary(bg: BgSettings): string {
  const keyed = bg.method !== "checker" && bg.method !== "outline";
  const grid = bg.method !== "smooth" && bg.grid !== "off" ? t("grid {size}", { size: bg.grid === "size" ? bg.cell + "px" : t("auto") }) : "";
  const mode = keyed ? (bg.mode === "colour" ? t("colour key") : t("auto")) : "";
  return [bg.method, mode, grid].filter(Boolean).join(" · ");
}

// Each method's picture keyed one after another, set as it comes; a picture that could not be keyed
// leaves its method's name standing.
function keyThumbs(keyed: (method: string) => Promise<Blob>, thumbKey: string, urls: string[], isCancelled: () => boolean, setThumbs: StateSetter<ThumbState>): void {
  void (async () => {
    for (const method of THUMBED) {
      if (isCancelled()) return;
      try {
        const blob = await keyed(method);
        if (isCancelled()) return; // the tiles moved on while it was keyed: no picture to make
        const url = URL.createObjectURL(blob);
        urls.push(url);
        setThumbs((was) => ({ key: thumbKey, urls: { ...(was.key === thumbKey ? was.urls : {}), [method]: url } }));
      } catch (error) {
        // The name stands in for a picture that could not be keyed.
      }
    }
  })();
}

type ThumbState = { key: string | null; urls: Record<string, string> };

// The frame keyed each method's way, small, for the method tiles. Fetched only once the pointer
// (or the keyboard) comes to the tiles, one at a time, and asked again for a new frame or new knobs;
// a method whose picture is not back shows its name. Nothing is fetched while the page is busy, as
// the set may be changing under it. checker refuses a frame that is not on a painted checkerboard,
// so its tile is the checkerboard; a frame already cut has no background to key and shows names.
const THUMBED = ["smooth", "pixel", "outline", "halo"];
function useMethodThumbs(thumbKey: string, keyed: KeyedBy): { urls: Record<string, string>; ask: () => void } {
  const [asked, setAsked] = useState<string | null>(null);
  const [thumbs, setThumbs] = useState<ThumbState>({ key: null, urls: {} });
  const isLive = !!keyed && asked === thumbKey;
  useEffect(() => {
    if (!keyed) setAsked(null);
  }, [!!keyed]);
  useEffect(() => {
    if (!isLive || !keyed) return undefined;
    let cancelled = false;
    const urls: string[] = [];
    const timer = setTimeout(() => keyThumbs(keyed, thumbKey, urls, () => cancelled, setThumbs), 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [thumbKey, isLive]);
  return { urls: isLive && thumbs.key === thumbKey ? thumbs.urls : {}, ask: () => { if (keyed && asked !== thumbKey) setAsked(thumbKey); } };
}

type MethodTilesProps = { method: string; thumbs: Record<string, string>; onAsk: () => void; setBg: SetBg };

function MethodTiles({ method, thumbs, onAsk, setBg }: MethodTilesProps): JSX.Element {
  const tiles = Object.keys(METHODS).map((name) => ({
    value: name,
    title: name,
    label: <><span class="seg-tile-thumb">{thumbs[name] ? <img src={thumbs[name]} alt="" draggable={false} /> : ""}</span>
      <span class="seg-tile-name">{name}</span></>,
  }));
  return (
    <div class="tiles-wrap" onPointerEnter={onAsk} onFocusIn={onAsk}>
      <Segmented className="tiles" label={t("method")} value={method} options={tiles} onChange={(m: string) => setBg({ method: m })} />
    </div>
  );
}

type KeyRowProps = { bg: BgSettings; setBg: SetBg; palette: () => string[]; sample: OnSample | null };

// Auto or a colour key, and the colour.
function KeyRow({ bg, setBg, palette, sample }: KeyRowProps): JSX.Element {
  return (
    <div class="knob-row pill-row">
      <span class="row-label">{t("key")}</span>
      <span class="tab-inline">
        <Segmented className="pills" label={t("mode")} value={bg.mode} options={[["auto", t("auto")], ["colour", t("colour key")]]}
          onChange={(mode: string) => setBg({ mode })} />
        {bg.mode === "colour" && <ColorBox label={t("key colour")} value={bg.colour} palette={palette} onSample={sample}
          onInput={(e) => setBg({ colour: e.currentTarget.value })} />}
      </span>
    </div>
  );
}

type BgKnobsProps = { bg: BgSettings; setBg: SetBg };

// The method's own knobs: the outline's, else the tolerance; the halo's; the smooth edge's.
function MethodKnobs({ bg, setBg }: BgKnobsProps): JSX.Element {
  const { method } = bg;
  return (
    <>
      {method === "outline"
        ? <>
          <Range label={t("outline darkness")} title={t("how dark a pixel must be to count as outline")}
            min="0" max="255" value={bg.outlineDark} onInput={(outlineDark) => setBg({ outlineDark })} />
          <Range label={t("close gaps")} unit="px" title={t("bridges breaks in the outline up to twice this wide")}
            min="0" max="6" value={bg.outlineGap} onInput={(outlineGap) => setBg({ outlineGap })} />
        </>
        : <Range label={t("tolerance")} min="0" max="128" value={bg.tolerance} onInput={(tolerance) => setBg({ tolerance })} />}
      {method === "halo" && <>
        <Range label={t("halo width")} unit="px" title={t("rows of kept pixels along the cut to repaint")}
          min="0" max="8" value={bg.haloWidth} onInput={(haloWidth) => setBg({ haloWidth })} />
        <Range label={t("halo tolerance")} title={t("how near the background a kept pixel may be and count as halo")}
          min="0" max="255" value={bg.haloTolerance} onInput={(haloTolerance) => setBg({ haloTolerance })} />
      </>}
      {method === "smooth" && <>
        <Range label={t("edge feather")} unit="px" min="0" max="64" value={bg.soft} onInput={(soft) => setBg({ soft })} />
        <Range label={t("defringe")} unit="px" min="0" max="8" value={bg.defringe}
          title={t("clears the pale rim of background colour left on kept edge pixels")} onInput={(defringe) => setBg({ defringe })} />
        <Switch label={t("despill faded edges")} checked={bg.despill} onChange={(e) => setBg({ despill: checkedOf(e) })} />
      </>}
    </>
  );
}

type MoreKnobsProps = BgKnobsProps & { more: boolean; onToggleMore: () => void };

// The knobs seldom touched, behind "more": named on its button so nothing is out of sight unsaid.
function MoreKnobs({ bg, setBg, more, onToggleMore }: MoreKnobsProps): JSX.Element {
  const { method } = bg;
  const isSmooth = method === "smooth";
  const isColourKey = method !== "checker" && method !== "outline" && bg.mode === "colour";
  const extra = [!isColourKey && method !== "outline" && t("sample depth"), method !== "outline" && t("everywhere"), !isSmooth && t("pixel grid")].filter(Boolean);
  return (
    <>
      {extra.length > 0 &&
        <button type="button" class="fold-more" aria-expanded={more} title={extra.join(", ")} onClick={onToggleMore}>
          <span class="fold-chev" aria-hidden="true"><IconChevronRight size="xs" /></span>{more ? t("less") : t("more · {what}", { what: extra.join(", ") })}
        </button>}
      {more && !isColourKey && method !== "outline" &&
        <Range label={t("sample depth")} unit="px" min="1" max="8" value={bg.border} onInput={(border) => setBg({ border })} />}
      {more && method !== "outline" &&
        <Check label={t("everywhere, not just from the edge")} checked={bg.everywhere} onChange={(e) => setBg({ everywhere: checkedOf(e) })} />}
      {more && !isSmooth && <Pills label={t("pixel grid")} value={bg.grid} options={[["off", "off"], ["auto", "auto"], ["size", "size"]]}
        onPick={(grid) => setBg({ grid })} />}
      {more && !isSmooth && bg.grid === "size" &&
        <Range label={t("cell")} unit="px" title={t("how many pixels one art pixel spans")} min="2" max="64" value={bg.cell} onInput={(cell) => setBg({ cell })} />}
    </>
  );
}

type BgFootProps = Pick<BackgroundTabProps, "busy" | "hasFrame" | "target" | "previewMask" | "onTogglePreview" | "comparing" | "onToggleCompare" | "onRemove" | "derives">;

function BgFoot({ busy, hasFrame, target, previewMask, onTogglePreview, comparing, onToggleCompare, onRemove, derives }: BgFootProps): JSX.Element {
  return (
    <div class="tab-foot">
      <div class="pair">
        <button type="button" class={"btn tonal small" + (comparing ? " on" : "")} disabled={!hasFrame}
          title={comparing ? t("close compare") : t("compare methods: the frame keyed every way, side by side")}
          aria-pressed={comparing} onClick={onToggleCompare}>
          <IconGrid size="sm" /> {comparing ? t("close compare") : t("compare methods…")}
        </button>
        <button type="button" class={"btn tonal small" + (previewMask ? " on" : "")} disabled={comparing}
          title={previewMask ? t("show the frame") : t("preview the mask")} aria-label={t("preview the mask")}
          aria-pressed={previewMask} onClick={onTogglePreview}>
          <IconContrast size="sm" /> {previewMask ? t("preview on") : t("preview")}
        </button>
      </div>
      <button type="button" class="btn filled stacked" disabled={busy || !hasFrame} onClick={onRemove}>
        <span>{derives ? t("remove background · new set") : t("remove background")}</span>
        <small>{derives ? t("from {target}", { target }) : t("applies to {target}", { target })}</small>
      </button>
    </div>
  );
}

export type BackgroundTabProps = {
  bg: BgSettings; setBg: SetBg; busy: boolean; hasFrame: boolean; target: string;
  previewMask: boolean; onTogglePreview: () => void; comparing: boolean; onToggleCompare: () => void; onRemove: () => void;
  more: boolean; onToggleMore: () => void; derives: boolean; palette: () => string[]; sample: OnSample | null;
  scope: Scope; keyed: KeyedBy; thumbKey: string;
};

export function BackgroundTab(props: BackgroundTabProps): JSX.Element {
  const { bg, setBg, palette, sample, scope, keyed, thumbKey } = props;
  const { urls: thumbs, ask } = useMethodThumbs(thumbKey, keyed);
  // checker samples its two colours and outline keys none, so neither has a colour to pick.
  const isKeyedMethod = bg.method !== "checker" && bg.method !== "outline";
  return (
    <Body scope={scope} className="bg-tab">
      <Cap>{t("method")}</Cap>
      <MethodTiles method={bg.method} thumbs={thumbs} onAsk={ask} setBg={setBg} />
      <p class="panel-hint one-line" title={tw(METHODS[bg.method])}>{tw(METHODS[bg.method])}</p>
      {isKeyedMethod && <KeyRow bg={bg} setBg={setBg} palette={palette} sample={sample} />}
      <MethodKnobs bg={bg} setBg={setBg} />
      <MoreKnobs bg={bg} setBg={setBg} more={props.more} onToggleMore={props.onToggleMore} />
      <BgFoot {...props} />
    </Body>
  );
}

// The panel's background tab: background removal as an explicit action, its method as tiles that
// show the frame keyed each way, the key and the method's own knobs, the seldom-touched ones behind
// "more", and the buttons that compare, preview and remove.

import type { JSX } from "preact";
import { useEffect, useState } from "../../../vendor/hooks.module.js";
import { IconContrast, IconGrid } from "../../../ui/icons.js";
import { SaveSplitButton } from "./new_set_menu.js";
import { replacesNow } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import { Check, checkedOf, Segmented, Switch } from "../../../ui/toggles.js";
import { ColorBox } from "../../../ui/color_box.js";
import { Body, Cap, GuideLine, Range, TabFoot, FoldMore, GridKnobs } from "./panel_parts.js";
import type { BgSettings } from "./settings.js";
import type { OnSample } from "./tools/index.js";
import type { MenuButtonType } from "./panel_anchors.js";
import { BACKDROP_KEY, isKeyed, isSetForBackdrop } from "./settings.js";
import { HelpTip } from "../../../ui/help_tip.js";
import { HoverTip } from "../../../ui/hover_tip.js";
import { joined } from "../../../lib/format.js";
import type { GuideSection } from "../../../lib/guide_link.js";
import { errorText, t } from "../../../lib/i18n.js";

// background-remover's methods, each with its section of the guide: the line under the tiles is that
// section's help line (what it is for, when to try another), and its link opens the section
// (canvas RpGRbqPZ, B3). The words are the guide's, never the code's.
const METHODS: Record<string, GuideSection> = {
  smooth: { page: "tool-background-remover", anchor: "soft-edges" },
  pixel: { page: "tool-background-remover", anchor: "pixel" },
  checker: { page: "tool-background-remover", anchor: "checker" },
  outline: { page: "tool-background-remover", anchor: "outline" },
  halo: { page: "tool-background-remover", anchor: "halo" },
};

type SetBg = (patch: Partial<BgSettings>) => void;
// The open set and the number its next version takes.
type NextVersion = { set: string; next: number };
// The frame keyed one method's way (the method tiles' pictures), or null when there is none to key.
type KeyedBy = ((method: string) => Promise<Blob>) | null;
// The methods that cannot key the frame, as the server says, or null when there is none to ask about.
type AskRefused = (() => Promise<Answer<"getEditMethodsRefused">>) | null;

// What the background knobs are set to, in the few words a tab's title has room for.
export function bgSummary(bg: BgSettings): string {
  const grid = bg.method !== "smooth" && bg.grid !== "off" ? t("grid {size}", { size: bg.grid === "size" ? bg.cell + "px" : t("auto") }) : "";
  const mode = isKeyed(bg.method) ? (bg.mode === "colour" ? t("colour key") : t("auto")) : "";
  return joined(bg.method, mode, grid);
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

// The frame keyed each method's way, small, for the method tiles. Fetched while the tab shows,
// once the frame and the knobs have stood still for a moment (stepping through frames or dragging
// a knob asks nothing), one at a time, and asked again for a new frame or new knobs; a method whose
// picture is not back shows its name. Nothing is fetched while the page is busy, as the set may be
// changing under it. checker refuses a frame that is not on a painted checkerboard, so its tile is
// the checkerboard; a frame already cut has no background to key and shows names.
const THUMBED = ["smooth", "pixel", "outline", "halo"];
const THUMBS_WAIT_MS = 400;
function useMethodThumbs(thumbKey: string, keyed: KeyedBy): Record<string, string> {
  const [thumbs, setThumbs] = useState<ThumbState>({ key: null, urls: {} });
  const isLive = !!keyed;
  useEffect(() => {
    if (!keyed) return undefined;
    let cancelled = false;
    const urls: string[] = [];
    const timer = setTimeout(() => keyThumbs(keyed, thumbKey, urls, () => cancelled, setThumbs), THUMBS_WAIT_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
      // Let go of together with the tiles that draw them: after a save the same frame and knobs are
      // live again, and a picture let go of would draw as a broken one.
      setThumbs({ key: null, urls: {} });
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [thumbKey, isLive]);
  return isLive && thumbs.key === thumbKey ? thumbs.urls : {};
}

type RefusedState = { key: string | null; why: Record<string, string> };
const REFUSED_WAIT_MS = 150;

// The methods that cannot key the frame shown, each with why in the person's words (the server's
// refusal: its edge already see-through, no painted checkerboard). Asked once the frame and the
// key's colour and border have stood still a moment, and again when they change; nothing is
// greyed while there is nothing to ask or the asking fails.
function useRefusedMethods(refusedKey: string, ask: AskRefused): Record<string, string> {
  const [refused, setRefused] = useState<RefusedState>({ key: null, why: {} });
  const isLive = !!ask;
  useEffect(() => {
    if (!ask) return undefined;
    let cancelled = false;
    const timer = setTimeout(() => {
      ask().then((answer) => {
        if (cancelled) return;
        setRefused({ key: refusedKey, why: Object.fromEntries(Object.entries(answer.refused).map(([m, error]) => [m, errorText(error)])) });
      }).catch(() => undefined);
    }, REFUSED_WAIT_MS);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [refusedKey, isLive]);
  return isLive && refused.key === refusedKey ? refused.why : {};
}

type MethodTilesProps = { method: string; thumbs: Record<string, string>; refused: Record<string, string>; setBg: SetBg };

// Each tile's hover card (TODO canvas 2026-11-24, 2A) says what its method is for, in its guide
// section's words, with the link to it; a method that cannot key this frame is greyed and its card
// says why, as a warning. Its name stays its name.
function MethodTiles({ method, thumbs, refused, setBg }: MethodTilesProps): JSX.Element {
  const tiles = Object.keys(METHODS).map((name) => ({
    value: name,
    name,
    disabled: !!refused[name],
    wrap: (button: JSX.Element) => <HoverTip title={name} guide={METHODS[name]} note={refused[name]} warn>{button}</HoverTip>,
    label: <><span class="seg-tile-thumb">{thumbs[name] ? <img src={thumbs[name]} alt="" draggable={false} /> : ""}</span>
      <span>{name}</span></>,
  }));
  return (
    <div class="tiles-wrap">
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

// A frame on a magenta or green: nothing in the character is that colour, so the key may reach wide
// and the gaps between its limbs may go too. Offered, never set: it is one press, and gone once set.
function BackdropOffer({ bg, setBg, backdrop }: BgKnobsProps & { backdrop: string | null }): JSX.Element | null {
  if (!backdrop || isSetForBackdrop(bg) || bg.method === "outline") return null;
  return (
    <div>
      <p class="panel-hint">{t("the background is {colour}, a colour made to be removed: all of it can go, the gaps inside the character too", { colour: backdrop })}</p>
      <button type="button" class="btn text small" onClick={() => setBg(BACKDROP_KEY)}>{t("use settings for this background")}</button>
    </div>
  );
}

// The knobs seldom touched, behind "more".
function MoreKnobs({ bg, setBg, more, onToggleMore }: MoreKnobsProps): JSX.Element {
  const { method } = bg;
  const isSmooth = method === "smooth";
  const isColourKey = isKeyed(method) && bg.mode === "colour";
  const extra = [!isColourKey && method !== "outline" && t("sample depth"), method !== "outline" && t("everywhere"), !isSmooth && t("pixel grid")].filter(Boolean);
  return (
    <>
      {extra.length > 0 && <FoldMore isOpen={more} what={extra.join(", ")} onToggle={onToggleMore} />}
      {more && !isColourKey && method !== "outline" &&
        <Range label={t("sample depth")} unit="px" min="1" max="8" value={bg.border} onInput={(border) => setBg({ border })} />}
      {more && method !== "outline" &&
        <Check label={t("everywhere, not just from the edge")} checked={bg.everywhere} onChange={(e) => setBg({ everywhere: checkedOf(e) })} />}
      {more && !isSmooth && <GridKnobs grid={bg.grid} cell={bg.cell} onChange={setBg} />}
    </>
  );
}

// What the filled button says it does: key here, or save the set's next version (A1: a take of the
// set is a version of it; a new set is the "…" menu's).
function removeLabel(derives: boolean, version: NextVersion | null, choice: SaveChoice | null): string {
  if (!derives) return t("remove background");
  if (choice && replacesNow(choice)) return t("remove background · replace v{n}", { n: choice.current });
  return version ? t("remove background · save v{n}", { n: version.next }) : t("remove background · save a version");
}

type BgFootProps = Pick<BackgroundTabProps, "busy" | "hasFrame" | "target" | "bgPreview" | "onTogglePreview" | "comparing" | "onToggleCompare" | "onRemove" | "derives" | "version" | "onNewSet" | "MenuButton">;

function BgFoot({ busy, hasFrame, target, bgPreview, onTogglePreview, comparing, onToggleCompare, onRemove, derives, version, onNewSet, MenuButton }: BgFootProps): JSX.Element {
  return (
    <TabFoot>
      <div class="pair">
        <button type="button" class={"btn tonal small" + (comparing ? " on" : "")} disabled={!hasFrame}
          title={comparing ? t("close compare") : t("compare methods: the frame keyed every way, side by side")}
          aria-pressed={comparing} onClick={onToggleCompare}>
          <IconGrid size="sm" /> {comparing ? t("close compare") : t("compare methods…")}
        </button>
        <button type="button" class={"btn tonal small" + (bgPreview ? " on" : "")} disabled={comparing}
          title={bgPreview ? t("show the frame as it is (shift+P)") : t("preview: the frame as these knobs would cut it, what goes in red (shift+P)")}
          aria-label={t("preview the removal")}
          aria-pressed={bgPreview} onClick={onTogglePreview}>
          <IconContrast size="sm" /> {bgPreview ? t("preview on") : t("preview")}
        </button>
      </div>
      <SaveSplitButton filled={false} stacked disabled={busy || !hasFrame} onClick={onRemove} MenuButton={onNewSet ? MenuButton : null} onNewSet={onNewSet}
        label={(choice) => <><span>{removeLabel(derives, version, choice)}</span>
          <small>{derives ? t("from {target}", { target }) : t("on {target}", { target })}</small></>} />
    </TabFoot>
  );
}

export type BackgroundTabProps = {
  bg: BgSettings; setBg: SetBg; busy: boolean; hasFrame: boolean; target: string;
  bgPreview: boolean; onTogglePreview: () => void; comparing: boolean; onToggleCompare: () => void; onRemove: () => void;
  // The frame's background when it is a colour made to be keyed; null for any other.
  backdrop: string | null;
  more: boolean; onToggleMore: () => void; derives: boolean; palette: () => string[]; sample: OnSample | null;
  keyed: KeyedBy; thumbKey: string; askRefused: AskRefused; refusedKey: string;
  // The set's next version, which the removal is saved as (null with no host, or a set without
  // versions); `onNewSet` asks a name and makes a new set of it instead (null with no host).
  version: NextVersion | null; onNewSet: (() => void) | null; MenuButton: MenuButtonType | null;
};

export function BackgroundTab(props: BackgroundTabProps): JSX.Element {
  const { bg, setBg, palette, sample, keyed, thumbKey } = props;
  const thumbs = useMethodThumbs(thumbKey, keyed);
  const refused = useRefusedMethods(props.refusedKey, props.askRefused);
  return (
    <Body className="bg-tab">
      <Cap>{t("method")}<HelpTip title={t("method")} guide={{ page: "tool-background-remover", anchor: "pixel-art-and-other-methods" }} /></Cap>
      <MethodTiles method={bg.method} thumbs={thumbs} refused={refused} setBg={setBg} />
      <GuideLine section={METHODS[bg.method] || METHODS.smooth} />
      <BackdropOffer bg={bg} setBg={setBg} backdrop={props.backdrop} />
      {isKeyed(bg.method) && <KeyRow bg={bg} setBg={setBg} palette={palette} sample={sample} />}
      <MethodKnobs bg={bg} setBg={setBg} />
      <MoreKnobs bg={bg} setBg={setBg} more={props.more} onToggleMore={props.onToggleMore} />
      <BgFoot {...props} />
    </Body>
  );
}

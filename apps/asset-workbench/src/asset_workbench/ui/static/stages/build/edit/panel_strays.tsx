// The panel's strays tab (canvas 4iZcsUGqedUDkCD4tNUeX3, A): what a background removal left behind,
// counted by kind, the knobs that say what counts, and the clean, saved as the set's next version.
// The finds and the kept ones are strays.ts's, their marks on the canvas stray_marks.tsx's.

import type { JSX } from "preact";
import { IconChevronRight, IconContrast } from "../../../ui/icons.js";
import { Check, checkedOf, Segmented } from "../../../ui/toggles.js";
import { ColorBox } from "../../../ui/color_box.js";
import { HelpTip } from "../../../ui/help_tip.js";
import { SaveSplitButton } from "./new_set_menu.js";
import { replacesNow } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import { Pills } from "./pills.js";
import { Body, Cap, Range, TabFoot } from "./panel_parts.js";
import { strayCounts } from "./strays.js";
import type { StrayCounts, StrayKind, Strays } from "./strays.js";
import type { StraySettings } from "./settings.js";
import type { OnSample } from "./tools/index.js";
import type { MenuButtonType } from "./panel_anchors.js";
import { t, tn, tw, w } from "../../../lib/i18n.js";

type SetStrays = (patch: Partial<StraySettings>) => void;

export type StraysTabProps = {
  strays: Strays; settings: StraySettings; setStrays: SetStrays; busy: boolean; target: string; frameCount: number;
  palette: () => string[]; sample: OnSample | null; next: number | null;
  onClean: () => void; onNewSet: () => void; MenuButton: MenuButtonType | null;
};

const KINDS: { kind: StrayKind; label: string }[] = [
  { kind: "leftover", label: w("background left on the edge") },
  { kind: "speck", label: w("loose specks") },
  { kind: "pinhole", label: w("pinholes") },
  { kind: "odd", label: w("single odd colours") },
];

export function straysSummary(settings: StraySettings): string {
  return KINDS.filter(({ kind }) => settings[kind]).map(({ label }) => tw(label)).join(", ") || t("none");
}

// What the look says beside its count: why it found nothing, or what it left alone.
function hintOf({ strays, settings }: StraysTabProps, counts: StrayCounts): string {
  const { here } = strays;
  if (strays.refused) return strays.refused;
  if (!here) return "";
  if (!here.cut) return t("this frame still has its background: remove it first");
  if (settings.leftover && !here.background) return t("no frame is left to read the background from: choose its colour");
  if (!counts.enclosed) return "";
  return tn(counts.enclosed, "{n} more inside the character stays: eyes and teeth look the same", "{n} more inside the character stay: eyes and teeth look the same");
}

type KindRowsProps = { settings: StraySettings; setStrays: SetStrays; counts: StrayCounts };

// A row per kind: whether it is looked for, its marks' colour, and how many there are.
function KindRows({ settings, setStrays, counts }: KindRowsProps): JSX.Element {
  return (
    <>
      {KINDS.map(({ kind, label }) => (
        <Check key={kind} checked={settings[kind]} onChange={(event) => setStrays({ [kind]: checkedOf(event) })}
          label={<span class="stray-kind"><span>{tw(label)}</span><i class={`stray-key ${kind}`} aria-hidden="true"></i>
            <b class="row-value">{settings[kind] ? counts[kind] : t("off")}</b></span>} />
      ))}
    </>
  );
}

// The background's colour: the one that was removed, read off the frame before the cut, or one
// chosen. Moving the picker chooses.
function BackgroundRow({ strays, settings, setStrays, palette, sample }: StraysTabProps): JSX.Element {
  const read = strays.here?.background;
  const isChosen = settings.mode === "colour";
  return (
    <div class="knob-row pill-row">
      <span class="row-label">{t("background")}</span>
      <span class="tab-inline">
        <Segmented className="pills" label={t("the background's colour")} value={settings.mode} options={[["removed", t("as removed")], ["colour", t("colour")]]}
          onChange={(mode: string) => setStrays({ mode, ...(mode === "colour" && read ? { colour: read } : {}) })} />
        {(isChosen || read) && <ColorBox label={t("background colour")} value={isChosen ? settings.colour : read} palette={palette} onSample={sample}
          onInput={(event) => setStrays({ mode: "colour", colour: event.currentTarget.value })} />}
      </span>
    </div>
  );
}

type KnobsProps = { settings: StraySettings; setStrays: SetStrays };

// The knobs seldom touched, behind "more", as the background tab's.
function MoreKnobs({ settings, setStrays }: KnobsProps): JSX.Element {
  const { more } = settings;
  const what = [t("leftover size"), t("inside the character too"), t("pixel grid")].join(", ");
  return (
    <>
      <button type="button" class="fold-more" aria-expanded={more} title={what} onClick={() => setStrays({ more: !more })}>
        <span class="fold-chev" aria-hidden="true"><IconChevronRight size="xs" /></span>{more ? t("less") : t("more · {what}", { what })}
      </button>
      {more && <>
        <Range label={t("leftover size")} unit="px" title={t("the largest patch of the background's colour that counts as left behind")}
          min="1" max="64" value={settings.leftoverSize} onInput={(leftoverSize) => setStrays({ leftoverSize })} />
        <Check label={t("inside the character too")} title={t("patches of the background's colour with the character all round them: eyes and teeth go too")}
          checked={settings.enclosed} onChange={(event) => setStrays({ enclosed: checkedOf(event) })} />
        <Pills label={t("pixel grid")} value={settings.grid} options={[["off", t("off")], ["auto", t("auto")], ["size", t("size")]]}
          onPick={(grid) => setStrays({ grid })} />
        {settings.grid === "size" && <Range label={t("cell")} unit="px" title={t("how many pixels one art pixel spans")} min="2" max="64" value={settings.cell}
          onInput={(cell) => setStrays({ cell })} />}
      </>}
    </>
  );
}

// What the button says it does: how many strays go, and the version that makes.
function cleanLabel(count: number, next: number | null, choice: SaveChoice | null): string {
  if (!count) return t("no strays to take out");
  const what = tn(count, "take out {n} stray", "take out {n} strays");
  if (choice && replacesNow(choice)) return `${what} · ${t("replace v{n}", { n: choice.current })}`;
  return next ? `${what} · ${t("save v{n}", { n: next })}` : what;
}

type FootProps = StraysTabProps & { counts: StrayCounts };

function StraysFoot({ strays, busy, target, next, onClean, onNewSet, MenuButton, counts }: FootProps): JSX.Element {
  const { isPreviewing } = strays;
  return (
    <TabFoot>
      {counts.kept > 0 && <div class="stray-kept">
        <span>{t("{n} kept", { n: counts.kept })}</span>
        <button type="button" class="btn text small" onClick={strays.keepNone}>{t("keep none")}</button>
      </div>}
      <div class="pair">
        <button type="button" class="btn tonal small" disabled={!counts.all} onClick={strays.goNext}>{t("next find")}</button>
        <button type="button" class={"btn tonal small" + (isPreviewing ? " on" : "")} aria-pressed={isPreviewing} aria-label={t("preview the clean")}
          title={isPreviewing ? t("show the marks again") : t("preview: the frame before and after")} onClick={() => strays.setPreviewing(!isPreviewing)}>
          <IconContrast size="sm" /> {isPreviewing ? t("preview on") : t("preview")}
        </button>
      </div>
      <SaveSplitButton filled={false} stacked disabled={busy || !counts.all} onClick={onClean} MenuButton={MenuButton} onNewSet={onNewSet}
        label={(choice) => <><span>{cleanLabel(counts.all, next, choice)}</span><small>{t("from {target}", { target })}</small></>} />
    </TabFoot>
  );
}

// The knobs of the kinds looked for: a kind turned off takes its own with it.
function LookKnobs(props: StraysTabProps): JSX.Element {
  const { settings, setStrays } = props;
  return (
    <>
      {settings.leftover && <>
        <BackgroundRow {...props} />
        <Range label={t("tolerance")} title={t("how far off the background's colour a pixel may be and still be left from it")} min="0" max="128" value={settings.tolerance}
          onInput={(tolerance) => setStrays({ tolerance })} />
      </>}
      {(settings.speck || settings.pinhole) && <Range label={t("speck size")} unit="px" title={t("the largest group of pixels that counts as a speck or a pinhole")}
        min="1" max="32" value={settings.speckSize} onInput={(speckSize) => setStrays({ speckSize })} />}
      <MoreKnobs settings={settings} setStrays={setStrays} />
    </>
  );
}

export function StraysTab(props: StraysTabProps): JSX.Element {
  const { strays, settings, setStrays, frameCount } = props;
  const counts = strayCounts(strays.frames);
  const hint = hintOf(props, counts);
  const where = frameCount > 1 ? tn(frameCount, "found on {n} frame", "found on {n} frames") : t("found on this frame");
  return (
    <Body className="strays-section">
      <div class="tab-count"><b class="tab-big">{strays.frames.size ? counts.all : "…"}</b><span class="panel-hint">{where}{counts.pixels ? ` · ${counts.pixels} px` : ""}</span></div>
      {hint && <p class="panel-hint">{hint}</p>}
      <Cap>{t("look for")}<HelpTip title={t("strays")} guide={{ page: "app-edit", anchor: "strays" }} /></Cap>
      <KindRows settings={settings} setStrays={setStrays} counts={counts} />
      <LookKnobs {...props} />
      <StraysFoot {...props} counts={counts} />
    </Body>
  );
}

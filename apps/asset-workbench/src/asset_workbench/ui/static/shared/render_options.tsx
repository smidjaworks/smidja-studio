// "render options": the knobs every maker asks the same way (gaps canvas 2026-11-15, 5A). How
// many seeds, whether the first is the source's own, snapping the results to its colours, and
// passing the pipeline's prompt enhancer: one fold, in the same place in a variant, edit with a
// pipeline, change view, make moves and a frame set's edit. Folded, its bar says what is set, so
// the dialog stays about the words. A maker passes only the knobs it has (clips are not snapped);
// what is its own (what is not wanted, in make moves) goes in as children, under the ticks.
// A variant, edit with a pipeline and change view also pass generate's knobs (`knobs`, edit_knobs.tsx), drawn
// under the seeds and said in the bar after the seed.
//
// The values stay each maker's own preferences; whether the fold is open is one choice for all.

import type { ComponentChildren, JSX } from "preact";
import { FoldSection } from "../ui/fold_section.js";
import { Check, Segmented, checkedOf } from "../ui/toggles.js";
import { HelpTip } from "../ui/help_tip.js";
import { joined } from "../lib/format.js";
import { usePref } from "../lib/prefs.js";
import { t, tn } from "../lib/i18n.js";
import { SNAP_COLOURS } from "./edit_render.js";
import { backdropSummary } from "./backdrop.js";
import type { BackdropChoice } from "./backdrop.js";
import { BackdropField } from "./backdrop_field.js";

// The seeds a maker offers, the same everywhere.
export const SEED_CHOICES = [1, 2, 4, 8];
export const isSeedChoice = (count: unknown): boolean => SEED_CHOICES.includes(count as number);

type Tick = { checked: boolean; onChange: (isOn: boolean) => void };
// Starting from the source's seed: `seed` is it, `fits` whether the seeds after it stay in range.
type SeedTick = Tick & { seed: number | null | undefined; fits: boolean };
// Snapping: `label` when the colours are not "its" (a set's, a reference's).
type SnapChoice = Tick & { label?: string };

// The background asked for, and the words these renders send (they may name their own).
type BackdropAsked = { choice: BackdropChoice; prompts: ReadonlyArray<string> };

type RenderOptionsProps = {
  seeds: number;
  onSeeds: (count: number) => void;
  // "seeds each" where a maker renders several things (a side, a move) with the seeds.
  each?: boolean;
  // The maker sends one seed whatever is chosen (every frame of a set, so they stay alike).
  oneSeed?: boolean;
  fromSeed?: SeedTick | null;
  snap?: SnapChoice | null;
  // Only a maker of pictures has it: a clip keeps its picture's.
  backdrop?: BackdropAsked | null;
  // Only a pipeline with a prompt enhancer has it.
  enhancer?: Tick | null;
  // More knobs: their fields under the seeds, and what the bar says of them.
  knobs?: { summary: string[]; fields: ComponentChildren } | null;
  children?: ComponentChildren;
};


// What the folded bar says: every knob the maker has, in the order they are drawn.
function optionsSummary({ seeds, oneSeed, fromSeed, snap, enhancer, knobs, backdrop }: RenderOptionsProps): string {
  return joined(
    tn(oneSeed ? 1 : seeds, "{n} seed", "{n} seeds"),
    fromSeed ? (fromSeed.checked && fromSeed.fits ? t("from its seed") : t("new seeds")) : "",
    ...(knobs ? knobs.summary : []),
    backdrop ? backdropSummary(backdrop.choice.value) : "",
    snap ? (snap.checked ? t("snapped to its colours") : t("snap off")) : "",
    enhancer ? (enhancer.checked ? t("enhancer skipped") : t("enhancer on")) : "",
  );
}

// Each tick's help: its section of the guide, which says what it does (canvas 2026-11-16, TA).
const SeedHelp = (): JSX.Element => <HelpTip title={t("start from its seed")} guide={{ page: "app-assets", anchor: "start-from-its-seed" }} />;

const SnapHelp = (): JSX.Element => <HelpTip title={t("snap to its colours")} guide={{ page: "app-assets", anchor: "snap-to-its-colours" }} />;

const EnhancerHelp = (): JSX.Element => <HelpTip title={t("skip the prompt enhancer")} guide={{ page: "app-assets", anchor: "skip-the-prompt-enhancer" }} />;

function SeedRow({ fromSeed, seeds }: { fromSeed: SeedTick; seeds: number }): JSX.Element {
  const isOn = fromSeed.checked && fromSeed.fits;
  return (
    <div class="ropt-tick row gap-10">
      <Check label={t("start from its seed ({seed})", { seed: fromSeed.seed })} checked={isOn} disabled={!fromSeed.fits} help={<SeedHelp />}
        title={fromSeed.fits ? "" : t("too high to count on from")} onChange={(event) => fromSeed.onChange(checkedOf(event))} />
      {isOn && seeds > 1 && <span class="hint">{t("the other seeds follow it")}</span>}
      {!fromSeed.fits && <span class="hint">{t("too high to count on from")}</span>}
    </div>
  );
}

// The two ticks as every maker draws them, the ask bar's panel (ask_how.tsx) too.
export const SnapTick = ({ label, checked, onChange }: SnapChoice): JSX.Element => (
  <Check label={label || t("snap to its colours ({n})", { n: SNAP_COLOURS })} checked={checked} help={<SnapHelp />}
    onChange={(event) => onChange(checkedOf(event))} />);

export const EnhancerTick = ({ checked, onChange }: Tick): JSX.Element => (
  <Check label={t("skip the prompt enhancer (faster)")} checked={checked} help={<EnhancerHelp />}
    onChange={(event) => onChange(checkedOf(event))} />);

export function RenderOptions(props: RenderOptionsProps): JSX.Element {
  const { seeds, onSeeds, each = false, oneSeed = false, fromSeed, snap, enhancer, knobs, backdrop, children } = props;
  const [isOpen, setOpen] = usePref("render_options.open", false, { scope: "global" });
  const seedsLabel = each ? t("seeds each") : t("seeds");
  return (
    <FoldSection title={t("render options")} summary={optionsSummary(props)} open={isOpen} onOpen={setOpen} className="ropt">
      <div class="ropt-seeds"><span class="ropt-cap">{seedsLabel}</span>
        <Segmented label={seedsLabel} value={oneSeed ? 1 : seeds} onChange={onSeeds} disabled={oneSeed}
          options={SEED_CHOICES.map((count) => [count, String(count)] as [number, string])} />
        {oneSeed && <span class="hint">{t("one seed for all, so they stay alike")}</span>}</div>
      {knobs?.fields}
      {backdrop && <div class="ropt-seeds"><span class="ropt-cap">{t("background")}<HelpTip title={t("background")} guide={{ page: "app-assets", anchor: "background" }} /></span>
        <BackdropField backdrop={backdrop.choice} prompts={backdrop.prompts} none={t("keep its background")} /></div>}
      {fromSeed && fromSeed.seed != null && <SeedRow fromSeed={fromSeed} seeds={seeds} />}
      {snap && <SnapTick {...snap} />}
      {enhancer && <div class="ropt-tick row gap-10"><EnhancerTick {...enhancer} /></div>}
      {children}
    </FoldSection>
  );
}

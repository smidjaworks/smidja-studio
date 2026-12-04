// Settings › features (canvas "Features on and off" 2026-11-03, F1): every place of the rail, in
// the rail's order, each a row with the rail's icon and words, the version it came in and its
// switch; then the parts of a place (the board's chat), each under its place's icon. Only the
// catalog, the levels, the story and the board's chat can be turned off (those last three are
// experimental); every other place is locked on, its switch drawn disabled with a lock, since
// the flow runs through it. Turning one goes to the server (state/flags.tsx), and the page
// reloads, drawn afresh from the new switches.
//
// This is the one component that names flags: it edits them. Everything else is handed lists in
// which a feature that is off does not exist (lib/flags.ts; tests/ui/test_flags_boundary.py).
// The rows are also what settings' search finds, under "features ›" (`useFeatureSearchRows`).

import { useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import { useFlags } from "../state/flags.js";
import { NAV_ITEMS } from "../lib/nav.js";
import { iconOf } from "../ui/nav_rail.js";
import { ExperimentalMark } from "../ui/experimental_mark.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { Switch } from "../ui/toggles.js";
import { CouldNotLoad } from "../ui/empty.js";
import { errorText, t, tw } from "../lib/i18n.js";

type Feature = Schema<"Feature">;
type Place = (typeof NAV_ITEMS)[number];

// A feature as settings' search reads it: its words, under the features section.
export type FeatureSearchRow = { id: string; section: "features"; label: string; hint: string; feature: Feature };

// The rail's own entry for a place (a part's: its parent's), which names its icon and its words.
function placeOf(feature: Feature): Place | undefined {
  return NAV_ITEMS.find((item) => (item.feature ?? item.id) === feature.id);
}

const iconPlaceOf = (feature: Feature): Place | undefined =>
  feature.kind === "part" ? NAV_ITEMS.find((item) => (item.feature ?? item.id) === feature.parent) : placeOf(feature);

// The parts of a place the server describes, in its order.
const partsOf = (features: ReadonlyArray<Feature>): Feature[] => features.filter((feature) => feature.kind === "part");

// The places the server describes, in the rail's order.
function placesInRailOrder(features: ReadonlyArray<Feature>): Feature[] {
  const railIndex = (feature: Feature): number => NAV_ITEMS.findIndex((item) => (item.feature ?? item.id) === feature.id);
  return features.filter((feature) => feature.kind === "place").sort((a, b) => railIndex(a) - railIndex(b));
}

const nameOf = (feature: Feature): string => placeOf(feature)?.label ?? feature.label;
const hintOf = (feature: Feature): string => placeOf(feature)?.title ?? feature.hint;

// Every place as a row the settings search can find.
export function useFeatureSearchRows(): FeatureSearchRow[] {
  const { answer } = useFlags();
  const features = answer?.features ?? [];
  return [...placesInRailOrder(features), ...partsOf(features)].map((feature) => ({
    id: "feature:" + feature.id, section: "features", label: nameOf(feature), hint: hintOf(feature), feature,
  }));
}

// Turning one feature: the switch shows what was asked until the page reloads, or the refusal.
function useTurn(feature: Feature): { isOn: boolean; refusal: string | null; turn: (on: boolean) => void } {
  const { change } = useFlags();
  const [asked, setAsked] = useState<boolean | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);
  const turn = (on: boolean): void => {
    setAsked(on);
    setRefusal(null);
    change({ [feature.id]: on }).catch((error: unknown) => { setAsked(null); setRefusal(errorText(error)); });
  };
  return { isOn: asked ?? feature.on, refusal, turn };
}

type FeatureNameProps = { feature: Feature };

// The rail's icon, the place's name, and "experimental" when it is.
function FeatureName({ feature }: FeatureNameProps): JSX.Element {
  const Icon = iconOf(iconPlaceOf(feature)?.icon ?? "");
  return (
    <>
      {Icon && <Icon size={20} className="set-row-icon" />}
      {tw(nameOf(feature))}
      <ExperimentalMark item={feature} />
    </>
  );
}

type FeatureRowProps = { feature: Feature; crumb?: Children };

// A feature switched on that is off all the same says what it stands on (levels and story on the
// catalog, web search on the board's chat): "off while catalog is off".
function heldBack(feature: Feature, features: ReadonlyArray<Feature>): string {
  if (!feature.on || feature.enabled || !feature.blocked_by.length) return "";
  const names = feature.blocked_by.map((id) => { const needed = features.find((one) => one.id === id); return needed ? tw(nameOf(needed)) : id; });
  return " · " + t("off while {name} is off", { name: names.join(", ") });
}

export function FeatureRow({ feature, crumb = null }: FeatureRowProps): JSX.Element {
  const { isOn, refusal, turn } = useTurn(feature);
  const { answer } = useFlags();
  const name = tw(nameOf(feature));
  return (
    <SettingRow label={<FeatureName feature={feature} />} hint={tw(hintOf(feature)) + heldBack(feature, answer?.features ?? [])} crumb={crumb} error={refusal}>
      <span class="set-added">{t("added in {version}", { version: feature.added_in })}</span>
      {feature.locked
        ? <Switch locked checked={feature.on} ariaLabel={name} label={t("always on")}
            title={t("the flow runs through it, so it stays on")} />
        : <Switch checked={isOn} ariaLabel={name}
            onChange={(event) => turn((event.currentTarget as HTMLInputElement).checked)} />}
    </SettingRow>
  );
}

// The section's body under its head: every place, then every part of one.
export function FeaturesSection(): JSX.Element {
  const { answer } = useFlags();
  if (!answer) return <CouldNotLoad inline title={t("the features could not be read")} retry={t("reload the page")} onRetry={() => location.reload()} />;
  return (
    <>
      <p class="set-quiet">{t("a change reloads the page")}</p>
      <SettingGroup label={t("places")} title={t("places")}>
        {placesInRailOrder(answer.features).map((feature) => <FeatureRow key={feature.id} feature={feature} />)}
      </SettingGroup>
      {partsOf(answer.features).length > 0 && <SettingGroup label={t("parts of a place")} title={t("parts of a place")}>
        {partsOf(answer.features).map((feature) => <FeatureRow key={feature.id} feature={feature} />)}
      </SettingGroup>}
    </>
  );
}

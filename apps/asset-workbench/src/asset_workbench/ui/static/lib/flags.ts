// Feature flags (settings › features), applied where a registry is read. An entry of a list the
// page already keeps (a place in nav.json, a palette command, a keymap scope) names the feature it
// belongs to as `feature: "<id>"`; an entry naming none is always there. Each registry's accessor
// (lib/route.ts's places and paths, lib/commands.ts's offers, lib/keymaps.ts's scopes) answers its
// list already filtered, so the rail, the router, the palette, settings and every component get a
// list in which a feature that is off simply does not exist, and none of them asks about flags.
//
// This module, state/flags.tsx (which reads the server's answer once) and those accessors are the
// only page code that knows flags (tests/ui/test_flags_boundary.py). What is off is held here,
// for the whole page: until the server has said, and should it not answer, every feature is on.

export type Flagged = { feature?: string };
export type IsEnabled = (feature: string) => boolean;

// The features the server says are not enabled. Kept as what is off, not what is on, so a tag the
// server does not know (an older server, a typo) stays on rather than vanishing.
let notEnabled: ReadonlySet<string> = new Set();

// `items` without the entries whose feature is not enabled; their order is kept.
export function withFeatures<T extends Flagged>(items: ReadonlyArray<T>, isEnabled: IsEnabled): T[] {
  return items.filter((item) => !item.feature || isEnabled(item.feature));
}

export function isEnabled(feature: string): boolean {
  return !notEnabled.has(feature);
}

// `items` as the page shows them now: withFeatures with what the server said.
export function enabledOnly<T extends Flagged>(items: ReadonlyArray<T>): T[] {
  return withFeatures(items, isEnabled);
}

// What the server answered: each feature's id and whether it is enabled.
export function takeFeatures(features: ReadonlyArray<{ id: string; enabled: boolean }>): void {
  notEnabled = new Set(features.filter((feature) => !feature.enabled).map((feature) => feature.id));
}

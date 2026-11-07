// lib/nav.json, the places rail's items, typed. The list stays JSON (the server's feature registry
// and the tests read it too); the browser loads it as a JSON module, so this import keeps its
// `with` through the compile (ui/pagebuild.py runs esbuild with --supported:import-attributes).

import NAV from "./nav.json" with { type: "json" };

// One place. Every place names an icon, and a half only as make or build (tests/ui/test_nav.py).
export type NavItem = {
  id: string;
  label: string;
  path: string;
  icon: string;
  heading?: string;
  half?: "make" | "build";
  group?: string;
  title?: string;
  aliases?: string[];
  // The feature it belongs to (settings › features, lib/flags.ts).
  feature?: string;
};

export const NAV_ITEMS: NavItem[] = NAV as NavItem[];

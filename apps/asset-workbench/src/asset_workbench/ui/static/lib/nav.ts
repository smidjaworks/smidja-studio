// lib/nav.json, the places rail's items, typed. The list stays JSON (the server's feature registry
// and the tests read it too); the browser loads it as a JSON module, so this import keeps its
// `with` through the compile (ui/pagebuild.py runs esbuild with --supported:import-attributes).

import NAV from "./nav.json" with { type: "json" };
import type { GuidePlace } from "./guide_link.js";

// One place. Every place names an icon, and a half only as make or build (tests/ui/test_nav.py).
// `guide` is the page of the guide that tells of it, and a section of it when one does: what its
// "?" and F1 open (canvas 2026-11-17, T2; tests/ui/test_guide_places.py holds it to the guide).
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
  guide: GuidePlace;
};

export const NAV_ITEMS: NavItem[] = NAV as NavItem[];

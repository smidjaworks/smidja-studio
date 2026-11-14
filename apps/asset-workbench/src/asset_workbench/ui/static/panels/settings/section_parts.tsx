// What every section's page is made of (pages.tsx, service_pages.tsx): its head, and a group of
// settings in rows.

import type { JSX } from "preact";
import { SettingGroup } from "../../ui/setting_row.js";
import { tw } from "../../lib/i18n.js";
import { SettingLine } from "./controls.js";
import type { Section, SettingRowDef } from "./sections.js";
import type { SettingsState } from "./state.js";

export type PageProps = { state: SettingsState; section: Section };

type SectionHeadProps = { section: Section; tools?: Children };

// What the section is and what it is for, with its own tools at the end (a test, a reset).
export function SectionHead({ section, tools = null }: SectionHeadProps): JSX.Element {
  const Icon = section.icon;
  return (
    <div class="set-head">
      <span class="set-head-icon" aria-hidden="true"><Icon size="lg" /></span>
      <span class="set-head-words"><h3>{tw(section.name)}</h3><span>{tw(section.about)}</span></span>
      {tools && <span class="set-head-tools">{tools}</span>}
    </div>
  );
}

type RowGroupProps = { state: SettingsState; label: string; rows: SettingRowDef[]; titled?: boolean };

// Some settings as one group of rows; `titled` draws the label as its head (a provider's name
// over its rows). No rows, no group.
export function RowGroup({ state, label, rows, titled = false }: RowGroupProps): JSX.Element | null {
  if (!rows.length) return null;
  return (
    <SettingGroup label={label} title={titled ? label : null}>
      {rows.map((row) => <SettingLine key={row.id} state={state} id={row.id} />)}
    </SettingGroup>
  );
}

// A section's rows, as the server and the page list them.
export const rowsOf = (state: SettingsState, section: string): SettingRowDef[] => state.rows.filter((row) => row.section === section);

// Budget mode: what the level loads in memory (each background, tileset, prop picture and sprite
// sheet at four bytes a pixel, a sheet or picture used several times once), against the level's budget. The middle
// shows the total, a bar by kind and the biggest costs; the right column sets the budget and says
// where room can be saved (a sheet packed far bigger than the game draws it). The server measures
// (features/catalog/level_budget.py) each time the mode opens; the budget itself is the page's level's, so a
// change shows before it is saved.

import type { JSX } from "preact";
import { bytesText } from "../../lib/format.js";
import * as api from "../../lib/api.js";
import { NumberField } from "../../ui/fields.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconImage } from "../../ui/icons.js";
import { useAnswer } from "../../lib/hooks.js";
import type { Level, LevelPatch } from "./model.js";

type Budget = Schema<"LevelBudget">;
type Cost = Budget["items"][number];

const KINDS = [["sheet", "sprite sheets"], ["prop", "props"], ["background", "backgrounds"], ["tileset", "tilesets"]] as const;
const MB = 1024 * 1024;

export function useBudget(areaId: string, isOn: boolean, onError: (error: Error) => void): Budget | null {
  const [budget] = useAnswer(() => (isOn ? api.levels.budget(areaId) : null), [areaId, isOn], { onError });
  return isOn ? budget : null;
}

// The total against the budget, and whether it fits.
function BudgetTotal({ budget, budgetMb }: { budget: Budget; budgetMb: number }): JSX.Element {
  const left = budgetMb * MB - budget.total;
  return (
    <div class="lv-budget-total">
      <b>{bytesText(budget.total)}</b>
      <span class="hint">of a {budgetMb} MB budget for this level</span>
      <span class={"chip " + (left >= 0 ? "ok" : "warn")}>{left >= 0 ? `fits · ${bytesText(left)} left` : `over by ${bytesText(-left)}`}</span>
    </div>
  );
}

// The bar by kind, the budget's line on it when over, and its legend.
function BudgetBar({ budget, budgetMb }: { budget: Budget; budgetMb: number }): JSX.Element {
  const limit = budgetMb * MB;
  const scale = Math.max(limit, budget.total);
  const byKind = KINDS.map(([kind, label]) => [kind, label, budget.items.filter((item) => item.kind === kind).reduce((sum, item) => sum + item.bytes, 0)] as const);
  return (
    <>
      <div class="lv-budget-bar" role="img" aria-label={`${bytesText(budget.total)} of ${budgetMb} MB`}>
        {byKind.map(([kind, label, bytes]) => bytes > 0 && <span key={kind} class={"k-" + kind} title={`${label} ${bytesText(bytes)}`}
          style={`width:${(bytes * 100) / scale}%`}></span>)}
        {budget.total > limit && <i class="lv-budget-limit" style={`left:${(limit * 100) / scale}%`}></i>}
      </div>
      <div class="lv-budget-legend">{byKind.map(([kind, label, bytes]) => <span key={kind}><i class={"k-" + kind}></i>{label} {bytesText(bytes)}</span>)}</div>
    </>
  );
}

function CostTable({ items }: { items: Cost[] }): JSX.Element {
  const top = items[0]?.bytes || 1;
  return (
    <table class="game-table lv-costs" aria-label="biggest costs">
      <thead><tr><th>what</th><th>size</th><th>memory</th><th></th></tr></thead>
      <tbody>{items.map((item, at) => <tr key={at}>
        <td><b>{item.name}</b> <span class="hint">{item.kind}{item.uses.length ? ` · ${item.uses.join(", ")}` : ""}</span></td>
        <td class="mono dim">{item.w} × {item.h}</td>
        <td class="mono">{bytesText(item.bytes)}</td>
        <td class="lv-cost-bar"><span class={"k-" + item.kind} style={`width:${(item.bytes * 100) / top}%`}></span></td>
      </tr>)}</tbody>
    </table>
  );
}

export function BudgetMain({ budget, budgetMb }: { budget: Budget | null; budgetMb: number }): JSX.Element {
  if (!budget) return <div class="lv-budget"><Loading inline>measuring the level…</Loading></div>;
  return (
    <div class="lv-budget">
      <BudgetTotal budget={budget} budgetMb={budgetMb} />
      <BudgetBar budget={budget} budgetMb={budgetMb} />
      <span class="cap">biggest costs</span>
      {budget.items.length === 0
        ? <EmptyState inline icon={IconImage} title="nothing to weigh yet">Link pictures to the backgrounds, and place sprites
            whose slots have sheets.</EmptyState>
        : <CostTable items={budget.items} />}
    </div>
  );
}

type BudgetPanelProps = { budget: Budget | null; level: Level; onChange: (patch: LevelPatch) => void };

export function BudgetPanel({ budget, level, onChange }: BudgetPanelProps): JSX.Element {
  const tips = budget ? budget.items.filter((item) => item.smaller !== null && item.smaller !== undefined) : [];
  return (
    <div class="lv-inspect">
      <div class="lv-inspect-head"><b>budget</b><span class="hint">what the game keeps in memory for this level</span></div>
      <NumberField label="budget" unit="MB" min={1} max={65536} value={String(level.budget_mb)}
        onInput={(e) => { const typed = Number(e.currentTarget.value); if (e.currentTarget.value !== "" && typed >= 1 && typed <= 65536) onChange({ budget_mb: Math.round(typed) }); }} />
      <p class="hint">A picture costs four bytes a pixel, as Godot keeps a 2D texture. A sheet several sprites play is loaded once.</p>
      <span class="cap">to save room</span>
      {tips.length === 0
        ? <p class="hint">{budget ? "Every sheet is packed near the size the game draws it." : ""}</p>
        : tips.map((item, at) => <div key={at} class="lv-finding warn"><b>{item.name}</b>
            <span class="hint">{`Drawn ${item.drawn_h} px tall in the game from ${item.frame_h} px frames. Packed at twice game size it takes ` +
              `${bytesText(item.smaller ?? 0)} instead of ${bytesText(item.bytes)}.`}</span></div>)}
    </div>
  );
}

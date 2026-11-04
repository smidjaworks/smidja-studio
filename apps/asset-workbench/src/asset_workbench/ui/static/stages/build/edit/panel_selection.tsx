// The panel's selection tab: a rule picks pixels on this frame or the checked ones, laid on as
// `combine` says (shift on select adds, alt takes away), then one action works on them all; the
// tools paint inside them while they are held. What each rule takes is its button's title
// (select.ts has the arithmetic).

import type { JSX } from "preact";
import { Check, Segmented } from "../../../ui/toggles.js";
import { ColorBox } from "../../../ui/color_box.js";
import { Pills } from "./pills.js";
import { HOWS, MODES } from "./select.js";
import type { How, SelectRule } from "./select.js";
import { checkedOf } from "./inputs.js";
import { Body, Cap, Range } from "./panel_parts.js";
import type { Scope } from "./panel_parts.js";
import type { OnSample } from "./tools/index.js";
import type { SelectionAct } from "./selecting.js";

type ActButtonProps = { kind: SelectionAct; label: string; keyName: string; title: string; isDanger?: boolean; isNone: boolean; onAct: (kind: SelectionAct) => void };

function ActButton({ kind, label, keyName, title, isDanger = false, isNone, onAct }: ActButtonProps): JSX.Element {
  return (
    <button type="button" class={"btn tonal small sel-act" + (isDanger ? " danger-text" : "")} disabled={isNone}
      title={title} onClick={() => onAct(kind)}>
      {keyName && <kbd class="sel-key">{keyName}</kbd>}<span>{label}</span>
    </button>
  );
}

type SelectionActsProps = { shade: number; isNone: boolean; hasFrame: boolean; onAct: (kind: SelectionAct) => void; onInvert: () => void; onNone: () => void };

// What to do to the selected pixels, and invert and none.
function SelectionActs({ shade, isNone, hasFrame, onAct, onInvert, onNone }: SelectionActsProps): JSX.Element {
  const act = { isNone, onAct };
  return (
    <div class="selection-acts" role="group" aria-label="on the selection">
      <ActButton kind="erase" label="erase" keyName="Del" title="clear the selected pixels (Del)" isDanger {...act} />
      <ActButton kind="fill" label="fill" keyName="" title="paint the selected pixels the colour, whole" {...act} />
      <ActButton kind="recolour" label="recolour" keyName="" title="the colour's hue on the selected pixels, their lightness kept" {...act} />
      <ActButton kind="darker" label="darker" keyName="" title={`${shade}% of the way to black`} {...act} />
      <ActButton kind="lighter" label="lighter" keyName="" title={`${shade}% of the way to white`} {...act} />
      <button type="button" class="btn tonal small sel-act" disabled={!hasFrame} title="select what is not selected (ctrl+shift+i)"
        onClick={onInvert}><kbd class="sel-key">^⇧I</kbd><span>invert</span></button>
      <button type="button" class="btn tonal small sel-act" disabled={isNone} title="drop the selection (ctrl+d, esc)"
        onClick={onNone}><kbd class="sel-key">Esc</kbd><span>none</span></button>
    </div>
  );
}

type KeepOutlineProps = { select: SelectRule; outline: string | null; setSelect: (patch: Partial<SelectRule>) => void };

// The mismatch rule's "keep outline colour", and the colour it kept out.
function KeepOutline({ select, outline, setSelect }: KeepOutlineProps): JSX.Element {
  return (
    <div class="selection-keep">
      <Check label="keep outline colour" checked={select.keepOutline}
        title="never take the edge's commonest colour: a drawn outline is always unlike the fill"
        onChange={(e) => setSelect({ keepOutline: checkedOf(e) })} />
      {select.keepOutline && outline &&
        <span class="panel-meta" title="the colour kept out"><i class="selection-swatch" style={`background:${outline}`}></i>{outline}</span>}
    </div>
  );
}

export type SelectionTabProps = {
  select: SelectRule; setSelect: (patch: Partial<SelectRule>) => void; how: How; setHow: (how: How) => void;
  count: number; outline: string | null; target: string; active: number; hasFrame: boolean;
  colour: string; setColour: (colour: string) => void; palette: () => string[]; sample: OnSample | null;
  onSelect: (event?: MouseEvent) => void; onInvert: () => void; onNone: () => void; onAct: (kind: SelectionAct) => void; scope: Scope;
};

export function SelectionTab({
  select, setSelect, how, setHow, count, outline, target, active, hasFrame, colour, setColour, palette, sample,
  onSelect, onInvert, onNone, onAct, scope,
}: SelectionTabProps): JSX.Element {
  const isMismatch = select.mode === "mismatch";
  return (
    <Body scope={scope} className="selection-section">
      <div class="tab-count">
        <b class="tab-big">{count ? `${count} px` : "none"}</b>
        <span class="panel-hint">{count ? `selected on frame ${active + 1} · ants on the picture` : "nothing selected on this frame"}</span>
      </div>
      <Cap>pick by</Cap>
      <Segmented className="pills" label="select" value={select.mode} options={MODES} onChange={(mode: string) => setSelect({ mode })} />
      <Range label="width" unit="px" min="1" max="8" value={select.width} onInput={(width) => setSelect({ width })} />
      {isMismatch &&
        <Range label="tolerance" title="how unlike the pixel further in an edge pixel must be (a Lab distance)"
          min="1" max="100" value={select.tolerance} onInput={(tolerance) => setSelect({ tolerance })} />}
      <Pills label="combine" value={how} options={HOWS} onPick={setHow} />
      <button class="btn filled small" disabled={!hasFrame} title="shift adds to the selection, alt takes from it"
        onClick={onSelect}>select on {target}</button>
      {isMismatch && <KeepOutline select={select} outline={outline} setSelect={setSelect} />}
      <Cap>do to it</Cap>
      <SelectionActs shade={select.shade} isNone={!count} hasFrame={hasFrame} onAct={onAct} onInvert={onInvert} onNone={onNone} />
      <div class="knob-row pill-row">
        <span class="row-label">colour</span>
        <ColorBox label="fill and recolour colour" value={colour} palette={palette} onSample={sample} onInput={(e) => setColour(e.currentTarget.value)} />
      </div>
      <Range label="step" unit="%" title="how far darker and lighter go toward black or white" min="5" max="60"
        value={select.shade} onInput={(shade) => setSelect({ shade })} />
      <p class="panel-hint tab-foot">tools paint inside it · each action is one undo step; making or dropping it is not</p>
    </Body>
  );
}

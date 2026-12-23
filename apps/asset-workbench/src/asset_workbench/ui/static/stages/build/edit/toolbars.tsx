// The two bars around the canvas: the options bar along the top, which
// follows the tool in hand, and the tool rail down the left. Both are
// props-only; index.tsx owns the settings they show, and each tool its own
// options (tools/).

import { Fragment } from "preact";
import type { ComponentChildren, JSX } from "preact";
import { IconRedo, IconUndo } from "../../../ui/icons.js";
import { TOOLS } from "./tools/index.js";
import type { CanvasBar, OnSample, Tool, TransformBar } from "./tools/index.js";
import { firstKeyOf, keyOf, withKey } from "../../../lib/keymap.js";
import type { EditSettings, SettingsPatch } from "./settings.js";
import type { NearbyShades } from "./pixels.js";
import { t, tw } from "../../../lib/i18n.js";
import { IconButton } from "../../../ui/icon_button.js";

type OptionsBarProps = {
  tool: Tool;
  settings: EditSettings;
  setSettings: (patch: SettingsPatch) => void;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
  palette: () => string[];
  sample?: OnSample | null;
  shades?: NearbyShades | null;
  transform?: TransformBar | null;
  canvas?: CanvasBar | null;
  // The switch between by hand and with AI, first in the bar.
  way?: ComponentChildren;
};

// `tool` is the record of the tool in effect -- the hand while space is
// held, the restore brush while alt is -- not just the one selected. Too many options for the
// window scroll in their own part; undo and redo stay at the bar's end.
export function OptionsBar({
  tool, settings, setSettings, canUndo, canRedo, onUndo, onRedo, palette, sample = null, shades = null, transform = null, canvas = null, way = null,
}: OptionsBarProps): JSX.Element {
  const Options = tool.Options;
  return (
    <div class="edit-options">
      <div class="tool-options">
        {way}
        <span class="tool-name">
          <span class="tool-glyph"><tool.Icon size="sm" /></span>
          {tw(tool.label)}
        </span>
        <span class="vsep"></span>
        {Options &&
          <Options tool={tool} settings={settings} setSettings={setSettings} palette={palette} sample={sample} shades={shades} transform={transform} canvas={canvas} />}
      </div>
      <IconButton icon={IconUndo} look="square-btn" label={t("undo")} hint={withKey(t("undo"), keyOf("edit", "undo"))} disabled={!canUndo} onClick={onUndo} />
      <IconButton icon={IconRedo} look="square-btn" label={t("redo")} hint={withKey(t("redo"), firstKeyOf("edit", "redo"))} disabled={!canRedo} onClick={onRedo} />
    </div>
  );
}

type ToolRailProps = { current: string; onPick: (id: string) => void };

export function ToolRail({ current, onPick }: ToolRailProps): JSX.Element {
  return (
    <div class="tool-rail">
      {TOOLS.map((tool) => (
        <Fragment key={tool.id}>
          {tool.sep && <span class="rail-sep"></span>}
          <button type="button"
            class={"tool" + (tool.id === current ? " on" : "")}
            aria-label={tw(tool.label)} aria-pressed={tool.id === current}
            title={withKey(tw(tool.label), keyOf("edit.tools", "tool." + tool.id))}
            onClick={() => onPick(tool.id)}
          >
            <tool.Icon size="lg" />
          </button>
        </Fragment>
      ))}
    </div>
  );
}

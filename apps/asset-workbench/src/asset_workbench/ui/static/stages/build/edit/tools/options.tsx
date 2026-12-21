// Pieces more than one tool puts in the options bar.

import type { ComponentChildren, JSX } from "preact";
import { Pills } from "../pills.js";
import { inWords } from "../anchors.js";
import { HOWS } from "../select.js";
import { ColorBox } from "../../../../ui/color_box.js";
import type { EditSettings, SettingsPatch } from "../settings.js";
import type { OnSample, ToolOptionsProps } from "./types.js";
import { t } from "../../../../lib/i18n.js";

type SwatchProps = {
  settings: EditSettings;
  setSettings: (patch: SettingsPatch) => void;
  palette: () => string[];
  sample?: OnSample | null;
};

// `palette` gives the frame's own colours as the picker opens; `sample` arms its pipette (ColorBox onSample).
export function Swatch({ settings, setSettings, palette, sample = null }: SwatchProps): JSX.Element {
  return (
    <span class="option">{t("colour")}
      <ColorBox label={t("colour")} value={settings.colour} palette={palette} onSample={sample}
        onInput={(e) => setSettings({ colour: e.currentTarget.value })} />
    </span>
  );
}

// A select tool's part: its own knobs (`children`), then new, add or take.
export function HowOptions({ settings, setSettings, children }: ToolOptionsProps & { children?: ComponentChildren }): JSX.Element {
  return (
    <>
      {children}
      <Pills value={settings.selectHow} options={inWords(HOWS)} onPick={(selectHow) => setSettings({ selectHow })} />
    </>
  );
}

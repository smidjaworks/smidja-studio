// The desktop window's own minimise, maximise (restore while maximised) and close, at the title
// bar's right end (desktop look canvas 2026-12-04, T5): the window has no Windows caption, so the
// page draws its buttons. 46px wide and the bar's height, in the theme's colours; close turns
// Windows' red on hover. Each asks the window (lib/shell.ts's askWindow); close goes through the
// window's own close, which asks first when quitting would lose work. Nothing in a browser.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { askWindow, inDesktopWindow } from "../lib/shell.js";
import { useMaximised } from "../lib/window_frame.js";
import { IconMinus, IconWindowMaximise, IconWindowRestore, IconX } from "./icons.js";
import { IconButton } from "./icon_button.js";

export function WindowControls(): JSX.Element | null {
  return inDesktopWindow() ? <WindowButtons /> : null;
}

function WindowButtons(): JSX.Element {
  const isMaximised = useMaximised();
  const sizeLabel = isMaximised ? t("restore") : t("maximise");
  return (
    <span class="window-controls" role="group" aria-label={t("window")}>
      <IconButton icon={IconMinus} size="sm" stroke={1.5} look="window-btn" label={t("minimise")} onClick={() => askWindow("minimise")} />
      <IconButton icon={isMaximised ? IconWindowRestore : IconWindowMaximise} size="sm" stroke={1.5} look="window-btn" label={sizeLabel}
        onClick={() => askWindow("maximise")} />
      <IconButton icon={IconX} size="sm" stroke={1.5} look="window-btn close" label={t("close")} onClick={() => askWindow("close")} />
    </span>
  );
}

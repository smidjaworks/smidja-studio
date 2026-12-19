// A long text cut to its first lines, opened whole on a click (TODO canvas 2026-12-19, 3). Under
// it, only when the lines do cut it, *show all* (then *show less*) and how long the text is. The
// cut is the CSS line clamp (`.clamp-text`, the lines in `--clamp-lines`), so it follows the width.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t, tc } from "../lib/i18n.js";
import { classes } from "../lib/format.js";
import { useElementSize } from "../lib/hooks.js";
import { IconChevronDown, IconChevronUp } from "./icons.js";

type ClampTextProps = {
  text: string;
  // How many lines show while it is shut.
  lines: number;
  // The text's own class (its font and colour); the clamp is added to it.
  className?: string;
  title?: string;
};

// Whether the shut text is cut, measured again as the box changes width.
function useIsCut(box: { current: HTMLElement | null }, text: string, lines: number, isOpen: boolean): boolean {
  const size = useElementSize(box, []);
  const [isCut, setCut] = useState(false);
  useEffect(() => {
    const element = box.current;
    if (element && !isOpen) setCut(element.scrollHeight > element.clientHeight + 1);
  }, [text, lines, isOpen, size.width]);
  return isCut;
}

export function ClampText({ text, lines, className = "", title }: ClampTextProps): JSX.Element {
  const box = useRef<HTMLParagraphElement | null>(null);
  const [isOpen, setOpen] = useState(false);
  const isCut = useIsCut(box, text, lines, isOpen);
  return (
    <>
      <p ref={box} class={classes(className, !isOpen && "clamp-text")} style={`--clamp-lines:${lines}`} title={title}>{text}</p>
      {(isCut || isOpen) && <div class="clamp-more">
        <button type="button" class="btn text small" aria-expanded={isOpen} onClick={() => setOpen(!isOpen)}>
          {isOpen ? t("show less") : t("show all")} {isOpen ? <IconChevronUp size="sm" /> : <IconChevronDown size="sm" />}</button>
        <span class="hint mono">{tc("text", "{n} characters", { n: text.length })}</span>
      </div>}
    </>
  );
}

// The page editor's row of tools (page.tsx): heading, bold, italic, list, to-do and quote put
// their markdown in at the selection; *link a thing…* a [[link]] to a thing on the board; the
// colour picker a colour as its `#hex`; *what the page takes* the markdown it reads, each put in
// when picked.

import type { ComponentType, JSX } from "preact";
import { keyOf, withKey } from "../../lib/keymap.js";
import { MenuButton } from "../../ui/menus.js";
import { ColorBox } from "../../ui/color_box.js";
import {
  IconBold, IconHeading, IconHelp, IconItalic, IconLink, IconList, IconQuote, IconTodo,
} from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { t } from "../../lib/i18n.js";
import { FIRST_COLOUR } from "./swatch_model.js";
import type { BoardColour } from "./swatch_model.js";
import { insert, lineKind, wrapIn } from "./page_text.js";

type AreaRef = { current: HTMLTextAreaElement | null };
type ColourPick = { colour: string; pick: (hex: string) => void };

// A tool's title, with its key when it has one.
const tipOf = (label: string, id: string | null): string => withKey(label, id ? keyOf("board.page", id) : "");

type ToolProps = {
  label: string;
  icon: ComponentType<IconProps>;
  keyId?: string | null;
  areaRef: AreaRef;
  onAct: (el: HTMLTextAreaElement) => void;
};

// One tool: an icon button that keeps the text's focus and acts on it.
function Tool({ label, icon: Icon, keyId = null, areaRef, onAct }: ToolProps): JSX.Element {
  return (
    <IconButton icon={Icon} label={label} hint={tipOf(label, keyId)}
      onMouseDown={(e) => e.preventDefault()} onClick={() => { if (areaRef.current) onAct(areaRef.current); }} />
  );
}

// What the page takes, each put in when picked.
const helpItems = (): MenuItem[] => [
  { id: "heading", label: <kbd>## </kbd>, desc: t("a heading; the first one names the page") },
  { id: "bold", label: <kbd>**bold**</kbd>, desc: t("bold; *italic*") },
  { id: "todo", label: <kbd>- [ ] </kbd>, desc: t("a to-do, ticked in the preview") },
  { id: "link", label: <kbd>[[thing]]</kbd>, desc: t("a thing on the board, shown from the preview") },
  { id: "colour", label: <kbd>`{FIRST_COLOUR}`</kbd>, desc: t("a colour, shown with its swatch") },
];

function putHelp(el: HTMLTextAreaElement, id: string, colour: string): void {
  if (id === "heading" || id === "todo") lineKind(el, id);
  else if (id === "bold") wrapIn(el, "**");
  else if (id === "link") insert(el, "[[]]", 2);
  else if (id === "colour") insert(el, "`" + colour + "`");
}

type PageToolsProps = { areaRef: AreaRef; names: string[]; colours: BoardColour[]; colourPick: ColourPick };

export function PageTools({ areaRef, names, colours, colourPick }: PageToolsProps): JSX.Element {
  const linkItems: MenuItem[] = names.length ? names.map((name) => ({ id: name, label: name }))
    : [{ id: "", label: t("nothing on the board has a name yet"), disabled: true }];
  return (
    <div class="bd-page-tools" role="toolbar" aria-label={t("put markdown in")}>
      <Tool label={t("heading")} icon={IconHeading} areaRef={areaRef} onAct={(el) => lineKind(el, "heading")} />
      <Tool label={t("bold")} icon={IconBold} keyId="bold" areaRef={areaRef} onAct={(el) => wrapIn(el, "**")} />
      <Tool label={t("italic")} icon={IconItalic} keyId="italic" areaRef={areaRef} onAct={(el) => wrapIn(el, "*")} />
      <span class="bd-page-sep"></span>
      <Tool label={t("list")} icon={IconList} areaRef={areaRef} onAct={(el) => lineKind(el, "list")} />
      <Tool label={t("to-do")} icon={IconTodo} areaRef={areaRef} onAct={(el) => lineKind(el, "todo")} />
      <Tool label={t("quote")} icon={IconQuote} areaRef={areaRef} onAct={(el) => lineKind(el, "quote")} />
      <span class="bd-page-sep"></span>
      <MenuButton className="bd-page-tool" label={<><IconLink size="md" />{t("link a thing…")}</>} title={t("a [[link]] to a thing on the board")}
        items={linkItems} onPick={(name) => areaRef.current && insert(areaRef.current, `[[${name}]]`)} />
      <span class="bd-page-colour" title={t("a colour, put in as its #hex")}>
        <ColorBox label={t("a colour")} value={colourPick.colour} onInput={(e) => colourPick.pick(e.currentTarget.value)}
          palette={colours.length ? () => colours.map((colour) => colour.hex) : null} paletteLabel={t("on the board")} />
      </span>
      <span class="grow"></span>
      <MenuButton label={t("what the page takes")} title={t("what the page takes")} icon={<IconHelp size="md" />}
        items={helpItems()} onPick={(id) => { if (areaRef.current) putHelp(areaRef.current, id, colourPick.colour); }} />
    </div>
  );
}

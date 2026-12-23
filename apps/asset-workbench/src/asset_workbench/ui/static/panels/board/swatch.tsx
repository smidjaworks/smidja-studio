// A swatch's colours (board palette canvas 2026-10-27: C as a sheet + D3). A double-click, Enter or
// the bar's "colours…" opens them in a sheet over the board's foot, as a page opens: a row per
// colour (a grip to drag it by, its colour and picker, its hex, a name such as coat or outline, ×).
// The names stand at the colours' places in `names` and go with them; the writer reads them with
// the colours (make.tsx). + adds a colour (D3): a new one with its picker open, the colours
// of a picture on the board, or shades of the chosen one. The sheet is one step of undo, as a
// page is; Escape closes it. What the colours are and how they change is swatch_model.ts's.

import type { JSX, TargetedEvent, TargetedPointerEvent } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { MenuButton } from "../../ui/menus.js";
import { TextField } from "../../ui/fields.js";
import { ColorBox } from "../../ui/color_box.js";
import { Drawer } from "../../ui/drawer.js";
import { IconGrip, IconPalette, IconPlus, IconX } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { t, tn } from "../../lib/i18n.js";
import { copyText } from "../../lib/download.js";
import { joined } from "../../lib/format.js";
import { useBanner } from "../../ui/banner.js";
import type { ItemPatch, PictureItem, SwatchItem } from "./model.js";
import { MAX_COLOURS, addItems, addTo, namesOf, withColours } from "./swatch_model.js";

const HEX6 = /^#?([0-9a-f]{6})$/i;
// Enter in a field leaves it: onEnter hears the input's own keydown, so its target is the input.
const leave = (e: KeyboardEvent) => (e.currentTarget as HTMLInputElement).blur();

type HexFieldProps = { value: string; label: string; onHex: (hex: string) => void };

// A hex typed in: kept as typed until it is a colour, then handed on.
function HexField({ value, label, onHex }: HexFieldProps): JSX.Element {
  const [text, setText] = useState(value);
  useEffect(() => { setText(value); }, [value]);
  const handleInput = (e: TargetedEvent<HTMLInputElement>) => {
    const typed = e.currentTarget.value.trim();
    setText(typed);
    const match = HEX6.exec(typed);
    if (match) onHex("#" + match[1].toLowerCase());
  };
  return <TextField bare className="select text bd-sw-hex" ariaLabel={label} value={text} maxLength={7}
    onInput={handleInput} onBlur={() => setText(value)} onEnter={leave} />;
}

type SwatchSheetProps = {
  item: SwatchItem;
  pictures?: ReadonlyArray<PictureItem>;
  coloursOf: (picture: PictureItem) => Promise<string[]>;
  saving?: string;
  onPatch: (patch: ItemPatch) => void;
  onClose: () => void;
};

type RowDrag = { from: number; over: number };

// The sheet's chosen row, a grip's drag, and the changes each makes to the swatch.
function useSwatchSheet({ item, pictures = [], coloursOf, onPatch }: SwatchSheetProps) {
  const [chosen, setChosen] = useState(item.colours.length ? 0 : -1);
  const [drag, setDrag] = useState<RowDrag | null>(null);
  const rowsRef = useRef<HTMLDivElement | null>(null);
  const colours = item.colours;
  const names = namesOf(item);
  const set = (nextColours: string[], nextNames: string[]) => onPatch(withColours(item, nextColours, nextNames));
  const move = (from: number, to: number) => {
    if (from === to || to < 0 || to >= colours.length) return;
    const nextColours = [...colours];
    const nextNames = [...names];
    nextColours.splice(to, 0, nextColours.splice(from, 1)[0]);
    nextNames.splice(to, 0, nextNames.splice(from, 1)[0]);
    set(nextColours, nextNames);
    setChosen(to);
  };
  const remove = (at: number) => {
    set(colours.filter((_, j) => j !== at), names.filter((_, j) => j !== at));
    setChosen((was) => Math.min(was, colours.length - 2));
  };
  // The picker of a colour just added opens on it.
  const openAt = (at: number) => requestAnimationFrame(() => {
    const box = rowsRef.current?.querySelector<HTMLElement>(`[data-at="${at}"] .color-box`);
    if (box) { box.focus({ preventScroll: true }); box.click(); }
  });
  const add = (id: string) => addTo(id, item, { pictures, coloursOf, patch: onPatch, chosen }).then((at) => {
    if (at >= 0) { setChosen(at); openAt(at); }
  });
  return { chosen, setChosen, drag, setDrag, rowsRef, colours, names, set, move, remove, add };
}

type SheetState = ReturnType<typeof useSwatchSheet>;

// Dragging a grip: the row under the pointer is where it goes.
function useRowDrag({ drag, setDrag, setChosen, rowsRef, move }: SheetState) {
  const grab = (e: TargetedPointerEvent<HTMLButtonElement>, at: number) => {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    setChosen(at);
    setDrag({ from: at, over: at });
  };
  const over = (e: PointerEvent) => {
    if (!drag) return;
    const row = document.elementFromPoint(e.clientX, e.clientY)?.closest<HTMLElement>(".bd-sw-row");
    if (row && rowsRef.current?.contains(row)) setDrag({ ...drag, over: Number(row.dataset.at) });
  };
  const drop = () => { if (drag) move(drag.from, drag.over); setDrag(null); };
  return { grab, over, drop };
}

type SwatchRowProps = { sheet: SheetState; at: number; onGrab: (e: TargetedPointerEvent<HTMLButtonElement>, at: number) => void };

// One colour's row: its grip, picker, hex, name and ×; alt ↑ ↓ moves it.
function SwatchRow({ sheet, at, onGrab }: SwatchRowProps): JSX.Element {
  const { colours, names, chosen, drag, set, move, remove, setChosen, rowsRef } = sheet;
  const colour = colours[at];
  const handleKeyDown = (e: KeyboardEvent) => {
    if (!e.altKey || (e.key !== "ArrowUp" && e.key !== "ArrowDown")) return;
    e.preventDefault();
    const to = at + (e.key === "ArrowUp" ? -1 : 1);
    move(at, to);
    requestAnimationFrame(() => rowsRef.current?.querySelector<HTMLElement>(`[data-at="${to}"] .bd-sw-grip`)?.focus());
  };
  const rowClass = "bd-sw-row" + (at === chosen ? " on" : "") + (drag && drag.from === at ? " dragging" : "")
    + (drag && drag.over === at && drag.from !== at ? " over" : "");
  return (
    <div role="listitem" data-at={at} class={rowClass} onFocusIn={() => setChosen(at)} onKeyDown={handleKeyDown}>
      <IconButton icon={IconGrip} size="sm" className="bd-sw-grip" label={t("move colour {n}", { n: at + 1 })} hint={t("drag to move")}
        onPointerDown={(e) => onGrab(e, at)} />
      <ColorBox label={t("colour {n}", { n: at + 1 })} value={colour}
        palette={() => colours.filter((_, j) => j !== at)} paletteLabel={t("in this swatch")}
        onInput={(e) => set(colours.map((x, j) => (j === at ? e.currentTarget.value : x)), names)} />
      <HexField value={colour} label={t("colour {n}'s hex", { n: at + 1 })}
        onHex={(hex) => set(colours.map((x, j) => (j === at ? hex : x)), names)} />
      <TextField bare className="select text bd-sw-name" ariaLabel={t("colour {n}'s name", { n: at + 1 })} value={names[at]}
        placeholder={t("name it: coat, outline…")} maxLength={40}
        onInput={(e) => set(colours, names.map((x, j) => (j === at ? e.currentTarget.value : x)))}
        onEnter={leave} />
      <IconButton icon={IconX} size="sm" label={t("take colour {n} off", { n: at + 1 })} hint={t("take it off")}
        onClick={() => remove(at)} />
    </div>
  );
}

type SwatchFootProps = { item: SwatchItem; pictures: ReadonlyArray<PictureItem>; chosen: number; onAdd: (id: string) => void };

// The sheet's foot: + add a colour, and how rows move (or that it is full).
function SwatchFoot({ item, pictures, chosen, onAdd }: SwatchFootProps): JSX.Element {
  const isFull = item.colours.length >= MAX_COLOURS;
  return (
    <>
      <MenuButton className="bd-sw-add" label={<><IconPlus size="sm" />{t("add a colour")}</>} caret
        title={t("add a colour")} disabled={isFull} items={addItems(item, pictures, chosen)} onPick={onAdd} />
      <span class="grow"></span>
      <span class="hint">{isFull ? t("a swatch holds {n} colours at most", { n: MAX_COLOURS })
        : t("drag a row by its grip to move it, or alt ↑ ↓ on it")}</span>
    </>
  );
}

// The sheet a swatch's colours are changed in. `onPatch(patch)` changes the swatch; `pictures` are
// the board's, for + › the colours of a picture; `saving` what the board's save says.
export function SwatchSheet(props: SwatchSheetProps): JSX.Element {
  const { item, pictures = [], saving = "", onClose } = props;
  const sheet = useSwatchSheet(props);
  const { grab, over, drop } = useRowDrag(sheet);
  const { colours, chosen, rowsRef, setDrag } = sheet;
  const showBanner = useBanner();
  const copy = () => copyText(colours.join(" ")).then((isCopied) => (isCopied ? showBanner.done(t("copied")) : showBanner.error(t("could not copy"))));
  return (
    <Drawer side="bottom" scrim className="bd-swatch-drawer" label={t("the swatch's colours")}
      lead={<span class="bd-page-icon"><IconPalette size="lg" /></span>} title={t("colours")}
      hint={joined(tn(colours.length, "{n} colour", "{n} colours"), saving)}
      actions={<button type="button" class="btn text small" disabled={!colours.length}
        onClick={copy}>{t("copy hexes")}</button>}
      onClose={onClose}
      foot={<SwatchFoot item={item} pictures={pictures} chosen={chosen} onAdd={sheet.add} />}>
      {colours.length === 0 && <p class="hint">{t("no colours yet: add one below")}</p>}
      <div class="bd-sw-rows stack gap-4" role="list" ref={rowsRef} onPointerMove={over} onPointerUp={drop} onPointerCancel={() => setDrag(null)}>
        {colours.map((_, at) => <SwatchRow key={at} sheet={sheet} at={at} onGrab={grab} />)}
      </div>
    </Drawer>
  );
}

// A page on the board (board page canvas 2026-10-27, P1 + E1): a long note that reads as a
// document. On the board it is a card (`PageCard`): a head with its title (its first heading), the
// rendered text fading out, a foot of counts; below 45% zoom only its title. It is written in a
// sheet that rises over the board's foot (`PageEditor`, page editor canvas 2026-10-27: A): the title
// is the drawer's head and the first heading, the facts under it; write (where it opens), side by
// side or preview as icons beside close; a row that puts the markdown in (heading, bold, italic, list,
// to-do, quote, a link to a thing, a colour, and what the page takes); the text under the title in
// a dark well, its marks toned down (page_tone.tsx), a colour underlined in itself; Enter goes on
// with a list and Tab indents it. A # typed after a space lists the board's colours at the caret
// (board palette canvas 2026-10-27: P2), narrowed by the hex or name typed after it; Enter, Tab or a
// click puts the colour in as `#hex`. The board stays beside the drawer and takes clicks, so a
// [[link]] in the preview shows the thing it names. Escape closes it; the text is written into the
// board as typed. What is done to the text is page_text.ts's; the tool row is page_tools.tsx.

import type { JSX, TargetedEvent } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { joined } from "../../lib/format.js";
import { defineKeys, handle, useKeymapVersion } from "../../lib/keymap.js";
import { Markdown, countsOf, titleOf, withTitle } from "../../lib/markdown.js";
import type { MarkdownOptions } from "../../lib/markdown.js";
import { Segmented } from "../../ui/toggles.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { Drawer } from "../../ui/drawer.js";
import { EmptySlot } from "../../ui/empty.js";
import { steppedRow } from "../../ui/anchored_list.js";
import { IconColumns, IconEye, IconPage, IconPencil } from "../../ui/icons.js";
import { t, tn, w } from "../../lib/i18n.js";
import type { NoteItem } from "./model.js";
import { FIRST_COLOUR } from "./swatch_model.js";
import type { BoardColour } from "./swatch_model.js";
import { answering, bodyOf, caretOf, hashAt, indentLines, leadOf, nextLine, put, withBody, wrapIn } from "./page_text.js";
import type { HashTyped } from "./page_text.js";
import { toneOf } from "./page_tone.js";
import { PageTools } from "./page_tools.js";

// The page's keys while its text is written (settings › keys, board page).
defineKeys("board.page", {
  bold: { keys: ["ctrl+b"], label: w("bold") },
  italic: { keys: ["ctrl+i"], label: w("italic") },
  next: { keys: ["enter"], label: w("go on with the list, or end it on an empty line"), fixed: true },
  indent: { keys: ["tab"], label: w("indent a list's lines (shift: outdent)"), fixed: true },
});

type PageCardProps = { item: NoteItem; zoom: number; mdOpts: MarkdownOptions | null };

// What is drawn in a page's frame on the board. `mdOpts` ticks to-dos and follows [[links]].
export function PageCard({ item, zoom, mdOpts }: PageCardProps): JSX.Element {
  const title = titleOf(item.text) || t("untitled page");
  if (zoom < 0.45) return <div class="bd-page-small"><span>{title}</span></div>;
  const counts = countsOf(item.text);
  return (
    <div class="bd-page">
      <div class="bd-page-head">
        <IconPage size="sm" /><span class="bd-page-title">{title}</span><span class="hint">{t("page")}</span>
        <span class="grow"></span><span class="hint mono">{tn(counts.words, "{n} word", "{n} words")}</span>
      </div>
      {item.text.trim()
        ? <div class="bd-page-excerpt"><Markdown text={item.text} opts={mdOpts ?? undefined} /></div>
        : <EmptySlot className="bd-page-empty" icon={IconPage}>{t("nothing written yet")}
          <small>{t("double-click to write; the first # heading names it")}</small></EmptySlot>}
      <div class="bd-page-foot">
        {counts.todos > 0 && <span class="mono">{t("{done} / {all} to-dos", { done: counts.done, all: counts.todos })}</span>}
        {counts.links > 0 && <span class="mono">{tn(counts.links, "{n} link", "{n} links")}</span>}
        <span class="grow"></span><span>{t("double-click to open")}</span>
      </div>
    </div>
  );
}

type HashListProps = { at: { x: number; y: number }; colours: BoardColour[]; hi: number; onPick: (hex: string) => void; onHi: (hi: number) => void };

// The list under the caret. `hi` is the one Enter takes.
function HashList({ at, colours, hi, onPick, onHi }: HashListProps): JSX.Element {
  return (
    <div class="dd-list bd-hash-list" role="listbox" id="bd-hash-list" aria-label={t("the board's colours")}
      style={{ left: `${at.x}px`, top: `${at.y + 4}px` }}>
      {colours.map((colour, i) => (
        <div key={colour.hex} id={"bd-hash-" + i} role="option" aria-selected={i === hi}
          class={"dd-opt" + (i === hi ? " dd-hi" : "")} onMouseMove={() => i !== hi && onHi(i)}
          onMouseDown={(e) => { e.preventDefault(); onPick(colour.hex); }}>
          <span class="dd-main"><span class="bd-hash-chip" style={{ background: colour.hex }}></span>
            <span class="dd-label">{colour.name || colour.hex}</span>{colour.name && <span class="hint mono">{colour.hex}</span>}</span>
        </div>
      ))}
    </div>
  );
}

type AreaRef = { current: HTMLTextAreaElement | null };
type HashOpen = HashTyped & { at: { x: number; y: number }; hi: number };

// The # being typed and the board's colours it lists; `keys` takes the list's keys, true when taken.
function useHashList(areaRef: AreaRef, colours: ReadonlyArray<BoardColour>) {
  const [hash, setHash] = useState<HashOpen | null>(null);
  const found = hash ? answering(colours, hash.query) : [];
  const hi = hash ? Math.min(hash.hi, found.length - 1) : 0;
  const look = () => {
    const el = areaRef.current;
    const typed = el && colours.length ? hashAt(el) : null;
    setHash(el && typed && answering(colours, typed.query).length ? { ...typed, at: caretOf(el, typed.from), hi: 0 } : null);
  };
  const pick = (hex: string) => {
    const el = areaRef.current;
    if (!el || !hash) return;
    const code = "`" + hex + "`";
    put(el, hash.from, el.selectionStart, code, hash.from + code.length, hash.from + code.length);
    setHash(null);
  };
  const keys = (e: KeyboardEvent): boolean => {
    if (!hash || !found.length) return false;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      setHash({ ...hash, hi: steppedRow(e.key, hi, found.length) });
    } else if (e.key === "Enter" || e.key === "Tab") pick(found[hi].hex);
    else if (e.key === "Escape") { e.stopPropagation(); setHash(null); }
    else return false;
    return true;
  };
  return { hash, setHash, found, hi, look, pick, keys };
}

// The colour the tool row's picker last chose, and how a pick goes into the text: while it is being
// picked it replaces the one it put, quietly (the picker keeps the focus). Back in the text, the
// last one is put in again as typed, so one undo takes the colour out.
function useColourPick(areaRef: AreaRef) {
  const [colour, setColour] = useState(FIRST_COLOUR);
  const putRef = useRef<{ from: number; code: string; under: string } | null>(null);
  const pick = (hex: string) => {
    setColour(hex);
    const el = areaRef.current;
    if (!el) return;
    const code = "`" + hex + "`";
    const was = putRef.current;
    const isLive = !!was && el.value.slice(was.from, was.from + was.code.length) === was.code;
    const from = was && isLive ? was.from : el.selectionStart;
    const to = was && isLive ? was.from + was.code.length : el.selectionEnd;
    const under = was && isLive ? was.under : el.value.slice(from, to);
    put(el, from, to, code, from + code.length, from + code.length, true);
    putRef.current = { from, code, under };
  };
  const settle = () => {
    const was = putRef.current;
    const el = areaRef.current;
    putRef.current = null;
    if (!was || !el || el.value.slice(was.from, was.from + was.code.length) !== was.code) return;
    const end = was.from + was.code.length;
    el.setRangeText(was.under, was.from, end);
    put(el, was.from, was.from + was.under.length, was.code, end, end);
  };
  const forget = () => { putRef.current = null; };
  return { colour, pick, settle, forget };
}

type PageEditorProps = {
  item: NoteItem;
  mdOpts: MarkdownOptions;
  names?: string[];
  colours?: BoardColour[];
  where?: string;
  saving?: string;
  onText: (text: string) => void;
  onClose: () => void;
};

// The page's title and the text under it, and the keys the text takes.
function usePageEditor({ item, colours = [], onText }: PageEditorProps) {
  // Whether the text under the title is written apart from it: so while the page leads with a
  // heading, and again once a title is typed; a heading typed at the top of a page without one
  // stays in the text until then, so the text never jumps under the caret.
  const [isApart, setApart] = useState(() => leadOf(item.text).head !== null);
  const areaRef = useRef<HTMLTextAreaElement | null>(null);
  const hashList = useHashList(areaRef, colours);
  const colourPick = useColourPick(areaRef);
  // Without scrolling: the board would scroll to the text while the sheet is still rising under it.
  useEffect(() => { areaRef.current?.focus({ preventScroll: true }); }, []);
  const shown = isApart ? bodyOf(item.text) : item.text;
  const setShown = (value: string) => onText(isApart ? withBody(item.text, value) : value);
  const setTitle = (value: string) => { onText(withTitle(item.text, value)); setApart(!!value.trim()); };
  const run = (act: (el: HTMLTextAreaElement) => void) => () => { if (areaRef.current) act(areaRef.current); };
  const keys = handle("board.page", {
    bold: run((el) => wrapIn(el, "**")),
    italic: run((el) => wrapIn(el, "*")),
    next: (e) => !e.isComposing && !e.shiftKey && !!areaRef.current && nextLine(areaRef.current),
    indent: (e) => !!areaRef.current && indentLines(areaRef.current, e.shiftKey),
  });
  return { areaRef, hashList, colourPick, shown, setShown, setTitle, keys };
}

type Editor = ReturnType<typeof usePageEditor>;

// The textarea over its toned layer, and the # list under the caret.
function PageWrite({ editor }: { editor: Editor }): JSX.Element {
  const { areaRef, hashList, colourPick, shown, setShown, keys } = editor;
  const { hash, setHash, found, hi } = hashList;
  const handleInput = (e: TargetedEvent<HTMLTextAreaElement>) => {
    if (e.isTrusted) colourPick.forget();
    setShown(e.currentTarget.value);
    hashList.look();
  };
  return (
    <div class="bd-page-write">
      <div class="bd-page-sheet">
        <div class="bd-page-tone" aria-hidden="true">{toneOf(shown)}</div>
        <TextArea bare inputRef={areaRef} className="bd-page-text" value={shown} spellcheck={false}
          label={t("the page, in markdown")} placeholder={t("Write the page in markdown.")}
          role="combobox" aria-autocomplete="list" aria-expanded={found.length > 0}
          aria-controls={found.length ? "bd-hash-list" : undefined}
          aria-activedescendant={found.length ? "bd-hash-" + hi : undefined}
          onFocus={colourPick.settle} onBlur={() => setHash(null)} onClick={hashList.look}
          onKeyDown={(e) => { if (hashList.keys(e) || keys(e, e.key)) e.preventDefault(); }}
          onInput={handleInput} />
        {hash && found.length > 0 && <HashList at={hash.at} colours={found} hi={hi}
          onPick={hashList.pick} onHi={(next) => setHash({ ...hash, hi: next })} />}
      </div>
    </div>
  );
}

type PageView = "write" | "split" | "preview";

// The page's heading as it is written into its text; the server cuts a note's title there too.
const TITLE_MAX = 80;

// The drawer's head: the title field, and the facts under it.
function PageTitle({ item, setTitle, areaRef }: { item: NoteItem; setTitle: (title: string) => void; areaRef: AreaRef }): JSX.Element {
  return <TextField bare className="bd-page-name" ariaLabel={t("the page's title")} value={leadOf(item.text).head ?? ""}
    placeholder={t("untitled page")} maxLength={TITLE_MAX}
    onInput={(e) => setTitle(e.currentTarget.value)} onEnter={() => areaRef.current?.focus()} />;
}

// Write, side by side or preview, as icons.
function ViewSwitch({ view, onView }: { view: PageView; onView: (view: PageView) => void }): JSX.Element {
  return <Segmented className="bd-page-views" label={t("how the page is shown")} value={view} onChange={onView}
    options={[
      { value: "write", label: <IconPencil size="md" />, title: t("write") },
      { value: "split", label: <IconColumns size="md" />, title: t("side by side") },
      { value: "preview", label: <IconEye size="md" />, title: t("preview") },
    ]} />;
}

// The drawer a page is written in. `onText(text)` hears every keystroke; `onClose()` Escape and close.
// `names` are the things on the board a [[link]] can name; `where` the board's name; `saving` what
// the board's save says (saved, saving…, not saved); `colours` the board's ([{hex, name}]), for #.
export function PageEditor(props: PageEditorProps): JSX.Element {
  const { item, mdOpts, names = [], colours = [], where = "", saving = "", onClose } = props;
  useKeymapVersion();
  // It opens to be written; the other views last while it is open.
  const [view, setView] = useState<PageView>("write");
  const editor = usePageEditor(props);
  const title = leadOf(item.text).head ?? "";
  const counts = countsOf(item.text);
  const facts = joined(where, tn(counts.words, "{n} word", "{n} words"), counts.todos > 0 && t("{done} / {all} to-dos", { done: counts.done, all: counts.todos }), saving);
  return (
    <Drawer side="bottom" scrim className="bd-page-drawer" label={title || t("untitled page")}
      lead={<span class="bd-page-icon"><IconPage size="lg" /></span>}
      title={<PageTitle item={item} setTitle={editor.setTitle} areaRef={editor.areaRef} />}
      hint={facts} actions={<ViewSwitch view={view} onView={setView} />} onClose={onClose}>
      {view !== "preview" && <PageTools areaRef={editor.areaRef} names={names} colours={colours} colourPick={editor.colourPick} />}
      <div class={"bd-page-edit " + view}>
        {view !== "preview" && <PageWrite editor={editor} />}
        {view !== "write" && <div class="bd-page-preview">
          {item.text.trim() ? <Markdown text={item.text} opts={mdOpts} /> : <span class="hint">{t("nothing written yet")}</span>}
        </div>}
      </div>
    </Drawer>
  );
}

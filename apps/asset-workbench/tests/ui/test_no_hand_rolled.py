"""A control that has a shared component is never written by hand (docs/spec/component-catalog.md).
Each pattern below is the markup or code of one shared piece; a file other than the piece's own
that holds it has hand-rolled a copy. The few that may are listed with why."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules

DOCS = Path(__file__).resolve().parents[4] / "docs"
CATALOGUE = DOCS / "spec" / "component-catalog.md"
COMPONENTS = DOCS / "design" / "components.md"
# the rest of a tag after its name: anything but its closing >, a ${…} (html) or {…} (TSX, where an
# arrow's => sits inside the braces) whole, with one level of braces inside
_TAG = r"(?:[^>${}]|\$?\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})*"

# a class attribute's opening quote, written as text (`class="x`), as an html expression
# (`class=${"x" + …}`) or as a TSX one (`class={"x" + …}`)
_CLASS = r'class=\$?\{?"'

# what is hand-rolled -> (the pattern, the files allowed to hold it: "app:" + path)
PATTERNS = {
    "a filter chip (Chip)": (_CLASS + "fchip", set()),
    "a segmented control (Segmented)": (_CLASS + "fseg", {"app:ui/toggles.tsx"}),
    "a dialog scrim (Dialog)": (_CLASS + "(dialog|cmp)-scrim", {"app:ui/dialog.tsx"}),
    "a native select (SelectBox)": (r"<select\b", set()),
    "a text area of its own (TextArea)": (r"<textarea\b", {"app:ui/fields.tsx"}),
    "a range input (Slider)": (
        r'type="range"',
        {
            "app:ui/slider.tsx",  # Slider itself
        },
    ),
    "a keydown listener (useKeys)": (
        r'addEventListener\("keydown"',
        {
            "app:lib/keys.ts",
            "app:panels/guide_frame.tsx",  # Escape inside the guide's iframe, another document
        },
    ),
    "an inline svg (ui/icons.tsx)": (
        r"<svg\b",
        {
            "app:ui/icons.tsx",
            "app:shared/track_player.tsx",  # a track's waveform, a chart
            "app:stages/build/edit/anchor_layer.tsx",  # the anchor marks drawn over the frame
            "app:stages/build/edit/select_ants.tsx",  # the selection's marching ants over the frame
            "app:stages/build/edit/stray_marks.tsx",  # the strays' marks drawn over the frame
            "app:stages/build/edit/rule_glyph.tsx",  # a selection rule's picture, drawn from select.ts's distances
            "app:panels/board/canvas_edges.tsx",  # the relations drawn between the board's things
            "app:panels/board/catalog_ties.tsx",  # the catalog's ties drawn between character cards
            "app:panels/board/canvas.tsx",  # the stroke being drawn, before it is let go
            "app:panels/story/map_parts.tsx",  # the edges drawn between the quests
            "app:stages/catalog/relation_graph_parts.tsx",  # the ties drawn between characters
            "app:stages/catalog/relation_menus.tsx",  # a kind's line, as the map draws it, in its menu row
            "app:panels/story/flow_parts.tsx",  # the edges drawn between a dialog's blocks
            "app:panels/board/ink.tsx",  # a drawing's strokes
        },
    ),
    # a fold's ▾ ▴ ▸, a menu's ⋯, a drag handle's ⋮, a close's ✕, a mark's ⌖ ◆ outside a comment;
    # ×, …, → and › stay text (sizes, counts, waiting, a path through menus)
    "a text glyph for an icon (ui/icons.tsx)": (r"(?m)^(?!\s*(//|\*)).*[▾▴▸⋯⋮✕✖⌖◆▭⬚]", set()),
    # the glyphs that are also words stand for an icon when they are all a button or tag holds, lead a
    # label, or close one: ‹ › × ✓ # alone, "▶ play", "★ name", "merge ↓", "nodes ✓", an unsaved •.
    # Arrows in a hint's or a key's words ("← → step") and × in a size or a count stay text.
    "a glyph standing for an icon (ui/icons.tsx)": (
        r"(?m)^(?!\s*(//|\*)).*(>\s*[‹›×✓★●▶◎•#]\s*</|<button[^>]*>\s*[←→]|[↑↓✓•]\s*</button>"
        r"|[\"'`>]\s*[✓★●▶◎] |[\"'`]\s*[✓•]\s*[\"'`]| [✓•][`\"])",
        set(),
    ),
    "a − or + button of its own (IconMinus, IconPlus)": (r">\s*[−+]\s*</button>", set()),
    "a tick box of its own (Check, Switch)": (
        r'type="checkbox"',
        {
            "app:ui/toggles.tsx",
            "app:lib/markdown.tsx",  # a to-do's tick inside rendered markdown: lib/ sits under ui/ in the layers
        },
    ),
    # a button is one of .btn's weights, .icon-btn, .square-btn or a component's own class
    "a button with no class (.btn, .icon-btn)": (
        r"<button(?![\w-])(?!" + _TAG + r"\bclass=)" + _TAG + ">",
        {
            "app:ui/query_input.tsx",
        },
    ),
    # untyped, a button in a <form> sends it: every button says what it is
    'a button with no type (type="button")': (
        r"<button(?![\w-])(?!" + _TAG + r"\btype=)" + _TAG + ">",
        set(),
    ),
    "a line of parts put together by hand (lib/format.ts joined)": (
        r'filter\(Boolean\)\.join\(" · "\)',
        {"app:lib/format.ts"},
    ),
    "reduced motion asked of the browser by hand (lib/motion.ts isMotionReduced)": (
        r"matchMedia\([\"'`]\(prefers-reduced-motion",
        {"app:lib/motion.ts"},
    ),
    "a stored value read by hand (lib/stored.ts readStored)": (
        r"JSON\.parse\((?:session|local)Storage",
        {"app:lib/stored.ts"},
    ),
    "a pipeline found by its ref by hand (shared/pipelines_model.ts workflowOf)": (
        r"\.ref === (\w+) \|\| \w+\.name === \1",
        {"app:shared/pipelines_model.ts"},
    ),
    # written out (`class="btn small"`) or built (`class={"btn " + …}`, a weight nowhere in it)
    # review 2026-12-20, P-14: an icon alone on a button is IconButton, its label its tooltip too
    "an icon button of its own (IconButton)": (
        r'"(?:[\w-]+ )*icon-btn\b',
        {
            "app:ui/icon_button.tsx",  # IconButton itself
            "app:ui/menus.tsx",  # MenuButton: an icon-btn or a btn by its `look`
        },
    ),
    # re-review 2026-12-20, ui N-5: by its shape too, whatever its class: a <button> whose only
    # content is an icon, or one icon of two by a condition
    "an icon-only button of its own (IconButton)": (
        r"<button\b"
        + _TAG
        + r">\s*(?:<Icon\w*\b[^<>]*/>|\{[^{}<]*\?\s*<Icon\w*\b[^<>]*/>\s*:\s*<Icon\w*\b[^<>]*/>\s*\})\s*</button>",
        {
            "app:app/title_bar.tsx",  # the title bar's theme and settings: left while the window-per-game work holds the file
        },
    ),
    "a .btn with no weight (filled, tonal, text, danger)": (
        r'class="btn((?: (?!(?:filled|tonal|text|danger)\b)[\w-]+)*)"'
        r'|class=\{"btn\b(?![^}]*\b(?:filled|tonal|text|danger)\b)[^}]*\}',
        set(),
    ),
    "an icon at a size off the scale (ICON: xs sm md lg xl)": (
        r"<(Icon\w*|PipelineIcon|StarButton|Glyph)\b" + _TAG + r"\bsize=\{(9|1\d)\}",
        set(),
    ),
    "a catalog field (fields.js Field)": (
        r'class="knob cat-field"',
        {
            "app:stages/catalog/fields.tsx",
        },
    ),
    "a set tag with its clear (TagChip)": (
        r'class="tag-chip live"',
        {
            "app:ui/chip.tsx",
            "app:ui/query_input.tsx",  # QueryInput's chips
        },
    ),
    "a progress bar (ProgressBar)": (
        r'role="progressbar"',
        {
            "app:ui/progress_bar.tsx",
            "app:shared/job_parts.tsx",  # Segments: a run's images, a part each
            "app:shared/imagetile.tsx",  # the sampler's steps: a striped bar on the tile being made
            "app:shared/clip_hover.tsx",  # how far a clip has played, on its card
        },
    ),
    "a selection bar (SelectionBar)": (
        r'class="bulk"',
        {
            "app:shared/selection_bar.tsx",
            "app:panels/sound/listen_bar.tsx",  # ListenBar: nothing is selected, it docks there
        },
    ),
    "a viewer scrim (ViewerShell)": (
        r'class="lbx-scrim',
        {
            "app:shared/viewer_shell.tsx",
            "app:shared/lightbox.tsx",  # "these images are gone", no viewer to frame
        },
    ),
    # board 3 of the UI consistency canvas (2026-10-26): every empty and loading look is ui/empty.tsx's
    "an empty state, slot or no-match of its own (ui/empty.tsx)": (
        r'class="[^"]*(empty|empty-state|empty-inline|empty-slot|empty-glyph|no-match|placeholder|cat-empty|rail-empty|log-empty'
        r"|bd-empty|lv-empty|hist-empty|anim-empty|pick-detail-empty)",
        {
            "app:ui/empty.tsx",
            "app:shared/pickdetail.tsx",  # the pane's own `empty` state around an EmptySlot
            "app:stages/build/pick_tray.tsx",  # the loop's box before any pick sits inside a button: a span, not a div
        },
    ),
    "an empty sentence as a hint line (EmptyState inline)": (
        r'<(p|div|span) class="[^"]*hint[^"]*">\s*(No |Nothing |nothing |None |no \w+ yet)',
        {
            "app:panels/board/kind_parts.tsx",  # a colours thing with none: its value, not a section
        },
    ),
    "an empty sentence of its own (EmptyState: a title, then the line)": (
        r'["`>](No|Nothing) [a-z ]{0,30}yet[:.]',
        set(),
    ),
    "a loading line (Loading)": (
        r"<(div|p|span)[^>]*>\s*(loading|reading|measuring|looking)[^<]*…\s*</",
        set(),
    ),
    "a page head (PageHead)": (_CLASS + "(cat-toolbar|plib-head|pdetail-head)", set()),
    "a side drawer (Drawer)": (_CLASS + '(lib-drawer|plib)"', set()),
    "a facts list (Facts)": (
        r"<dl",
        {"app:ui/facts.tsx", "app:stages/pipeline.tsx"},
    ),  # pipeline: its shape card
    "a pick tile (ImageTile pick, pick mini)": (
        r'class=\$?\{?"(ptile-pick|ptile-mini|copy-tile|mc-thumb|char-ref)',
        {"app:shared/imagetile.tsx", "app:shared/pick_tile.tsx"},
    ),
    # the gallery's and the library's tiles are one (shared/asset_tile.tsx), seed shown or not
    "a render or library card of its own (AssetTile)": (
        r"<ImageTile\b(?:(?!\b(?:pick|compact)\b)[^<])*?api\.(generate|library)\.thumbUrl"
        r'|class=\$?\{?"(kind-badge kind-|missing-tag|(mono )?tile-date)',
        {
            "app:shared/asset_tile.tsx",
            "app:panels/activity/batchview.tsx",  # a run's renders to look through: no marks, menu or keep
            "app:stages/assets/assets_groups.tsx",  # a picture on its way (ComingTile): its source dimmed, no marks, menu or keep
        },
    ),
    # a frame at full size (frameUrl, in a player) is the player's or Media's, not a thumbnail
    "a thumbnail drawn as a bare <img> (Thumb)": (
        r"<img\b" + _TAG + r"\bsrc=\{api\.\w+\.(thumbUrl|libraryThumb|previewUrl)\(",
        set(),
    ),
    "a remove asked with ConfirmDialog (RemoveDialog)": (
        r'<(\$\{ConfirmDialog\}|ConfirmDialog\b)\s+title=\$?\{?[`"]remove',
        set(),
    ),
    "a format helper of its own (lib/format.ts)": (
        r"\bfunction (pad|plural|folderName|clamp|playText|trackText)\b|\bconst (pad|plural|folderName|clamp|playText|trackText) = ",
        {"app:lib/format.ts"},
    ),
    "a plural of its own (plural)": (
        r'\$\{([^{}`]+?)\} \$\{\1 === 1 \? "(\w+)" : "\2s"\}|\$\{([^{}`]+?)\} \w+\$\{\3 === 1 \? "" : "s"\}',
        set(),
    ),
    "a path's last part split by hand (folderName)": (
        r"\.split\(/\[\\\\/\]/\)",
        {"app:lib/format.ts"},
    ),
    # sheet canvas 2026-11-03, P2: one play control under every picture
    "a play control of its own (Transport)": (
        r'class="anim-transport|aria-label="a frame (back|on)"'
        r'|class="btn[^"]*"' + _TAG + r'>\s*\{\w*[pP]laying \? (t\()?"pause"',
        {"app:shared/anim_play.tsx"},
    ),
    "a player's loop of its own (usePlayer, lib/player.ts)": (
        r"setInterval\(\(\) => set\w+\(\(\w+\) => \(\w+ \+ 1\)",
        set(),
    ),
    # sheet canvas 2026-11-03, O1: rows dragged into another order
    "rows dragged into order by hand (useReorder, ReorderList)": (
        r"onDragStart=",
        {
            "app:ui/reorder.tsx",  # useReorder itself
            "app:lib/hooks.ts",  # useReorderDrag, the drag of lists in several groups
            "app:panels/level/list_rows.tsx",  # its groups through useReorderDrag (component-catalog §7)
            "app:panels/story/outline.tsx",  # its acts and quests through useReorderDrag (§7)
            "app:ui/panel_tabs.tsx",  # a tab dragged to another dock, not rows into an order
            "app:ui/panel_tabs_dock.tsx",  # the same, on the dock's strip
            "app:ui/list_row.tsx",  # a plain row dragged out of its list, not into an order
            # a thing dragged from the shelf onto the canvas beside it (shared/shelf_drag.ts)
            "app:shared/pick_tile.tsx",
            "app:shared/shelf_sounds.tsx",
            "app:panels/board/character_pick.tsx",
            "app:panels/level/shelf.tsx",
            "app:stages/catalog/relation_cast.tsx",  # a cast row dragged onto the relations map
        },
    ),
    "a remove asked with ConfirmDialog, its action named (RemoveDialog)": (
        r'<(\$\{ConfirmDialog\}|ConfirmDialog\b)[^>]*action=(\$?\{[^}]*"remove|"remove)',
        {
            "app:stages/build/build.tsx",  # animate's "remove … from the sheet?": left for the UI pass
        },
    ),
    # experimental tag canvas 2026-11-04, 4A: one mark in three sizes
    "an experimental badge or corner mark of its own (ExperimentalMark)": (
        _CLASS + r'place-mark|t\("experimental"\)\}?\s*</',
        {"app:ui/experimental_mark.tsx"},
    ),
    # TODO canvas 2026-11-20, N1: one notice for a service that does not answer
    "a service's offline, key or paused box of its own (ServiceNotice)": (
        _CLASS + r"(service-notice|comfy-offline|waiting-note)",
        {"app:ui/service_notice.tsx"},
    ),
    # duplication scan 2026-11-03, clusters 11, 14 and 15
    "a wheel zoom of its own (useWheelZoom, lib/view.ts)": (
        r'addEventListener\("wheel"',
        {"app:lib/view.ts"},
    ),
    "a drag of files told by hand (dragsFiles, useFileDrop)": (
        r'\.includes\("Files"\)',
        {"app:lib/hooks.ts"},
    ),
    "a drag followed on the window by hand (dragOnWindow, lib/pointer.ts)": (
        r'window\.addEventListener\("pointermove"',
        {"app:lib/pointer.ts"},
    ),
    # dialog captions canvas 2026-11-17, D1: one caption style, above; the upper-case micro head is
    # for a group outside a form (docs/design/foundations/typography.md)
    "a caption of its own (Captioned, a TextArea's label, .field-cap)": (
        _CLASS + r"(rot-cap|fedit-cap|sent-text-cap|dsc-lbl)\b",
        set(),
    ),
    "a dialog's error line of its own (DialogError)": (_CLASS + r"rot-err\b", set()),
    # a knob row's caption beside its control is Knob's (or Select's, Combo's, NumberField's); a
    # dialog's field is Captioned (review 2026-11-17, UI-C1 and UI-S3)
    "a knob row's caption of its own (Knob, Captioned)": (
        _CLASS + r"knob-label\b",
        {
            "app:ui/fields.tsx",  # Knob, NumberField
            "app:ui/select.tsx",  # Select
            "app:ui/select_combo.tsx",  # Combo
            "app:stages/catalog/fields.tsx",  # Field, the catalog's captioned field
            "app:stages/generate_character.tsx",  # a .char-line's leading word, not a knob row
            "app:stages/generate_sweep.tsx",  # the same .char-line
            "app:stages/catalog/gallery_panel.tsx",  # .cat-gpanel-role: left for the micro-head pass (UI-S4)
        },
    ),
    "an option's count written beside its words (counted, ui/toggles.tsx)": (
        r'<>\{[^{}]*\} <span class="mono">\{[^{}]*\}</span></>',
        {
            "app:ui/toggles.tsx",
        },
    ),
    "a pipeline's file name cut by hand (pipelineFileName, lib/format.ts)": (
        r"\.replace\(/\\\.json\$/",
        {
            "app:lib/format.ts",
            "app:panels/board/prompts_dialog.tsx",  # a title may hold a colon: only the extension goes
        },
    ),
    "a copy that says how it went by hand (useCopy, shared/use_copy.ts)": (
        r"\bcopyText\(",
        {
            "app:lib/download.ts",
            "app:shared/use_copy.ts",
            "app:shared/pickdetail.tsx",  # says "copied" in its button, where the prompt is read
            "app:stages/pipeline.tsx",  # a refusal says the path, to copy by hand
        },
    ),
    "a pipeline asked by hand whether it takes a picture (canEdit, canClip, shared/edit_render.tsx)": (
        r"type === \"(?:image|video)\" && \([\w.]+\.needs",
        {
            "app:shared/edit_render.tsx",
        },
    ),
    "the checkbox read by hand (ui/toggles.tsx checkedOf)": (
        r"as HTMLInputElement\)\.checked",
        {
            "app:ui/toggles.tsx",  # checkedOf itself
        },
    ),
    "where a menu key's menu opens, by hand (pointOf, lib/pointer.ts)": (
        r"clientX === 0 && ",
        set(),
    ),
    "a sprite's clear rows under its feet, by hand (clearUnder, shared/anim_decode.ts)": (
        r"\.height - 1 - [\w.]+\.box\.bottom",
        {"app:shared/anim_decode.ts"},
    ),
    "the assign a sheet… button of an empty slot (AssignButton, shared/assign_menu.tsx)": (
        r"onAssign\((?:[\w.]+, )?underButton\(",
        {"app:shared/assign_menu.tsx"},
    ),
    "an edge's arrow head (ArrowMarker, shared/plane_parts.tsx)": (
        r"<marker id=",
        {
            "app:shared/plane_parts.tsx",
            "app:stages/catalog/relation_graph_parts.tsx",  # the relations map's own, smaller head
        },
    ),
    "a picked picture's row in a panel (PickedPicture, shared/picked_picture.tsx)": (
        _CLASS + r"dsc-picked\b",
        {"app:shared/picked_picture.tsx"},
    ),
    "the agent tools' descriptions read by hand (useAgentTools, shared/use_agent_tools.ts)": (
        r"\bagentTools\(\)",
        {"app:lib/agent_tools.ts", "app:shared/use_agent_tools.ts"},
    ),
    "a time in ms written by hand (msText, lib/format.ts)": (
        r"\$\{[\w.]+\.ms\} ms`",
        set(),
    ),
}

# What went wrong in a dialog is a DialogError (D1): a file that draws a dialog holds no error line of
# its own. The error classes a page has written by hand; a dialog's file allowed one, with why.
DIALOG_DRAWN = re.compile(r"<(Dialog|PickerDialog)\b")
ERROR_LINE = re.compile(_CLASS + r"[^\"]*\b(note-error|rot-err|dd-err|set-problem|job-error)\b")
ERROR_LINES_KEPT: dict[str, str] = {}


def sources():
    for tag, root in (("app", STATIC),):
        for path in page_modules(root):
            rel = path.relative_to(root).as_posix()
            yield f"{tag}:{rel}", path.read_text(encoding="utf-8")


def test_no_control_is_hand_rolled_where_a_shared_one_exists():
    found = []
    files = list(sources())
    for what, (pattern, allowed) in PATTERNS.items():
        matcher = re.compile(pattern)
        found += [
            f"{name}: {what}"
            for name, text in files
            if name not in allowed and matcher.search(text)
        ]
    assert not found, "hand-rolled, use the shared piece instead:\n" + "\n".join(found)


def test_a_dialog_says_what_went_wrong_with_dialog_error():
    found = [
        name
        for name, text in sources()
        if name not in ERROR_LINES_KEPT and DIALOG_DRAWN.search(text) and ERROR_LINE.search(text)
    ]
    assert not found, "an error line of its own in a dialog, use DialogError:\n" + "\n".join(found)


def test_the_error_line_rule_reads_as_meant():
    assert ERROR_LINE.search('<p class="rot-err" role="alert">{x}</p>')
    assert ERROR_LINE.search('<div class={"note-error " + more}>{x}</div>')
    assert not ERROR_LINE.search('<div class="dialog-error" role="alert">')


def test_every_allowed_file_still_exists():
    names = {name for name, _ in sources()}
    stale = sorted(
        name for _, allowed in PATTERNS.values() for name in allowed if name not in names
    )
    assert not stale, f"allowlist names files that are gone: {stale}"


# a component is an exported function, or a const holding one (`export const Name = (…) =>`)
EXPORTS = re.compile(r"^export (?:function|const) ([A-Z][a-z]\w*)", re.M)


def test_every_shared_component_is_in_the_catalogue():
    """A component in ui/ or shared/ that the catalogue does not name is one nobody will reach for
    (component-catalog.md, Keeping this page true). The icons are listed in ui/icons.tsx itself."""
    named = set(re.findall(r"`([A-Za-z]\w*)", CATALOGUE.read_text(encoding="utf-8")))
    missing = sorted(
        f"{path.relative_to(STATIC).as_posix()}: {name}"
        for folder in ("ui", "shared")
        for path in page_modules()
        if path.parent == STATIC / folder and path.name != "icons.tsx"
        for name in EXPORTS.findall(path.read_text(encoding="utf-8"))
        if name not in named
    )
    assert not missing, "not in docs/spec/component-catalog.md:\n" + "\n".join(missing)


# The columns of the two catalogues that hold names of the page's code, by their heading (the first
# column always does), and what they name that is the server's: a field of an answer.
NAME_COLUMNS = {"props", "exports", "use"}
SERVER_FIELDS = {"into_id"}
MODULE_NAMED = re.compile(r"[\w./-]+\.(?:tsx?|js)")


def table_rows(text: str) -> Iterator[tuple[int, list[tuple[str, str]]]]:
    """Each row of a page's markdown tables: its line number and its cells by column heading."""
    heads: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.startswith("|"):
            heads = []
            continue
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
        if not heads:
            heads = [cell.lower() for cell in cells]
        elif set("".join(cells)) - set("-: "):
            yield number, list(zip(heads, cells))


def stale_names(text: str, modules: set[str], words: set[str]) -> list[str]:
    """What a catalogue's tables name that the page does not hold: a module, a component, a prop."""
    found = []
    for number, cells in table_rows(text):
        for at, (head, cell) in enumerate(cells):
            for span in re.findall(r"`([^`]+)`", cell):
                if MODULE_NAMED.fullmatch(span):
                    stem = span.rsplit(".", 1)[0]
                    if not any(f"/{module}".endswith(f"/{stem}") for module in modules):
                        found.append(f"{number}: no module {span}")
                elif at == 0 or head in NAME_COLUMNS:
                    name = re.match(r"[A-Za-z_]\w*", span)
                    if name and name[0] not in words | SERVER_FIELDS:
                        found.append(f"{number}: {name[0]} is nowhere in the page's code")
    return found


@pytest.mark.parametrize("page", [CATALOGUE, COMPONENTS], ids=lambda page: page.name)
def test_what_a_catalogue_names_is_still_there(page: Path):
    """The other way round: a module, component or prop a row names exists. A name is looked for
    anywhere in the page's code, since a prop may be passed through from another file."""
    paths = [
        path
        for path in STATIC.rglob("*")
        if path.suffix in (".ts", ".tsx", ".js") and "vendor" not in path.parts
    ]
    modules = {path.relative_to(STATIC).with_suffix("").as_posix() for path in paths}
    words = {
        word for path in paths for word in re.findall(r"\w+", path.read_text(encoding="utf-8"))
    }
    stale = stale_names(page.read_text(encoding="utf-8"), modules, words)
    assert not stale, f"{page.name} names what is gone:\n" + "\n".join(stale)


def test_a_stale_name_is_found():
    page = (
        "| component | file | props |\n"
        "| --------- | ---- | ----- |\n"
        "| `Tile` | `ui/tile.tsx` | `src`, `showSeed` |\n"
        "| `Gone(props)` | `ui/gone.tsx` | `into_id`, `.tile` |\n"
    )
    assert stale_names(page, {"ui/tile"}, {"Tile", "src"}) == [
        "3: showSeed is nowhere in the page's code",
        "4: Gone is nowhere in the page's code",
        "4: no module ui/gone.tsx",
    ]

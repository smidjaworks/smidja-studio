"""A control that has a shared component is never written by hand (docs/spec/component-catalog.md).
Each pattern below is the markup or code of one shared piece; a file other than the piece's own
that holds it has hand-rolled a copy. The few that may are listed with why."""

from __future__ import annotations

import re
from pathlib import Path

import sprite_workbench
from asset_workbench.web.routes.static import STATIC

SPRITE = Path(sprite_workbench.__file__).parent / "ui" / "static"
CATALOGUE = Path(__file__).resolve().parents[4] / "docs" / "spec" / "component-catalog.md"
# the rest of a tag after its name: anything but its closing >, a ${…} (with one level of braces) whole
_TAG = r"(?:[^>$]|\$\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})*"

# what is hand-rolled -> (the pattern, the files allowed to hold it: "app:" or "sprite:" + path)
PATTERNS = {
    "a filter chip (Chip)": (r'class="fchip', set()),
    "a segmented control (Segmented)": (r'class="fseg', set()),
    "a dialog scrim (Dialog)": (r'class="(dialog|cmp)-scrim', {"app:ui/dialog.js"}),
    "a native select (SelectBox)": (r"<select\b", set()),
    "a range input (Slider)": (
        r'type="range"',
        {
            "sprite:components.js",  # Slider itself
            "app:stages/gallery_compare.js",  # the compare split, not a value
        },
    ),
    "a keydown listener (useKeys)": (
        r'addEventListener\("keydown"',
        {"app:lib/keys.js", "sprite:keys.js"},
    ),
    "an inline svg (ui/icons.js)": (
        r"<svg\b",
        {
            "app:ui/icons.js",
            "sprite:icons.js",
            "sprite:components.js",  # HeightBars, a chart
            "app:shared/track_player.js",  # a track's waveform, a chart
            "sprite:stages/edit/anchors.js",  # the anchor marks drawn over the frame
            "sprite:stages/edit/select.js",  # the selection's marching ants over the frame
            "app:panels/board/canvas.js",  # the relations drawn between the board's things
            "app:panels/story_map.js",  # the edges drawn between the quests
            "app:panels/story_flow.js",  # the edges drawn between a dialog's blocks
            "app:panels/board/ink.js",  # a drawing's strokes
        },
    ),
    # a fold's ▾ ▴ ▸, a menu's ⋯, a drag handle's ⋮, a close's ✕, a mark's ⌖ ◆ outside a comment;
    # ×, …, → and › stay text (sizes, counts, waiting, a path through menus)
    "a text glyph for an icon (ui/icons.js)": (r"(?m)^(?!\s*(//|\*)).*[▾▴▸⋯⋮✕✖⌖◆▭⬚]", set()),
    # the glyphs that are also words stand for an icon when they are all a button or tag holds, lead a
    # label, or close one: ‹ › × ✓ # alone, "▶ play", "★ name", "merge ↓", "nodes ✓", an unsaved •.
    # Arrows in a hint's or a key's words ("← → step") and × in a size or a count stay text.
    "a glyph standing for an icon (ui/icons.js)": (
        r"(?m)^(?!\s*(//|\*)).*(>\s*[‹›×✓★●▶◎•#]\s*</|<button[^>]*>\s*[←→]|[↑↓✓•]\s*</button>"
        r"|[\"'`>]\s*[✓★●▶◎] |[\"'`]\s*[✓•]\s*[\"'`]| [✓•][`\"])",
        set(),
    ),
    "a − or + button of its own (IconMinus, IconPlus)": (r">\s*[−+]\s*</button>", set()),
    "a tick box of its own (Check, Switch)": (
        r'type="checkbox"',
        {
            "app:ui/toggles.js",
            "sprite:toggles.js",
            "app:lib/markdown.js",  # a to-do's tick inside rendered markdown: lib/ sits under ui/ in the layers
        },
    ),
    # a button is one of .btn's weights, .icon-btn, .square-btn or a component's own class
    "a button with no class (.btn, .icon-btn)": (
        r"<button(?![\w-])(?!" + _TAG + r"\bclass=)" + _TAG + ">",
        {
            "app:ui/chip.js",  # the bare × inside a chip, styled by the chip
            "app:ui/query_input.js",
            "sprite:query_input.js",
        },
    ),
    "a .btn with no weight (filled, tonal, text, danger)": (
        r'class="btn((?: (?!(?:filled|tonal|text|danger)\b)[\w-]+)*)"',
        set(),
    ),
    "an icon at a size off the scale (ICON: xs sm md lg xl)": (
        r"<\$\{(Icon\w*|PipelineIcon|StarButton|action\.icon|tool\.Icon|t\.Icon)\}[^>]*size=\$\{(9|1\d)\}",
        set(),
    ),
    "a catalog field (fields.js Field)": (
        r'class="knob cat-field"',
        {
            "app:stages/catalog/fields.js",
            "app:shared/assign_dialog.js",  # shared/ sits below stages/catalog/ in the layers
        },
    ),
    "a set tag with its clear (TagChip)": (
        r'class="tag-chip live"',
        {
            "app:ui/chip.js",
            "app:ui/query_input.js",  # QueryInput's chips, copied to sprite-workbench with it
            "sprite:query_input.js",
        },
    ),
    "a selection bar (SelectionBar)": (r'class="bulk"', {"app:shared/marks.js"}),
    "a viewer scrim (ViewerShell)": (
        r'class="lbx-scrim',
        {
            "app:shared/viewer_shell.js",
            "app:shared/lightbox.js",  # "these images are no longer in memory", no viewer to frame
        },
    ),
    # board 3 of the UI consistency canvas (2026-10-26): every empty and loading look is ui/empty.js's
    "an empty state, slot or no-match of its own (ui/empty.js)": (
        r'class="[^"]*(empty|empty-state|empty-inline|empty-slot|empty-glyph|no-match|placeholder|cat-empty|rail-empty|log-empty'
        r"|bd-empty|lv-empty|hist-empty|anim-empty|pick-detail-empty)",
        {
            "app:ui/empty.js",
            "sprite:empty.js",
            "app:shared/pickdetail.js",  # the pane's own `empty` state around an EmptySlot
            "sprite:stages/pick_tray.js",  # the loop's box before any pick sits inside a button: a span, not a div
        },
    ),
    "an empty sentence as a hint line (EmptyState inline)": (
        r'<(p|div|span) class="[^"]*hint[^"]*">\s*(No |Nothing |nothing |None |no \w+ yet)',
        {
            "app:panels/board/kinds.js",  # a colours thing with none: its value, not a section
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
    "a page head (PageHead)": (r'class="(cat-toolbar|plib-head|pdetail-head)', set()),
    "a side drawer (Drawer)": (r'class="(lib-drawer|plib)"', set()),
    "a facts list (Facts)": (
        r"<dl",
        {"app:ui/facts.js", "app:stages/pipeline.js"},
    ),  # pipeline: its shape card
    "a pick tile (ImageTile pick, pick mini)": (
        r'class=\$?\{?"(ptile-pick|ptile-mini|copy-tile|mc-thumb|char-ref)',
        {"app:shared/imagetile.js"},
    ),
    # the gallery's and the library's tiles are one (shared/asset_tile.js), seed shown or not
    "a render or library card of its own (AssetTile)": (
        r"<\$\{ImageTile\}(?![^>]*\b(pick|compact)\b)[^>]*api\.(generate|library)\.thumbUrl"
        r'|class=\$?\{?"(kind-badge kind-|missing-tag|(mono )?tile-date)',
        {
            "app:shared/asset_tile.js",
            "app:panels/batchview.js",  # a run's renders to look through: no marks, menu or keep
        },
    ),
    "a thumbnail drawn as a bare <img> (Thumb)": (
        r"<img\b[^>]*src=\$\{api\.(generate|library|games|projects)\.(thumbUrl|libraryThumb|previewUrl)\(",
        set(),
    ),
    "a remove asked with ConfirmDialog (RemoveDialog)": (
        r'<\$\{ConfirmDialog\}\s+title=\$?\{?[`"]remove',
        set(),
    ),
    "a format helper of its own (lib/format.js)": (
        r"\bfunction (pad|plural|folderName|clamp|playText)\b|\bconst (pad|plural|folderName|clamp|playText) = ",
        {
            "app:lib/format.js",
            "sprite:format.js",
            # the controls keep their own clamp: they are copied to sprite-workbench, whose format.js has none
            "app:ui/color_box.js",
            "sprite:color_box.js",
        },
    ),
    "a plural of its own (plural)": (
        r'\$\{([^{}`]+?)\} \$\{\1 === 1 \? "(\w+)" : "\2s"\}|\$\{([^{}`]+?)\} \w+\$\{\3 === 1 \? "" : "s"\}',
        set(),
    ),
    "a path's last part split by hand (folderName)": (
        r"\.split\(/\[\\\\/\]/\)",
        {"app:lib/format.js", "sprite:format.js"},
    ),
    "a remove asked with ConfirmDialog, its action named (RemoveDialog)": (
        r'<\$\{ConfirmDialog\}[^>]*action=\$\{[^}]*"remove',
        {
            "app:stages/build/build.js",  # animate's "remove … from the sheet?": left for the UI pass
        },
    ),
}


def sources():
    for tag, root in (("app", STATIC), ("sprite", SPRITE)):
        for path in sorted(root.rglob("*.js")):
            rel = path.relative_to(root).as_posix()
            if not rel.startswith("vendor/"):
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


def test_every_allowed_file_still_exists():
    names = {name for name, _ in sources()}
    stale = sorted(
        name for _, allowed in PATTERNS.values() for name in allowed if name not in names
    )
    assert not stale, f"allowlist names files that are gone: {stale}"


def test_every_shared_component_is_in_the_catalogue():
    """A component in ui/ or shared/ that the catalogue does not name is one nobody will reach for
    (component-catalog.md, Keeping this page true). The icons are listed in ui/icons.js itself."""
    named = set(re.findall(r"`([A-Za-z]\w*)", CATALOGUE.read_text(encoding="utf-8")))
    missing = sorted(
        f"{path.relative_to(STATIC).as_posix()}: {name}"
        for folder in ("ui", "shared")
        for path in (STATIC / folder).glob("*.js")
        if path.name != "icons.js"
        for name in EXPORTS.findall(path.read_text(encoding="utf-8"))
        if name not in named
    )
    assert not missing, "not in docs/spec/component-catalog.md:\n" + "\n".join(missing)


# The general controls: sprite-workbench's copies of asset-workbench's ui/ modules (test_copies.py).
CONTROLS = (
    "toggles.js",
    "tabs.js",
    "key_hints.js",
    "select.js",
    "query_input.js",
    "menus.js",
    "fields.js",
    "color_box.js",
)
# the components each exports (their hooks and constants are their own business)
EXPORTS = re.compile(r"^export function ([A-Z]\w*)", re.M)
RE_EXPORT = re.compile(r'^export \{([^}]*)\} from "\./(\w+\.js)";', re.M)


def test_sprite_components_re_exports_every_general_control():
    components = (SPRITE / "components.js").read_text(encoding="utf-8")
    shared = {
        (module, name.strip())
        for names, module in RE_EXPORT.findall(components)
        for name in names.split(",")
        if name.strip()
    }
    missing = sorted(
        f"{name} ({module})"
        for module in CONTROLS
        for name in EXPORTS.findall((SPRITE / module).read_text(encoding="utf-8"))
        if (module, name) not in shared
    )
    assert not missing, f"sprite-workbench's components.js does not re-export {missing}"

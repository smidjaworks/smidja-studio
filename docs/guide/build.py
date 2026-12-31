"""Write the guide, docs/guide/html/, from markdown, and the project site's copy of it.

    python docs/guide/build.py           write docs/guide/html/ and site/'s copy of it
    python docs/guide/build.py --check   write nothing; exit 1 when a file is stale

Stdlib only, run from anywhere. The output is committed: the site has no build step when it
is served, and the app serves html/ as it is (docs/guide/README.md). What each page is made
from:

- index.html: written here (GROUPS, TOOLS, the map's MAP_IN and MAP_OUT).
- guide.html: docs/guide/src/guide.md, in its own shape (see Site.guide): each `##` is a run
  with its video and numbered steps, each step's still beside it. media.py makes them.
- app-<section>.html and tool-<tool>.html: docs/guide/src/<page>.md, short pages written for
  a user. The section's spec (docs/spec/sections/) and the tool's README hold the rest; the
  page links to them. Every section in GROUPS and tool in TOOLS needs one.
- examples.html: every tools/<tool>/examples/README.md, their quoted output as committed,
  with the tracked pictures in FIGURES shown under each tool's heading.

Beside the pages: style.css and docs/docs.css (copied from docs/guide/), assets/logo.svg (the
app's logo), assets/guide/ (the runs' clips and stills, from docs/guide/media/) and help.json,
each section's help line by "<page>#<heading id>", for the app's "?" (see HELP), and search.json,
every section of the app's and the tools' pages and every run with its words, which the app's
guide searches in the page (see sections_of()). Everything but help.json, search.json and the logo
is copied into site/ as well (SITE_COPY): a static host serves site/ alone, so its links cannot
reach docs/guide/.

A link to a markdown file that has a page goes to that page; any other link into the
repository goes to GitHub (blob/main for a file, tree/main for a folder). A picture is
copied into html/assets/docs/ only when git tracks it; an untracked one becomes its alt
text, so the guide never points into an ignored folder.

The renderer below handles what these files use: headings, paragraphs, lists (nested),
fenced code, tables, block quotes, links, images, code spans, bold and italics.

>>> inline("**`grid`** is *the* default, see [x](https://a.b)", None)
'<strong><code>grid</code></strong> is <em>the</em> default, see <a href="https://a.b">x</a>'
>>> render(["- a", "  - b", "- c"], None)
'<ul>\\n<li>a\\n<ul>\\n<li>b</li>\\n</ul></li>\\n<li>c</li>\\n</ul>'
"""

from __future__ import annotations

import ast
import doctest
import html
import json
import posixpath
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

GUIDE = Path(__file__).resolve().parent
REPO = GUIDE.parent.parent
SRC = GUIDE / "src"
HTML = GUIDE / "html"
OUT = HTML / "docs"
HELP_FILE = HTML / "help.json"
SEARCH_FILE = HTML / "search.json"
LOGO = REPO / "apps/asset-workbench/branding/smidja-studio/smidja-studio-logo.svg"
# The site's copy of html/: what a static host serving site/ alone needs of it. The site keeps
# its own logo, and help.json is for the app only.
SITE = REPO / "site"
SITE_COPY = ("docs/", "assets/docs/", "assets/guide/", "style.css")
# The folders the build owns, in html/ and in site/: a file there it did not write is removed.
OWNED = ("docs", "assets/docs", "assets/guide")
# Repo paths of the runs' clips and stills (media.py writes them) and of the kept figures.
MEDIA = "docs/guide/media/"
# The pages written for users. One stands alone: it links to other pages, never into the
# repository (a spec, a README, source), which is written for whoever changes the code.
USER_PAGES = "docs/guide/src/"
FIGURES_DIR = "docs/guide/figures/"
TEXT = (".html", ".css", ".json", ".svg")
# The one list of models by licence (the app's; its settings › models and game › licences read it
# too). A user page's `<!-- models:<group> -->` line becomes that group's table.
MODELS = REPO / "apps/asset-workbench/src/asset_workbench/model_licences.json"
MODELS_MARK = re.compile(r"^<!-- models:([a-z_]+) -->$")


def text_bytes(path: Path) -> bytes:
    """A hand-written text file as the build copies it: "\\n" lines, whatever the checkout has."""
    return path.read_bytes().replace(b"\r\n", b"\n")


GITHUB = "https://github.com/smidjaworks/smidja-studio"

# The app's sections, grouped as its rail is (make, kept, plan), then what is around every
# place; the words are for users. Every section has a page.
AROUND = "Around the app"
GROUPS = [
    (
        "Make",
        [
            ("board", "Board", "the game's ideas: pictures, notes, groups and links"),
            (
                "recipes",
                "Recipes",
                "named plans of steps run on the server, from a board to what you keep",
            ),
            ("generate", "Generate", "pipelines and the render line: images, clips, music"),
            ("build", "Build", "the frame places (edit, sheet, layers), versions, the set bar"),
            ("pick", "Pick", "choose the frames worth keeping, from edit or a clip"),
            ("edit", "Edit", "paint, remove the background, resize, anchors"),
            ("pack", "Sheet", "a sprite sheet, its atlas and engine files"),
            ("animate", "Animate", "the sheet's named animations and their timing"),
            ("compose", "Layers", "sets laid over one of the sheet's animations, made a set"),
        ],
    ),
    (
        "Kept",
        [
            ("assets", "Assets", "review renders, keep them, search what is kept; history"),
            ("framesets", "Frame sets", "every set of frames in a game, in assets: size, versions"),
            ("prompts", "Prompts", "a batch written by an LLM, the prompt library, refine"),
        ],
    ),
    (
        "Plan",
        [
            ("catalog", "Catalog", "what the game needs, and exporting it to the game"),
            ("story", "Story", "acts, quests and their steps, what each owes, and the map"),
            ("sound", "Sound", "a voice for each character, their lines and sounds; experimental"),
            ("game", "Game", "a game's folder: pipelines, footage sources, tags, licences, Godot"),
            ("disk", "Disk", "what a game takes on disk, and what can be cleared and remade"),
            (
                "godot",
                "Working in a Godot project",
                "a game inside its Godot project: the work Godot skips, the art synced in",
            ),
        ],
    ),
    (
        AROUND,
        [
            (
                "shell",
                "Shell and settings",
                "the title bar, the games window and the rail; jobs, history, help, keys, every setting",
            ),
            ("pickers", "Pickers", "the one way a picture is chosen, everywhere"),
            (
                "log",
                "Log",
                "what the app did and why it failed, what agents did, tokens and cost",
            ),
            (
                "licences",
                "Models and licences",
                "what each model's licence lets you do with what it makes, and in the EU",
            ),
            (
                "agents",
                "Working with an agent",
                "an AI agent such as Claude Code at work in the app over MCP, while you watch",
            ),
            ("agent-tools", "Its tools", "every tool an agent may use, by the groups you choose"),
            (
                "terminal",
                "From a terminal",
                "the same tools as commands, for a batch or a script of your own",
            ),
        ],
    ),
]

# Sections that live inside another in the app: the frame places, disk and Godot, tabs of game,
# and the agent's tools and the terminal, pages of working with an agent.
# The side list nests them under it, and the map shows only the section they live in.
NESTED = {
    "build": ("pick", "edit", "pack", "animate", "compose"),
    "game": ("disk", "godot"),
    "agents": ("agent-tools", "terminal"),
}
INSIDE = {child for children in NESTED.values() for child in children}

# The command-line tools in pipeline order: project folder, command, what it does.
TOOLS = [
    ("prompt-forge", "forge-prompts", "one prompt in, a batch of model-tuned variations out"),
    ("comfy-batch", "batch-comfy", "render a batch through ComfyUI, with a manifest of seeds"),
    ("contact-sheet", "contact-sheet", "one page of renders with their prompts and seeds"),
    ("frame-extractor", "extract-frames", "the frames of an mp4 as PNGs"),
    ("frame-picker", "pick-frames", "drop the near-duplicates"),
    ("frame-sequencer", "sequence-frames", "the frames you name, in the order they play"),
    (
        "background-remover",
        "remove-background",
        "key a flat background out; hard edges for pixel art",
    ),
    (
        "sprite-cleaner",
        "clean-sprites",
        "stray pixels out of a cutout: specks, pinholes, leftovers",
    ),
    ("frame-placer", "place-frames", "every frame cut to one box, each at its own place"),
    ("frame-sizer", "size-frames", "a set brought to one character height, or one size"),
    ("frame-warper", "warp-frames", "a flat drawing laid on an isometric floor or wall"),
    (
        "sprite-packer",
        "pack-sprites",
        "a folder of images into a sheet plus an atlas; recolour-sprites recolours a set, "
        "tiled-set writes tilesets for Tiled",
    ),
    ("animation-builder", "build-animation", "gif, apng or animated webp"),
    ("palette-extractor", "extract-palette", "the colours of an image or a folder, as JSON"),
]

# Tracked pictures shown under each tool on the examples page: (repo path, caption). What an
# example writes only into its untracked out/ is kept in docs/guide/figures/.
FRAME = "tools/background-remover/examples/input/frame_000005_t0.208s.png"
FIGURES = {
    "frame-extractor": [(FRAME, "a frame of the clip")],
    "background-remover": [
        (FRAME, "in: a frame on white"),
        ("docs/guide/figures/stage-cutout.png", "out: example 4, --soft 40 --despill"),
        ("tools/background-remover/examples/pixel-art/fox-on-white.png", "in: pixel art on white"),
        ("docs/guide/figures/stage-pixel.png", "out: -m pixel, hard edges"),
    ],
    "contact-sheet": [
        ("tools/contact-sheet/examples/result/exported.png", "result/exported.png"),
        ("tools/contact-sheet/examples/result/line-up.png", "result/line-up.png: at one scale"),
    ],
    "sprite-packer": [("tools/sprite-packer/examples/result/fox.png", "result/fox.png")],
    "animation-builder": [("tools/animation-builder/examples/result/fox.gif", "result/fox.gif")],
}

# The map on the index: where a person starts (what they hold, the section it goes into) and
# what comes out at the end.
MAP_IN = [("a prompt", "prompts"), ("a picture", "board"), ("a video clip", "pick")]
MAP_OUT = ["sprite sheets", "gifs", "voice lines", "Godot scenes"]

FONTS = (
    "https://fonts.googleapis.com/css2?family=Jersey+10&family=Silkscreen:wght@400;700"
    "&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap"
)


# --- the markdown renderer -------------------------------------------------------------------


class Ctx:
    """Where a markdown file sits, so its links and pictures resolve, and its heading ids."""

    def __init__(
        self,
        src: str,
        site: Site,
        shift: int = 0,
        first_id: str | None = None,
        ids: dict[str, int] | None = None,
    ):
        self.src, self.site, self.shift, self.first_id = src, site, shift, first_id
        # Shared when several files make one page (the examples), so no two headings share an id.
        self.ids: dict[str, int] = {} if ids is None else ids
        self.toc: list[tuple[int, str, str]] = []
        self.help: dict[str, str] = {}  # a heading's id -> the help line its section opens with

    def slug(self, text: str) -> str:
        base = "-".join(re.findall(r"[a-z0-9]+", text.lower())) or "part"
        n = self.ids.get(base, 0)
        self.ids[base] = n + 1
        return base if n == 0 else f"{base}-{n}"


FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([\w+-]*)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
# A section's help line: `> help: <sentence>`, first under its heading. The page shows it as the
# section's first paragraph; help.json keeps it for the app's "?" on the setting the section is
# about (ui/help_tip.tsx), so it is plain words, without markup, and one line.
HELP = re.compile(r"^>\s*help:\s*(.+?)\s*$")


def model_group(licence: dict, region: str = "eu") -> str:
    """Which of the guide's groups a licence puts its models in, for a studio in the EU.

    >>> model_group({"verdict": "ok", "outside": ["eu"]})
    'not_eu'
    >>> model_group({"verdict": "condition"})
    'condition'
    """
    if region in licence.get("outside", []):
        return "not_eu"
    return licence["verdict"]


def model_condition(licence: dict) -> str:
    credit = licence.get("credit")
    terms = licence.get("terms", "")
    if credit and terms:
        return f"show the name *{credit}* in your credits; {terms}"
    return terms


def models_table(group: str, table: dict) -> list[str]:
    """The markdown table of one group's models: name (and whether a starter runs it), what it
    is for, its licence (with the condition or the countries left out, where the group has
    them), and links to its page and its licence.

    >>> t = {"licences": {"mit": {"name": "MIT", "verdict": "ok", "url": "https://l"}},
    ...      "models": [{"name": "A", "licence": "mit", "used_for": "pictures",
    ...                  "page": "https://p", "support": "starter"}]}
    >>> models_table("ok", t)[2]
    '| A (supported) | pictures | MIT | [model page](https://p) · [licence](https://l) |'
    """
    extra = {"condition": "The condition", "not_eu": "Outside the EU"}.get(group)
    head = ["Model", "Used for", "Licence"] + ([extra] if extra else []) + ["Links"]
    rows = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for model in table["models"]:
        licence = table["licences"][model["licence"]]
        if model_group(licence) != group:
            continue
        name = model["name"] + (" (supported)" if model["support"] == "starter" else "")
        url = model.get("licence_url") or licence.get("url")
        links = f"[model page]({model['page']})" + (f" · [licence]({url})" if url else "")
        cells = [name, model["used_for"], licence["name"]]
        cells += [model_condition(licence)] if extra else []
        rows.append("| " + " | ".join([*cells, links]) + " |")
    if len(rows) == 2:
        raise SystemExit(f"models:{group}: no model of model_licences.json is in that group")
    return rows


def with_models(text: str) -> str:
    """A user page's `<!-- models:<group> -->` lines as the tables they stand for."""
    if "<!-- models:" not in text:
        return text
    table = json.loads(MODELS.read_text(encoding="utf-8"))
    out: list[str] = []
    for line in text.splitlines():
        mark = MODELS_MARK.match(line.strip())
        out += models_table(mark.group(1), table) if mark else [line]
    return "\n".join(out)


def help_line(text: str, heading_id: str | None, ctx: Ctx | None) -> str:
    """A help line as its page shows it, kept in ctx.help under the heading it follows.

    >>> ctx = Ctx("a.md", None)
    >>> render(["## Seed scope", "", "> help: How often it changes.", "", "More."], ctx)
    '<h2 id="seed-scope">Seed scope</h2>\\n<p>How often it changes.</p>\\n<p>More.</p>'
    >>> ctx.help
    {'seed-scope': 'How often it changes.'}
    """
    where = ctx.src if ctx else "a help line"
    if heading_id is None:
        raise SystemExit(f"{where}: a help line opens a section, right under its heading: {text!r}")
    if inline(text, None) != esc(text):
        raise SystemExit(f"{where}: a help line is plain words, without markup: {text!r}")
    if ctx is not None:
        ctx.help[heading_id] = text
    return f"<p>{esc(text)}</p>"


def indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def starts_block(lines: list[str], i: int) -> bool:
    line = lines[i]
    return bool(
        FENCE.match(line)
        or HEADING.match(line)
        or ITEM.match(line)
        or RULE.match(line)
        or line.lstrip().startswith(">")
        or (line.lstrip().startswith("|") and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]))
    )


def render(lines: list[str], ctx: Ctx | None, tight: bool = False) -> str:
    """Markdown lines to HTML blocks, joined by newlines."""
    out: list[str] = []
    i, n = 0, len(lines)
    # The id of the heading just written, while nothing has followed it: where a help line goes.
    under: str | None = None
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        after, under = under, None
        if m := HELP.match(line):
            out.append(help_line(m[1], after, ctx))
            i += 1
        elif m := HEADING.match(line):
            out.append(heading(len(m[1]), m[2], ctx))
            under = ctx.toc[-1][1] if ctx else ""
            i += 1
        elif RULE.match(line):
            out.append("<hr>")
            i += 1
        else:
            block, i = other_block(lines, i, ctx, tight)
            out.append(block)
    return "\n".join(out)


def other_block(lines: list[str], i: int, ctx: Ctx | None, tight: bool) -> tuple[str, int]:
    """The block starting at line i that spans lines: fenced code, a table, a list, a quote or
    a paragraph; and the line after it."""
    line = lines[i]
    if ctx and (m := VIDEO.match(line.strip())):
        return clip(m[1], m[2], ctx), i + 1
    if m := FENCE.match(line):
        return fenced(lines, i, m)
    if line.lstrip().startswith("|") and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]):
        rows, end = run_of(lines, i + 2, lambda row: row.lstrip().startswith("|"))
        return table([line, lines[i + 1], *rows], ctx), end
    if ITEM.match(line):
        return list_block(lines, i, ctx)
    if line.lstrip().startswith(">"):
        quote, i = run_of(lines, i, lambda row: row.lstrip().startswith(">"))
        quote = [re.sub(r"^\s*> ?", "", row) for row in quote]
        return f"<blockquote>\n{render(quote, ctx)}\n</blockquote>", i
    para = [line.strip()]
    i += 1
    while i < len(lines) and lines[i].strip() and not starts_block(lines, i):
        para.append(lines[i].strip())
        i += 1
    text = inline(" ".join(para), ctx)
    return (text if tight else f"<p>{text}</p>"), i


def clip(alt: str, src: str, ctx: Ctx) -> str:
    """A short clip of one task, in the page that tells of it: a line of its own,
    `![what it shows, N seconds](../media/<clip>.mp4)`. Its poster is `<clip>-1.jpg`, the still
    media.py takes; both must be in git, as a run's are."""
    length = re.search(r"(\d+) seconds", alt)
    if not length:
        raise SystemExit(f"{ctx.src}: a clip says its length in its alt, 'N seconds': {alt!r}")
    path = ctx.site.media(repo_path(src, ctx), ctx.src)
    muted = "" if has_sound(alt, path, ctx.src) else " muted"
    poster = ctx.site.media(path.removesuffix(".mp4") + "-1.jpg", ctx.src)
    words = alt[: length.start()].rstrip(" ,;:")
    return (
        f'<figure class="clip"><video controls{muted} playsinline preload="metadata" '
        f'poster="{ctx.site.asset(poster)}" src="{ctx.site.asset(path)}" '
        f'aria-label="{esc(alt, True)}"></video>'
        f'<figcaption>{esc(words)}<span class="len">{clock(int(length[1]))}</span></figcaption>'
        "</figure>"
    )


WITH_SOUND = re.compile(r"\bwith sound\b", re.I)


def sound_track(mp4: bytes) -> bool:
    """Whether an mp4 has a sound track: a "soun" handler in its moov box.

    >>> sound_track(b"\\0\\0\\0\\x0cftypsoun" + b"\\0\\0\\0\\x0cmoovvide")
    False
    >>> sound_track(b"\\0\\0\\0\\x0cftypisom" + b"\\0\\0\\0\\x10moovvidesoun")
    True
    """
    at = 0
    while at + 8 <= len(mp4):
        size = int.from_bytes(mp4[at : at + 4], "big")
        if size < 8:  # to the end of the file, or a 64-bit length: not what media.py writes
            return False
        if mp4[at + 4 : at + 8] == b"moov":
            return b"soun" in mp4[at : at + size]
        at += size
    return False


def has_sound(alt: str, path: str, src: str) -> bool:
    """Whether a video is heard: its alt line says "with sound". Only such a player is not muted,
    so the words and the file must agree, or the build stops."""
    said = bool(WITH_SOUND.search(alt))
    if said != sound_track((REPO / path).read_bytes()):
        raise SystemExit(
            f"{src}: {path} has no sound, but its alt says 'with sound'"
            if said
            else f"{src}: {path} has sound: say 'with sound' in its alt"
        )
    return said


def run_of(lines: list[str], i: int, belongs: Callable[[str], bool]) -> tuple[list[str], int]:
    """The lines from i on that belong, and the line after them."""
    start = i
    while i < len(lines) and belongs(lines[i]):
        i += 1
    return lines[start:i], i


def fenced(lines: list[str], i: int, m: re.Match) -> tuple[str, int]:
    fence, lang, body = m[2], m[3], []
    i += 1
    while i < len(lines) and not lines[i].strip().startswith(fence):
        body.append(lines[i][min(indent(lines[i]), len(m[1])) :])
        i += 1
    cls = f' class="language-{lang}"' if lang else ""
    return f"<pre><code{cls}>{esc(chr(10).join(body))}</code></pre>", i + 1


def heading(level: int, text: str, ctx: Ctx | None) -> str:
    level = min(level + (ctx.shift if ctx else 0), 6)
    inner = inline(text, ctx)
    if ctx is None:
        return f"<h{level}>{inner}</h{level}>"
    if ctx.first_id and not ctx.toc:
        hid = ctx.first_id
    else:
        hid = ctx.slug(re.sub(r"<[^>]+>", "", inner))
    ctx.toc.append((level, hid, inner))
    return f'<h{level} id="{hid}">{inner}</h{level}>'


def item_body(lines: list[str], i: int, base: int) -> tuple[list[str], int]:
    """A list item's lines from its marker at line i, unindented, and the line after them."""
    m = ITEM.match(lines[i])
    col = base + len(m[2]) + 1
    body = [m[3]]
    i += 1
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            j = i
            while j < n and not lines[j].strip():
                j += 1
            if j < n and indent(lines[j]) >= col:
                body.extend([""] * (j - i))
                i = j
                continue
            break
        ind = indent(line)
        if ind >= col or (ind > base and ITEM.match(line)):
            body.append(line[min(ind, col) :])
        elif (ITEM.match(line) and ind <= base) or starts_block(lines, i):
            break
        else:
            body.append(line.strip())
        i += 1
    return body, i


def list_block(lines: list[str], i: int, ctx: Ctx | None) -> tuple[str, int]:
    first = ITEM.match(lines[i])
    base, ordered = len(first[1]), first[2][0].isdigit()
    items: list[list[str]] = []
    n = len(lines)

    def same_kind(line: str) -> bool:
        m = ITEM.match(line)
        return bool(m and len(m[1]) == base and m[2][0].isdigit() == ordered)

    while i < n and same_kind(lines[i]):
        body, i = item_body(lines, i, base)
        items.append(body)
        j = i
        while j < n and not lines[j].strip():
            j += 1
        if j < n and same_kind(lines[j]):
            i = j
        else:
            break
    tag = "ol" if ordered else "ul"
    start = int(first[2][:-1]) if ordered else 1
    attr = f' start="{start}"' if start != 1 else ""
    rendered = [f"<li>{render(body, ctx, tight='' not in body)}</li>" for body in items]
    return f"<{tag}{attr}>\n" + "\n".join(rendered) + f"\n</{tag}>", i


def cells(row: str) -> list[str]:
    row = row.strip()
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row
    parts, cur, code = [], "", False
    for k, ch in enumerate(row):
        if ch == "`":
            code = not code
        if ch == "|" and not code and (k == 0 or row[k - 1] != "\\"):
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip().replace("\\|", "|") for p in parts]


def table(rows: list[str], ctx: Ctx | None) -> str:
    head, aligns = cells(rows[0]), []
    for spec in cells(rows[1]):
        left, right = spec.startswith(":"), spec.endswith(":")
        aligns.append("center" if left and right else "right" if right else "")

    def row_html(tag: str, values: list[str]) -> str:
        tds = []
        for k, value in enumerate(values):
            align = aligns[k] if k < len(aligns) else ""
            style = f' style="text-align:{align}"' if align else ""
            tds.append(f"<{tag}{style}>{inline(value, ctx)}</{tag}>")
        return "<tr>" + "".join(tds) + "</tr>"

    body = "\n".join(row_html("td", cells(r)) for r in rows[2:])
    return (
        f'<div class="table-box"><table>\n<thead>{row_html("th", head)}</thead>\n'
        f"<tbody>\n{body}\n</tbody>\n</table></div>"
    )


INLINE = re.compile(
    r"(?P<tick>`+)(?P<code>.+?)(?P=tick)"
    r"|!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|\[(?P<text>(?:[^\[\]]|\[[^\]]*\])*)\]\((?P<href>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|<(?P<auto>https?://[^>\s]+)>"
    r"|\\(?P<escaped>[\\`*_\[\]()#|<>!{}.+-])"
)


def esc(text: str, quote: bool = False) -> str:
    return html.escape(text, quote=quote)


def inline(text: str, ctx: Ctx | None) -> str:
    """One line of markdown to HTML: spans first, kept aside while emphasis is applied."""
    held: list[str] = []

    def hold(m: re.Match) -> str:
        if m["tick"]:
            code = m["code"]
            if code.startswith(" ") and code.endswith(" ") and code.strip():
                code = code[1:-1]
            piece = f"<code>{esc(code)}</code>"
        elif m["src"] is not None:
            piece = image(m["alt"], m["src"], ctx)
        elif m["href"] is not None:
            href = resolve(m["href"], ctx)
            piece = f'<a href="{esc(href, True)}">{inline(m["text"], ctx)}</a>'
        elif m["auto"]:
            piece = f'<a href="{esc(m["auto"], True)}">{esc(m["auto"])}</a>'
        else:
            piece = esc(m["escaped"])
        held.append(piece)
        return f"\x00{len(held) - 1}\x00"

    text = esc(INLINE.sub(hold, text))
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<![\w])_(?=\S)(.+?)(?<=\S)_(?![\w])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: held[int(m[1])], text)


def repo_path(target: str, ctx: Ctx) -> str:
    return posixpath.normpath(posixpath.join(posixpath.dirname(ctx.src), target))


def resolve(href: str, ctx: Ctx | None) -> str:
    """A link as it was written to where it goes from html/docs/."""
    if ctx is None or re.match(r"^([a-z]+:|#)", href):
        return href
    target, _, anchor = href.partition("#")
    path = repo_path(target, ctx)
    page = ctx.site.pages.get(path)
    if page:
        if anchor and "#" not in page:
            return f"{page}#{anchor}"
        return page
    if path not in ctx.site.tracked and path not in ctx.site.folders:
        raise SystemExit(f"{ctx.src}: a link to nothing git holds: {href}")
    if ctx.src.startswith(USER_PAGES):
        raise SystemExit(f"{ctx.src}: a user page links to user pages, not into the repo: {href}")
    kind = "tree" if path in ctx.site.folders else "blob"
    return f"{GITHUB}/{kind}/main/{path}" + (f"#{anchor}" if anchor else "")


def image(alt: str, src: str, ctx: Ctx | None) -> str:
    if ctx is None or re.match(r"^[a-z]+:", src):
        return f'<img src="{esc(src, True)}" alt="{esc(alt, True)}">'
    path = repo_path(src, ctx)
    if path not in ctx.site.tracked:
        return esc(alt)
    return f'<img src="{ctx.site.asset(path)}" alt="{esc(alt, True)}">'


class Section(TypedDict, total=False):
    """One section of a page as the app's guide searches it: where it is, its heading, the page's
    name and its words, plain. A run's carries its length in seconds too."""

    page: str
    anchor: str
    title: str
    page_title: str
    text: str
    seconds: int


# A heading with its id, as heading() writes it; the tags a section's words are taken out of.
SECTION_HEAD = re.compile(r'<h([1-6]) id="([^"]+)">(.*?)</h\1>', re.S)
BLOCK_TAG = re.compile(
    r"</?(?:p|li|ul|ol|pre|blockquote|table|thead|tbody|tr|td|th|h\d|div|br|section|figure)\b[^>]*>"
)


def plain(text: str) -> str:
    """HTML as the words it shows, on one line.

    >>> plain("<p>Some <strong>bold</strong> &amp; more.</p><ul><li>a</li><li>b</li></ul>")
    'Some bold & more. a b'
    """
    text = re.sub(r"<[^>]+>", "", BLOCK_TAG.sub(" ", text))
    return " ".join(html.unescape(text).split())


def sections_of(page: str, page_title: str, body: str) -> list[Section]:
    """Each heading of a page's body with the words under it, up to the next heading.

    >>> body = '<h1 id="x">X</h1><p>Intro.</p><h2 id="a">A &amp; b</h2><p>Some <b>words</b>.</p>'
    >>> sections_of("app-x", "X", body)[1]
    {'page': 'app-x', 'anchor': 'a', 'title': 'A & b', 'page_title': 'X', 'text': 'Some words.'}
    """
    heads = list(SECTION_HEAD.finditer(body))
    ends = [head.start() for head in heads[1:]] + [len(body)]
    return [
        {
            "page": page,
            "anchor": head[2],
            "title": plain(head[3]),
            "page_title": page_title,
            "text": plain(body[head.end() : end]),
        }
        for head, end in zip(heads, ends)
    ]


# A page's opening paragraph: a plain one or the overview's lede, never the line above the title
# (.folio) or the one under it (.note).
OPENING = re.compile(r'<p(?: class="lede")?>(.*?)</p>', re.S)


def description(body: str, most: int = 160) -> str:
    """What a link to the page says of it: its opening paragraph, cut between two words.

    >>> description('<p class="folio">page 1</p><h1>A</h1><p>It <b>packs</b> frames.</p><p>B</p>')
    'It packs frames.'
    >>> description("<p>One two three four</p>", 12)
    'One two…'
    """
    found = OPENING.search(body)
    text = plain(found[1]) if found else ""
    if len(text) <= most:
        return text
    return text[: most - 1].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


LINK = re.compile(r'<a [^>]*?href="([^"]+)"')
ANCHOR = re.compile(r'\bid="([^"]+)"')


def broken_links(pages: dict[str, str]) -> list[str]:
    """The links between the pages that lead nowhere: to a page not written, or to a heading its
    page does not have. ``../`` leaves the docs for the site, and an address is another's.

    >>> broken_links({"a.html": '<h1 id="x">A</h1><a href="#x">x</a> <a href="b.html#y">y</a>'})
    ['a.html: b.html#y']
    >>> broken_links({"a.html": '<a href="#no">n</a> <a href="../index.html">home</a>'})
    ['a.html: #no']
    """
    ids = {name: set(ANCHOR.findall(text)) for name, text in pages.items()}
    broken = []
    for name, text in pages.items():
        for href in LINK.findall(text):
            if href.startswith("../") or re.match(r"[a-z]+:", href):
                continue
            page, _, anchor = html.unescape(href).partition("#")
            page = page or name
            if page not in ids or (anchor and anchor not in ids[page]):
                broken.append(f"{name}: {href}")
    return broken


def options_of(source: str) -> list[str]:
    """The options a tool's command line takes, each by its longest spelling.

    >>> options_of("p.add_argument('input')\\np.add_argument('-o', '--output', type=str)")
    ['--output']
    """
    found = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        if node.func.attr != "add_argument":
            continue
        names = [arg.value for arg in node.args if isinstance(arg, ast.Constant)]
        options = [str(name) for name in names if str(name).startswith("-")]
        if options:
            found.append(max(options, key=len))
    return found


def unsaid_options(tool: str, page: str) -> list[str]:
    """The options of a tool's commands its page never names."""
    sources = sorted((REPO / "tools" / tool / "src").rglob("*.py"))
    options = {name for path in sources for name in options_of(path.read_text(encoding="utf-8"))}
    return sorted(o for o in options if not re.search(rf"(?<![\w-]){re.escape(o)}(?![\w-])", page))


def stop_on_gaps(pages: dict[str, str]) -> None:
    """Stops the build on a tool's option its page never names, and on a link that leads nowhere."""
    for tool, _, _ in TOOLS:
        source = SRC / f"tool-{tool}.md"
        unsaid = unsaid_options(tool, source.read_text(encoding="utf-8"))
        if unsaid:
            raise SystemExit(f"{source.relative_to(REPO).as_posix()} does not name {unsaid}")
    broken = broken_links(pages)
    if broken:
        raise SystemExit("links that lead nowhere:\n" + "\n".join(broken))


def search_json(entries: list[Section]) -> bytes:
    """The search index, one section a line."""
    lines = ",\n".join(json.dumps(entry, ensure_ascii=False) for entry in entries)
    return f"[\n{lines}\n]\n".encode()


class Run(TypedDict):
    """One run of the guide, as its page shows it."""

    n: int
    title: str
    heading: str
    id: str
    chapter: str
    seconds: int
    alt: str
    video: str
    # Whether it is heard: the page says so, and its player is not muted.
    sound: bool
    poster: str
    steps: list[str]


# --- the pages -------------------------------------------------------------------------------


class Site:
    def __init__(self) -> None:
        listed = subprocess.run(
            ["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True
        ).stdout
        self.tracked = set(listed.decode("utf-8").split("\0")) - {""}
        self.folders: set[str] = set()  # every folder holding a tracked file, for links
        for path in self.tracked:
            while (path := posixpath.dirname(path)) and path not in self.folders:
                self.folders.add(path)
        self.pages: dict[str, str] = {
            "docs/spec/sections/README.md": "index.html",
            "docs/guide/src/index.md": "index.html",  # the overview has no source; its name links
        }
        for _, sections in GROUPS:
            for key, _, _ in sections:
                self.pages[f"docs/spec/sections/{key}.md"] = f"app-{key}.html"
        for page in SRC.glob("*.md"):
            self.pages[f"docs/guide/src/{page.name}"] = f"{page.stem}.html"
        for tool, _, _ in TOOLS:
            self.pages[f"tools/{tool}/README.md"] = f"tool-{tool}.html"
            self.pages[f"tools/{tool}"] = f"tool-{tool}.html"
            self.pages[f"tools/{tool}/examples/README.md"] = f"examples.html#ex-{tool}"
            self.pages[f"tools/{tool}/examples"] = f"examples.html#ex-{tool}"
        self.copies: dict[str, str] = {}  # html/assets/<folder>/<name> -> repo path
        self.help: dict[str, str] = {}  # "<page>#<heading id>" -> the section's help line
        self.search: list[Section] = []  # every section of the app's and tools' pages, every run
        self.guide_summary = guide_summary(self.read("docs/guide/src/guide.md"))
        self.booklet = booklet()
        self.number = {name: n for n, (name, _, _) in enumerate(self.booklet, 1)}

    def asset(self, path: str) -> str:
        """The src of a tracked picture or clip, copied beside the pages: a run's media into
        assets/guide/, any other picture into assets/docs/."""
        if path.startswith(MEDIA):
            name = "guide/" + path.removeprefix(MEDIA)
        else:
            name = "docs/" + path.removeprefix("tools/").removeprefix(FIGURES_DIR).replace("/", "-")
        self.copies[name] = path
        return f"../assets/{name}"

    def read(self, path: str) -> str:
        return (REPO / path).read_text(encoding="utf-8")

    def nav(self, current: str, toc: list[tuple[int, str, str]]) -> str:
        def link(href: str, label: str, note: str = "") -> str:
            here = ' aria-current="page"' if href == current else ""
            small = f" <small>{esc(note)}</small>" if note else ""
            entry = (
                f'<li><a href="{href}"{here}><span class="label">{esc(label)}{small}</span>'
                f'<span class="pno" aria-hidden="true">p.{self.number[href]}</span></a>'
            )
            if href == current and toc:
                inner = "".join(
                    f'<li class="lvl{level}"><a href="#{hid}">{re.sub(r"<[^>]+>", "", text)}</a></li>'
                    for level, hid, text in toc
                    if level in (2, 3) and not (current == "examples.html" and level == 3)
                )
                entry += f'<ul class="toc">{inner}</ul>' if inner else ""
            return entry + "</li>"

        guide = (
            '<a class="guide-link" href="guide.html"><span class="pixel">the guide ▶</span>'
            f"<small>{esc(self.guide_summary)} · start here</small></a>"
        )
        parts = [guide, '<ul class="side-list">', link("index.html", "Overview"), "</ul>"]
        for title, sections in GROUPS:
            labels = {key: label for key, label, _ in sections}
            parts.append(f'<p class="side-head">{esc(title)}</p><ul class="side-list">')
            for key, label, _ in sections:
                if key in INSIDE:
                    continue
                entry = link(f"app-{key}.html", label)
                if key in NESTED:
                    inner = "".join(
                        link(f"app-{child}.html", labels[child]) for child in NESTED[key]
                    )
                    entry = entry.removesuffix("</li>") + f'<ul class="side-sub">{inner}</ul></li>'
                parts.append(entry)
            parts.append("</ul>")
        tool_here = " open" if current.startswith("tool-") else ""
        parts.append(
            f'<details class="side-fold"{tool_here}><summary>{len(TOOLS)} command-line tools'
            '</summary><ul class="side-list">'
        )
        parts += [link(f"tool-{tool}.html", tool) for tool, _, _ in TOOLS]
        parts.append("</ul></details>")
        parts.append('<ul class="side-list side-last">')
        parts.append(link("examples.html", "Examples", "real runs"))
        parts.append("</ul>")
        return "\n".join(parts)

    def page(self, name: str, title: str, body: str, toc: list, source: str = "") -> str:
        foot = ""
        if source:
            foot = (
                f'<p class="source">Made from <a href="{GITHUB}/blob/main/{source}">'
                f"<code>{esc(source)}</code></a>.</p>"
            )
        n = self.number[name]
        content = DOCS_CONTENT.format(
            nav=self.nav(name, toc),
            n=n,
            body=self.folio(name) + "\n" + body,
            foot=foot + self.pager(name),
        )
        return self.shell(title, content, name)

    def folio(self, name: str) -> str:
        """The line above a page's title: its number in the booklet and the part it is in."""
        _, _, part = self.booklet[self.number[name] - 1]
        return f'<p class="folio"><span>page {self.number[name]} · {esc(part)}</span></p>'

    def pager(self, name: str) -> str:
        """The pages either side, and where this one stands, at the foot of a page."""
        n = self.number[name]
        back = self.booklet[n - 2] if n > 1 else None
        on = self.booklet[n] if n < len(self.booklet) else None
        parts = ['<nav class="pager" aria-label="Pages either side">']
        if back:
            parts.append(f'<a class="back" href="{back[0]}">◀ {esc(back[1].lower())}</a>')
        parts.append(f'<span class="count">p.{n} of {len(self.booklet)}</span>')
        if on:
            parts.append(f'<a class="on" href="{on[0]}">{esc(on[1].lower())} ▶</a>')
        return "\n".join([*parts, "</nav>"])

    def shell(self, title: str, content: str, current: str = "") -> str:
        """Every page's head, bar and foot around its content."""
        here = ' aria-current="page"'
        links = "\n".join(
            f'      <a href="{href}"{here if href == current else ""}>{label}</a>'
            for href, label in (
                ("index.html", "Docs"),
                ("guide.html", "Guide"),
                ("examples.html", "Examples"),
            )
        )
        return PAGE.format(
            title=esc(title),
            about=esc(description(content), True),
            fonts=esc(FONTS, True),
            github=GITHUB,
            content=content,
            links=links,
        )

    def build(self) -> dict[Path, bytes]:
        files: dict[Path, bytes] = {}

        def put(name: str, text: str) -> None:
            files[OUT / name] = text.encode("utf-8")

        put("index.html", self.page("index.html", "Docs", index_body(self.number), []))
        put("guide.html", self.guide())

        def written(name: str, title: str, note: str = "") -> None:
            src = f"docs/guide/src/{name}.md"
            if not (REPO / src).is_file():
                raise SystemExit(
                    f"missing: {src} (every page is written there; see docs/guide/README.md)"
                )
            ctx = Ctx(src, self)
            body = render(with_models(self.read(src)).splitlines(), ctx)
            self.help.update({f"{name}#{anchor}": line for anchor, line in ctx.help.items()})
            self.search += sections_of(name, title, body)
            body = noted(body, note)
            put(f"{name}.html", self.page(f"{name}.html", title, body, ctx.toc, src))

        for _, sections in GROUPS:
            for key, label, _ in sections:
                written(f"app-{key}", label)
        for tool, command, _ in TOOLS:
            written(f"tool-{tool}", tool, f"Command: <code>{command}</code>")
        put("examples.html", self.examples())
        stop_on_gaps({path.name: text.decode("utf-8") for path, text in files.items()})
        for name, path in sorted(self.copies.items()):
            files[HTML / "assets" / name] = (REPO / path).read_bytes()
        files[HTML / "style.css"] = text_bytes(GUIDE / "style.css")
        files[OUT / "docs.css"] = text_bytes(GUIDE / "docs.css")
        files[HTML / "assets" / "logo.svg"] = text_bytes(LOGO)
        lines = json.dumps(dict(sorted(self.help.items())), indent=2, ensure_ascii=False)
        files[HELP_FILE] = (lines + "\n").encode("utf-8")
        files[SEARCH_FILE] = search_json(self.search)
        for path, data in list(files.items()):
            if path.relative_to(HTML).as_posix().startswith(SITE_COPY):
                files[SITE / path.relative_to(HTML)] = data
        return files

    def guide(self) -> str:
        """The guide: the runs listed by chapter beside the run shown, its video and steps.

        After the intro, `## chapter` opens a chapter and `### title` a run in it: a line
        `![what it shows, N seconds](<video>.mp4)` and steps written ``1. `m:ss` text``, the
        time the step starts in the video, or ``1. `m:ss` `→ place` text`` when the step happens
        in a place of the app. Step n shows `<video>-<n>.jpg`. A video that has sound says "with
        sound" in its alt. Anything else stops the build, so a slip shows."""
        src = "docs/guide/src/guide.md"
        ctx = Ctx(src, self)
        lines = self.read(src).splitlines()
        heads = [i for i, line in enumerate(lines) if line.startswith("## ")]
        if not lines or not lines[0].startswith("# ") or not heads:
            raise SystemExit(f"{src}: a # title, an intro, then ## chapters of ### runs")
        title = render(lines[:1], ctx)
        intro = render(lines[1 : heads[0]], ctx)
        runs = self.guide_runs(lines, ctx, src)
        total = sum(run["seconds"] for run in runs)
        self.search += sections_of("guide", "Guide", title + "\n" + intro)
        self.search += [
            {
                "page": "guide",
                "anchor": run["id"],
                "title": plain(run["title"]),
                "page_title": "Guide",
                "text": plain(PLACE_BUTTON.sub("", "".join(run["steps"]))),
                "seconds": run["seconds"],
            }
            for run in runs
        ]
        rows, chapter = [], None
        for run in runs:
            if run["chapter"] != chapter:
                chapter = run["chapter"]
                rows.append(f'<p class="chapter-head">{esc(chapter.lower())}</p>')
            rows.append(
                f'<a class="run-row" href="#{run["id"]}"><span class="n">{run["n"]}</span>'
                f'<span>{run["title"]}</span><span class="len">{clock(run["seconds"])}</span></a>'
            )
        flows = [self.guide_flow(runs, i) for i in range(len(runs))]
        source = f'<a href="{GITHUB}/blob/main/{src}"><code>{src}</code></a>'
        content = "\n".join(
            [
                '<div class="wrap guide">',
                '<nav class="runs" aria-label="Runs">',
                f'<p class="runs-kicker">page {self.number["guide.html"]} · start here</p>',
                title,
                f'<p class="runs-meta">{len(runs)} runs · {round(total / 60)} min · filmed in the app</p>',
                '<div class="run-list">',
                *rows,
                "</div>",
                f'<div class="runs-foot">{intro}<p><a href="index.html">All docs →</a></p></div>',
                "</nav>",
                '<main class="doc guide-main">',
                *flows,
                f'<p class="source">Made from {source}.</p>',
                "</main>",
                "</div>",
                GUIDE_SCRIPT,
            ]
        )
        return self.shell("Guide", content, "guide.html")

    def guide_runs(self, lines: list[str], ctx: Ctx, src: str) -> list[Run]:
        """Each `### run` under its `## chapter`: title, id, chapter, length and steps."""
        runs: list[Run] = []
        chapter = ""
        starts = [i for i, line in enumerate(lines) if line.startswith(("## ", "### "))]
        for at, end in zip(starts, [*starts[1:], len(lines)]):
            body = [line for line in lines[at + 1 : end] if line.strip()]
            if lines[at].startswith("## "):
                if body:
                    raise SystemExit(f"{src}: a chapter holds only runs: {body[0]!r}")
                chapter = lines[at][3:].strip()
                continue
            if not chapter:
                raise SystemExit(f"{src}: {lines[at]!r} needs a ## chapter above it")
            video = VIDEO.match(body[0]) if body else None
            length = re.search(r"(\d+) seconds", video[1]) if video else None
            if not video or not length:
                raise SystemExit(
                    f"{src}: {lines[at]!r} needs its video, its length in seconds in the alt"
                )
            path = self.media(repo_path(video[2], ctx), src)
            stem = path.removesuffix(".mp4")
            steps = []
            for n, line in enumerate(body[1:], 1):
                step = STEP.match(line)
                if not step:
                    raise SystemExit(f"{src}: not a step (n. `m:ss` text): {line!r}")
                still = self.asset(self.media(f"{stem}-{n}.jpg", src))
                seconds = int(step[1]) * 60 + int(step[2])
                steps.append(
                    f'<li data-t="{seconds}"><img src="{still}" alt="" loading="lazy">'
                    f'<p><span class="step-t">{step[1]}:{step[2]}</span> {inline(step[4], ctx)}'
                    f"{place_button(step[3])}</p></li>"
                )
            title = lines[at][4:].strip()
            runs.append(
                {
                    "n": len(runs),
                    "title": inline(title, ctx),
                    "heading": heading(2, title, ctx),
                    "id": ctx.toc[-1][1],
                    "chapter": chapter,
                    "seconds": int(length[1]),
                    "alt": video[1],
                    "video": self.asset(path),
                    "sound": has_sound(video[1], path, src),
                    "poster": self.asset(stem + "-1.jpg"),
                    "steps": steps,
                }
            )
        return runs

    def guide_flow(self, runs: list[Run], i: int) -> str:
        """One run: where it stands in its chapter, its video, its steps, the runs either side."""
        run = runs[i]
        mates = [r for r in runs if r["chapter"] == run["chapter"]]
        where = esc(run["chapter"].lower())
        if len(mates) > 1:
            where += f" · {mates.index(run) + 1} of {len(mates)}"
        side = []
        if i > 0:
            side.append(
                f'<a class="btn small secondary" href="#{runs[i - 1]["id"]}">← {runs[i - 1]["title"]}</a>'
            )
        if i + 1 < len(runs):
            side.append(
                f'<a class="btn small primary" href="#{runs[i + 1]["id"]}">{runs[i + 1]["title"]} →</a>'
            )
        # It plays only when the reader asks it to (the player, or a step's time), so one with
        # sound may be heard at once.
        video = (
            f'<div class="flow-video"><video controls{"" if run["sound"] else " muted"} '
            'playsinline preload="metadata" '
            f'poster="{run["poster"]}" src="{run["video"]}" '
            f'aria-label="{esc(run["alt"], True)}"></video></div>'
        )
        if run["sound"]:
            video += "\n" + SOUND_NOTE
        return "\n".join(
            [
                '<section class="flow">',
                f'<p class="flow-where">{where}</p>',
                run["heading"],
                video,
                '<ol class="steps">',
                *run["steps"],
                "</ol>",
                f'<nav class="flow-next" aria-label="Runs either side">{"".join(side)}</nav>',
                "</section>",
            ]
        )

    def media(self, path: str, src: str) -> str:
        """A guide picture or video, which git must hold (the guide is served from what git holds)."""
        if path not in self.tracked:
            raise SystemExit(f"{src}: {path} is missing or not added to git (see media.py)")
        return path

    def examples(self) -> str:
        parts = [
            '<h1 id="examples">Examples</h1>',
            '<p class="lede">Each tool run for real, with what it printed: the frame tools on '
            "frames of a short clip, prompt-forge and comfy-batch as dry runs "
            "on a prompt of their own. To run them, use <code>pwsh examples/run.ps1</code> or "
            "<code>bash examples/run.sh</code> in a tool's folder.</p>",
        ]
        toc: list[tuple[int, str, str]] = []
        ids = {"examples": 1}
        for tool, command, _ in TOOLS:
            src = f"tools/{tool}/examples/README.md"
            ctx = Ctx(src, self, shift=1, first_id=f"ex-{tool}", ids=ids)
            lines = self.read(src).splitlines()
            lines[0] = f"# {tool}"
            body = render(lines, ctx)
            figures = "".join(
                f'<figure><div class="checker"><img src="{self.asset(path)}" alt="{esc(cap, True)}">'
                f"</div><figcaption>{esc(cap)}</figcaption></figure>"
                for path, cap in FIGURES.get(tool, [])
            )
            if figures:
                body = body.replace("</h2>", f'</h2>\n<div class="figures">{figures}</div>', 1)
            body = body.replace(
                "</h2>",
                f'</h2>\n<p class="note"><code>{command}</code> · '
                f'<a href="tool-{tool}.html">the tool\'s page</a> · '
                f'<a href="{GITHUB}/tree/main/tools/{tool}/examples">the folder on GitHub</a></p>',
                1,
            )
            parts.append(f'<section class="example">\n{body}\n</section>')
            toc += ctx.toc
        return self.page("examples.html", "Examples", "\n".join(parts), toc)


VIDEO = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+\.mp4)\)$")
# A step: its number, the time it starts in the video, the place of the app it happens in
# (`→ generate`, optional: a step about the title bar has none) and its words.
STEP = re.compile(r"^\d+\.\s+`(\d+):(\d\d)`\s+(?:`→\s*([a-z]+)`\s+)?(.*)$")


def noted(body: str, note: str) -> str:
    """A page's body with a note under its title, when it has one (a tool's command).

    >>> noted("<h1>a</h1><p>b</p>", "Command: x")
    '<h1>a</h1>\\n<p class="note">Command: x</p><p>b</p>'
    >>> noted("<h1>a</h1>", "")
    '<h1>a</h1>'
    """
    if not note:
        return body
    return body.replace("</h1>", f'</h1>\n<p class="note">{note}</p>', 1)


# Under the video of a run that has sound.
SOUND_NOTE = (
    '<p class="flow-sound"><b>With sound.</b> Play this video and you hear it. What is said is '
    "in its captions too.</p>"
)
PLACE_BUTTON = re.compile(r' <button type="button" class="step-place".*?</button>')


def place_button(place: str | None) -> str:
    """A step's "open <place> →": shown only inside the app (the site has no app to open), where
    the guide's frame takes the press and goes to the place, the guide kept beside it.

    >>> place_button("generate")
    ' <button type="button" class="step-place" data-place="generate">open generate →</button>'
    >>> place_button(None)
    ''
    """
    if not place:
        return ""
    return f' <button type="button" class="step-place" data-place="{place}">open {place} →</button>'


def clock(seconds: int) -> str:
    """A length as the guide writes it.

    >>> clock(39), clock(85)
    ('0:39', '1:25')
    """
    return f"{seconds // 60}:{seconds % 60:02d}"


# One run shows at a time, the one the address names, lit in the run list; a step's time plays
# the video from there. Without the script the runs stand one under the other, each step's
# still beside its words, and the run list jumps to them.
GUIDE_SCRIPT = """<script>
  (() => {
    const flows = [...document.querySelectorAll(".flow")];
    const rows = [...document.querySelectorAll(".run-row")];
    document.querySelector(".guide").classList.add("guide-js");
    const show = (i, moved) => {
      flows.forEach((flow, k) => {
        flow.hidden = k !== i;
        if (k !== i) flow.querySelector("video").pause();
      });
      rows.forEach((row, k) => {
        row.classList.toggle("on", k === i);
        if (k === i) row.setAttribute("aria-current", "true");
        else row.removeAttribute("aria-current");
      });
      // A run picked below the fold (a phone, or prev / next) comes up to its top.
      if (moved && flows[i].getBoundingClientRect().top < 0) flows[i].scrollIntoView();
    };
    const fromHash = (moved) => show(Math.max(0, flows.findIndex((flow) => "#" + flow.querySelector("h2").id === location.hash)), moved);
    window.addEventListener("hashchange", () => fromHash(true));
    fromHash(false);
    for (const flow of flows) {
      const video = flow.querySelector("video");
      const steps = [...flow.querySelectorAll(".steps li")];
      const mark = (i) => steps.forEach((step, k) => step.classList.toggle("on", k === i));
      steps.forEach((step, i) => {
        const go = document.createElement("button");
        go.type = "button";
        go.className = "step-go";
        go.textContent = step.querySelector(".step-t").textContent;
        go.setAttribute("aria-label", `play from step ${i + 1}`);
        go.onclick = () => {
          video.currentTime = Number(step.dataset.t);
          mark(i);
          video.play();
        };
        step.prepend(go);
      });
      video.addEventListener("timeupdate", () => {
        mark(steps.findLastIndex((step) => video.currentTime >= Number(step.dataset.t)));
      });
      mark(0);
    }
  })();
</script>"""


def guide_summary(text: str) -> str:
    """How many runs the guide has and how long they take, for the side list.

    >>> guide_summary("### A\\n![Run 0, 39 seconds](a.mp4)\\n### B\\n![Run 1, 85 seconds](b.mp4)")
    '2 runs · 2 min'
    """
    seconds = [int(m) for m in re.findall(r"^!\[[^\]]*?(\d+) seconds", text, re.M)]
    return f"{len(seconds)} runs · {round(sum(seconds) / 60)} min"


def booklet() -> list[tuple[str, str, str]]:
    """Every page in the booklet's order, numbered from 1: (file, title, the part it is in).

    >>> pages = booklet()
    >>> pages[:3]
    [('index.html', 'Overview', 'the overview'), ('guide.html', 'The guide', 'start here'), ('app-board.html', 'Board', 'make')]
    >>> pages[-1]
    ('examples.html', 'Examples', 'real runs')
    """
    pages = [("index.html", "Overview", "the overview"), ("guide.html", "The guide", "start here")]
    for title, sections in GROUPS:
        pages += [(f"app-{key}.html", label, title.lower()) for key, label, _ in sections]
    pages += [(f"tool-{tool}.html", tool, "command-line tools") for tool, _, _ in TOOLS]
    return [*pages, ("examples.html", "Examples", "real runs")]


def map_body(number: dict[str, int]) -> str:
    """The places as a flow: what a person starts with, make, kept and plan, what comes out."""
    around = next(group for group in GROUPS if group[0] == AROUND)
    stages = [
        (title, [section for section in sections if section[0] not in INSIDE])
        for title, sections in GROUPS
        if title != AROUND
    ]

    def box(key: str, label: str, blurb: str) -> str:
        href = f"app-{key}.html"
        return (
            f'<a class="map-box" href="{href}">{esc(label)}'
            f'<span class="pno" aria-hidden="true">p.{number[href]}</span><small>{esc(blurb)}</small></a>'
        )

    def chips(head: str, links: list[tuple[str, str]]) -> str:
        inner = "".join(
            f'<a class="map-chip" href="{href}">{esc(text)}</a>' for href, text in links
        )
        return f'<div class="map-row"><span class="map-head">{esc(head)}</span>{inner}</div>'

    down = '<span class="map-down" aria-hidden="true">↓</span>'
    right = '<span class="map-right" aria-hidden="true">→</span>'
    outs = "".join(f'<span class="map-out">{esc(out)}</span>' for out in MAP_OUT)
    cols = [
        f'<section class="map-col"><h3>{esc(title.lower())}</h3>'
        + down.join(box(*section) for section in sections)
        + (f'{down}<div class="map-outs">{outs}</div>' if n == len(stages) - 1 else "")
        + "</section>"
        for n, (title, sections) in enumerate(stages)
    ]
    labels = {key: label for _, sections in GROUPS for key, label, _ in sections}
    ins = "".join(
        f'<a class="map-in" href="app-{key}.html">{esc(what)} → {esc(labels[key])}</a>'
        for what, key in MAP_IN
    )
    return "\n".join(
        [
            '<div class="map">',
            f'<div class="map-row"><span class="map-head">you start with</span>{ins}</div>',
            f'<div class="map-cols">{right.join(cols)}</div>',
            chips(around[0].lower(), [(f"app-{key}.html", label) for key, label, _ in around[1]]),
            chips("under it, on the command line", [(f"tool-{t}.html", t) for t, _, _ in TOOLS]),
            "</div>",
        ]
    )


def index_body(number: dict[str, int]) -> str:
    """The overview: what the app is, the guide, the map of its places, installing, the tools."""
    rows = "".join(
        f'<tr><td class="cmd"><a href="tool-{tool}.html">{tool}</a></td>'
        f"<td><code>{command}</code></td><td>{esc(what)}</td>"
        f'<td class="pno">p.{number[f"tool-{tool}.html"]}</td></tr>'
        for tool, command, what in TOOLS
    )
    return f"""<h1 id="docs">Instruction booklet</h1>
<p class="lede">Smidja Studio helps you make the art for a 2D game. You describe what you need,
it renders pictures, clips and music, and you turn the ones you like into sprite sheets and
animations your engine can load. Your characters can <a href="app-sound.html">speak</a> too: that
part is new and still experimental, and it will be one of the main ones. It runs on your own computer in a window of its own,
and each game you work on is a folder on your disk.</p>
<p>If you are new, start with the guide: it follows one character from a first idea to a
finished sprite sheet. The other pages explain each part of the app on its own, for when you
want to know what something does.</p>
<div class="cards"><a class="card open lead" href="guide.html"><span class="pixel">The guide ▶</span>
<span>Start a game, step by step, with a video of each run.</span>
<small>page {number["guide.html"]}</small></a></div>
<h2 id="what-it-is-for">What it is for</h2>
<p>Smidja Studio is a free, open-source hobby project, and most of it was written with the help
of AI coding agents. It is made for you if you want to learn to make games but have no time to
spend on art: it gets you sprites, animations and sounds good enough to build the game and play
it. It also helps when you prototype, for a quick playable version of an idea before anyone
draws a thing.</p>
<p>It is not meant to replace artists, or the way games are usually made. Think of what it
makes as a stand-in: when your game grows past its prototype, its art deserves an artist.</p>
<h2 id="how-it-connects">How it connects</h2>
<p>Work moves from left to right: you make things, keep the good ones, and plan what the game
still needs. Each box is a page of this booklet.</p>
{map_body(number)}
<h2 id="install">Install</h2>
<p>Smidja Studio is a Windows app. Download <strong>SmidjaStudio-Setup</strong> from the
<a href="{GITHUB}/releases">releases page</a> and run it. It needs no admin rights and installs
for you alone; it brings its own Python, so there is nothing else to set up. The setup is not
signed yet, so Windows may stop it with <em>Windows protected your PC</em>: click
<strong>More info</strong>, then <strong>Run anyway</strong>. The window draws its page with
Microsoft Edge WebView2, which Windows 11 has and Windows 10 gets with its updates; if it is
missing, setup says so and opens its download page.</p>
<p>Start <strong>Smidja Studio</strong> from the Start menu. It opens on your games, and each game
opens in a window of its own. When you close the last game while something still runs, such as
a render, the app goes on in the tray by the clock; <strong>Quit</strong> in the tray's menu ends
it. An update is offered in the app and installs itself. Uninstalling keeps your settings, your
library and your game folders.</p>
<p>The app renders nothing by itself. It asks two programs that you run:
<strong>ComfyUI</strong>, which makes the pictures, clips and music, and a language model, which
writes and improves prompts: a local one such as Ollama or LM Studio, or a cloud provider such as
Anthropic, OpenAI or DeepSeek. Tell the app where both are in settings; the
<a href="guide.html#before-you-start">guide's first run</a> shows how.</p>
<p>On macOS and Linux, or to change the code, run it from its repository instead. You need
<a href="https://git-scm.com/">git</a>, <a href="https://docs.astral.sh/uv/">uv</a>, which brings
the right Python by itself, and <a href="https://nodejs.org/">Node.js</a> 18 or newer, which
builds the page the first time the app starts (that first start needs the internet). It then
opens in your browser rather than a window of its own:</p>
<pre class="terminal"><span class="p">&gt;</span> git clone {GITHUB}
<span class="p">&gt;</span> cd smidja-studio/apps/asset-workbench
<span class="p">&gt;</span> uv sync
<span class="p">&gt;</span> uv run asset-workbench       <span class="c"># add a game folder from the page</span></pre>
<p>To update it later, stop the app and run <code>git pull</code> and <code>uv sync</code> in the
same folder.</p>
<h2 id="tools">Tools</h2>
<p>Every step the app does to a clip or a folder of frames is also a small command-line tool.
You do not need them to use the app, but they are there when you would rather script a job,
and each one works without the others. They run from the same repository, cloned as under
<a href="#install">Install</a>. <a href="examples.html">Examples</a> shows each one run for
real, with what it printed.</p>
<div class="table-box"><table><tbody>{rows}</tbody></table></div>
"""


PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · Smidja Studio docs</title>
  <meta name="description" content="{about}">
  <meta property="og:title" content="{title} · Smidja Studio docs">
  <meta property="og:description" content="{about}">
  <meta name="theme-color" content="#2A2226">
  <link rel="icon" href="../assets/logo.svg" type="image/svg+xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="{fonts}">
  <link rel="stylesheet" href="../style.css">
  <link rel="stylesheet" href="docs.css">
</head>
<body>
<!-- Written by docs/guide/build.py; edit the markdown it is made from, then run it. -->

<header class="bar">
  <nav class="wrap" aria-label="Site">
    <a class="brand" href="../index.html"><img src="../assets/logo.svg" alt="">smidja studio</a>
    <span class="booklet-tag">instruction booklet</span>
    <div class="links">
{links}
    </div>
    <div class="spacer"></div>
    <a class="btn small primary" href="{github}">github ↗</a>
  </nav>
</header>

{content}

<footer class="foot">
  <div class="wrap">
    <span class="pixel">smidja studio · instruction booklet</span>
    <span>MIT · © 2026 ppincak</span>
    <div class="spacer"></div>
    <a href="../index.html">Home</a>
    <a href="{github}">GitHub</a>
    <a href="{github}/releases">Releases</a>
  </div>
</footer>

<script>
  // The contents stay open beside the page on a wide screen; on a phone they fold above it.
  const side = document.getElementById("side");
  if (side && window.matchMedia("(min-width: 900px)").matches) side.open = true;
</script>
</body>
</html>
"""


# A docs page: the side list beside the page. The guide is laid out by itself (Site.guide).
DOCS_CONTENT = """<div class="wrap docs">
  <details class="side" id="side">
    <summary>Contents</summary>
    <nav aria-label="Docs">
{nav}
    </nav>
  </details>
  <main class="doc" style="--pn: '{n}'">
{body}
{foot}
  </main>
</div>"""


def main() -> int:
    check = "--check" in sys.argv[1:]
    failed, _ = doctest.testmod()
    if failed:
        return 1
    files = Site().build()
    owned = [root / folder for root in (HTML, SITE) for folder in OWNED]
    held = [p for folder in owned if folder.is_dir() for p in folder.rglob("*") if p.is_file()]
    stale = sorted(p for p in held if p not in files)

    def same(path: Path, data: bytes) -> bool:
        """A text file checked out with CRLF (core.autocrlf) is still the same file."""
        if not path.is_file():
            return False
        held = path.read_bytes()
        return held == data or (path.suffix in TEXT and held.replace(b"\r\n", b"\n") == data)

    changed = sorted(p for p, data in files.items() if not same(p, data))
    for path in changed + stale:
        print(
            ("stale: " if check else "wrote: " if path in files else "removed: ")
            + path.relative_to(REPO).as_posix()
        )
    if check:
        return 1 if changed or stale else 0
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:  # bytes, so newlines stay "\n"
            f.write(files[path])
    for path in stale:
        path.unlink()
    for folder in owned:
        if folder.is_dir() and not any(folder.iterdir()):
            shutil.rmtree(folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())

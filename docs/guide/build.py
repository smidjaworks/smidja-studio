"""Write the user docs under site/docs/ from markdown.

    python site/build-docs.py           write site/docs/*.html and site/assets/docs/*
    python site/build-docs.py --check   write nothing; exit 1 when a page is stale

Stdlib only, run from anywhere. The pages are committed, since the site has no build step
when it is served. What each page is made from:

- index.html: written here (GROUPS, TOOLS, the map's MAP_IN and MAP_OUT).
- guide.html: site/docs-src/guide.md, in its own shape (see Site.guide): each `##` is a run
  with its video and numbered steps, each step's still beside it. guide-media.py makes them.
- app-<section>.html and tool-<tool>.html: site/docs-src/<page>.md, short pages written for
  a user. The section's spec (docs/spec/sections/) and the tool's README hold the rest; the
  page links to them. Every section in GROUPS and tool in TOOLS needs one.
- examples.html: every tools/<tool>/examples/README.md, their quoted output as committed,
  with the tracked pictures in FIGURES shown under each tool's heading.

A link to a markdown file that has a page goes to that page; any other link into the
repository goes to GitHub (blob/main for a file, tree/main for a folder). A picture is
copied into site/assets/docs/ only when git tracks it; an untracked one becomes its alt
text, so the site never points into an ignored folder.

The renderer below handles what these files use: headings, paragraphs, lists (nested),
fenced code, tables, block quotes, links, images, code spans, bold and italics.

>>> inline("**`grid`** is *the* default, see [x](https://a.b)", None)
'<strong><code>grid</code></strong> is <em>the</em> default, see <a href="https://a.b">x</a>'
>>> render(["- a", "  - b", "- c"], None)
'<ul>\\n<li>a\\n<ul>\\n<li>b</li>\\n</ul></li>\\n<li>c</li>\\n</ul>'
"""

from __future__ import annotations

import doctest
import html
import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TypedDict

SITE = Path(__file__).resolve().parent
REPO = SITE.parent
OUT = SITE / "docs"
SRC = SITE / "docs-src"
ASSETS = SITE / "assets" / "docs"
GITHUB = "https://github.com/ppincak/smidja-studio"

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
            ("build", "Compose", "a game's frame sets, step by step, and the bar above them"),
            ("pick", "Pick", "choose the frames worth keeping"),
            ("edit", "Edit", "paint, remove the background, resize, anchors"),
            ("pack", "Sheet", "a sprite sheet, its atlas and engine files"),
            ("animate", "Animate", "the sheet's named animations and their timing"),
            ("compose", "Scene", "the last step: layers riding one of the sheet's animations"),
        ],
    ),
    (
        "Kept",
        [
            ("assets", "Assets", "review renders, keep them, search what is kept; history"),
            ("framesets", "Frame sets", "every set of frames in a game: size, used by, remove"),
            ("prompts", "Prompts", "a batch written by an LLM, the prompt library, refine"),
        ],
    ),
    (
        "Plan",
        [
            ("catalog", "Catalog", "what the game needs, and exporting it to the game"),
            ("level", "Levels", "each area as a level, exported to Godot, Tiled or JSON"),
            ("story", "Story", "acts, quests and their steps, what each owes, and the map"),
            ("game", "Game", "a game's folder: pipelines, footage sources, tags, about"),
            ("disk", "Disk", "what a game takes on disk, and what can be cleared and remade"),
        ],
    ),
    (
        AROUND,
        [
            (
                "shell",
                "Shell",
                "the title bar, game tabs, places rail, steps, activity and settings",
            ),
            ("pickers", "Pickers", "the one way a picture is chosen, everywhere"),
            ("log", "Log", "what was changed, when, in the dock at the bottom"),
        ],
    ),
]

# Sections that live inside another in the app: compose's steps, and disk, a tab of game.
# The side list nests them under it, and the map shows only the section they live in.
NESTED = {
    "build": ("pick", "edit", "pack", "animate", "compose"),
    "game": ("disk",),
}
INSIDE = {child for children in NESTED.values() for child in children}

# The command-line tools in pipeline order: project folder, command, what it does.
TOOLS = [
    ("prompt-forge", "forge-prompts", "one prompt in, a batch of model-tuned variations out"),
    ("comfy-batch", "batch-comfy", "render a batch through ComfyUI, with a manifest of seeds"),
    ("contact-sheet", "contact-sheet", "one page of renders with their prompts and seeds"),
    ("frame-extractor", "extract-frames", "the frames of an mp4 as PNGs"),
    ("frame-picker", "pick-frames", "drop the near-duplicates"),
    (
        "background-remover",
        "remove-background",
        "key a flat background out; hard edges for pixel art",
    ),
    ("sprite-packer", "pack-sprites", "a folder of images into a sheet plus an atlas"),
    ("animation-builder", "build-animation", "gif, apng or animated webp"),
    ("palette-extractor", "extract-palette", "the colours of an image or a folder, as JSON"),
]

# Tracked pictures shown under each tool on the examples page: (repo path, caption).
FIGURES = {
    "frame-extractor": [("site/assets/stage-frame.png", "a frame of samples/fox-girl.mp4")],
    "background-remover": [
        ("site/assets/stage-frame.png", "in: a frame on white"),
        ("site/assets/stage-cutout.png", "out: example 4, --soft 40 --despill"),
        ("tools/background-remover/examples/pixel-art/fox-on-white.png", "in: pixel art on white"),
        ("site/assets/stage-pixel.png", "out: -m pixel, hard edges"),
    ],
    "contact-sheet": [("tools/contact-sheet/examples/result/exported.png", "result/exported.png")],
    "sprite-packer": [("tools/sprite-packer/examples/result/fox.png", "result/fox.png")],
    "animation-builder": [("tools/animation-builder/examples/result/fox.gif", "result/fox.gif")],
}

# The map on the index: where a person starts (what they hold, the section it goes into) and
# what comes out at the end.
MAP_IN = [("a prompt", "prompts"), ("a picture", "board"), ("a video clip", "pick")]
MAP_OUT = ["sprite sheets", "gifs", "Godot scenes"]

FONTS = (
    "https://fonts.googleapis.com/css2?family=Silkscreen:wght@400;700"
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
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
        elif m := FENCE.match(line):
            fence, lang, body = m[2], m[3], []
            i += 1
            while i < n and not lines[i].strip().startswith(fence):
                body.append(lines[i][min(indent(lines[i]), len(m[1])) :])
                i += 1
            i += 1
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{esc(chr(10).join(body))}</code></pre>")
        elif m := HEADING.match(line):
            out.append(heading(len(m[1]), m[2], ctx))
            i += 1
        elif RULE.match(line):
            out.append("<hr>")
            i += 1
        elif line.lstrip().startswith("|") and i + 1 < n and TABLE_SEP.match(lines[i + 1]):
            rows = [line, lines[i + 1]]
            i += 2
            while i < n and lines[i].lstrip().startswith("|"):
                rows.append(lines[i])
                i += 1
            out.append(table(rows, ctx))
        elif ITEM.match(line):
            html_list, i = list_block(lines, i, ctx)
            out.append(html_list)
        elif line.lstrip().startswith(">"):
            quote = []
            while i < n and lines[i].lstrip().startswith(">"):
                quote.append(re.sub(r"^\s*> ?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>\n{render(quote, ctx)}\n</blockquote>")
        else:
            para = [line.strip()]
            i += 1
            while i < n and lines[i].strip() and not starts_block(lines, i):
                para.append(lines[i].strip())
                i += 1
            text = inline(" ".join(para), ctx)
            out.append(text if tight else f"<p>{text}</p>")
    return "\n".join(out)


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


def list_block(lines: list[str], i: int, ctx: Ctx | None) -> tuple[str, int]:
    first = ITEM.match(lines[i])
    base, ordered = len(first[1]), first[2][0].isdigit()
    items: list[list[str]] = []
    n = len(lines)

    def same_kind(line: str) -> bool:
        m = ITEM.match(line)
        return bool(m and len(m[1]) == base and m[2][0].isdigit() == ordered)

    while i < n and same_kind(lines[i]):
        m = ITEM.match(lines[i])
        col = base + len(m[2]) + 1
        body = [m[3]]
        i += 1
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
    """A link as it was written to where it goes from site/docs/."""
    if ctx is None or re.match(r"^([a-z]+:|#)", href):
        return href
    target, _, anchor = href.partition("#")
    path = repo_path(target, ctx)
    page = ctx.site.pages.get(path)
    if page:
        if anchor and "#" not in page:
            return f"{page}#{anchor}"
        return page
    kind = "tree" if (REPO / path).is_dir() else "blob"
    return f"{GITHUB}/{kind}/main/{path}" + (f"#{anchor}" if anchor else "")


def image(alt: str, src: str, ctx: Ctx | None) -> str:
    if ctx is None or re.match(r"^[a-z]+:", src):
        return f'<img src="{esc(src, True)}" alt="{esc(alt, True)}">'
    path = repo_path(src, ctx)
    if path not in ctx.site.tracked:
        return esc(alt)
    return f'<img src="{ctx.site.asset(path)}" alt="{esc(alt, True)}">'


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
    poster: str
    steps: list[str]


# --- the pages -------------------------------------------------------------------------------


class Site:
    def __init__(self) -> None:
        listed = subprocess.run(
            ["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True
        ).stdout
        self.tracked = set(listed.decode("utf-8").split("\0")) - {""}
        self.pages: dict[str, str] = {"docs/spec/sections/README.md": "index.html"}
        for _, sections in GROUPS:
            for key, _, _ in sections:
                self.pages[f"docs/spec/sections/{key}.md"] = f"app-{key}.html"
        for page in SRC.glob("*.md"):
            self.pages[f"site/docs-src/{page.name}"] = f"{page.stem}.html"
        for tool, _, _ in TOOLS:
            self.pages[f"tools/{tool}/README.md"] = f"tool-{tool}.html"
            self.pages[f"tools/{tool}"] = f"tool-{tool}.html"
            self.pages[f"tools/{tool}/examples/README.md"] = f"examples.html#ex-{tool}"
            self.pages[f"tools/{tool}/examples"] = f"examples.html#ex-{tool}"
        self.copies: dict[str, str] = {}  # site/assets/docs/<name> -> repo path
        self.guide_summary = guide_summary(self.read("site/docs-src/guide.md"))

    def asset(self, path: str) -> str:
        """The src of a tracked picture: the site's own media as they are, others copied."""
        if path.startswith("site/"):
            return "../" + path[len("site/") :]
        name = path.removeprefix("tools/").replace("/", "-")
        self.copies[name] = path
        return f"../assets/docs/{name}"

    def read(self, path: str) -> str:
        return (REPO / path).read_text(encoding="utf-8")

    def nav(self, current: str, toc: list[tuple[int, str, str]]) -> str:
        def link(href: str, label: str, note: str = "") -> str:
            here = ' aria-current="page"' if href == current else ""
            small = f" <small>{esc(note)}</small>" if note else ""
            entry = f'<li><a href="{href}"{here}>{esc(label)}{small}</a>'
            if href == current and toc:
                inner = "".join(
                    f'<li class="lvl{level}"><a href="#{hid}">{re.sub(r"<[^>]+>", "", text)}</a></li>'
                    for level, hid, text in toc
                    if level in (2, 3) and not (current == "examples.html" and level == 3)
                )
                entry += f'<ul class="toc">{inner}</ul>' if inner else ""
            return entry + "</li>"

        guide = (
            '<a class="guide-link" href="guide.html"><span class="pixel">guide →</span>'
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
        content = DOCS_CONTENT.format(nav=self.nav(name, toc), body=body, foot=foot)
        return self.shell(title, content)

    def shell(self, title: str, content: str) -> str:
        """Every page's head, bar and foot around its content."""
        return PAGE.format(title=esc(title), fonts=esc(FONTS, True), github=GITHUB, content=content)

    def build(self) -> dict[Path, bytes]:
        files: dict[Path, bytes] = {}

        def put(name: str, text: str) -> None:
            files[OUT / name] = text.encode("utf-8")

        put("index.html", self.page("index.html", "Docs", index_body(), []))
        put("guide.html", self.guide())

        def written(name: str, title: str, note: str) -> None:
            src = f"site/docs-src/{name}.md"
            if not (REPO / src).is_file():
                raise SystemExit(
                    f"missing: {src} (every page is written there; see site/README.md)"
                )
            ctx = Ctx(src, self)
            body = render(self.read(src).splitlines(), ctx)
            body = body.replace("</h1>", f'</h1>\n<p class="note">{note}</p>', 1)
            put(f"{name}.html", self.page(f"{name}.html", title, body, ctx.toc, src))

        for _, sections in GROUPS:
            for key, label, _ in sections:
                spec = f"{GITHUB}/blob/main/docs/spec/sections/{key}.md"
                written(
                    f"app-{key}",
                    label,
                    f'Full detail: <a href="{spec}">the section spec</a>.',
                )
        for tool, command, _ in TOOLS:
            written(f"tool-{tool}", tool, f"Command: <code>{command}</code>")
        put("examples.html", self.examples())
        for name, path in sorted(self.copies.items()):
            files[ASSETS / name] = (REPO / path).read_bytes()
        return files

    def guide(self) -> str:
        """The guide: the runs listed by chapter beside the run shown, its video and steps.

        After the intro, `## chapter` opens a chapter and `### title` a run in it: a line
        `![what it shows, N seconds](<video>.mp4)` and steps written ``1. `m:ss` text``, the
        time the step starts in the video. Step n shows `<video>-<n>.jpg`. Anything else stops
        the build, so a slip shows."""
        src = "site/docs-src/guide.md"
        ctx = Ctx(src, self)
        lines = self.read(src).splitlines()
        heads = [i for i, line in enumerate(lines) if line.startswith("## ")]
        if not lines or not lines[0].startswith("# ") or not heads:
            raise SystemExit(f"{src}: a # title, an intro, then ## chapters of ### runs")
        title = render(lines[:1], ctx)
        intro = render(lines[1 : heads[0]], ctx)
        runs = self.guide_runs(lines, ctx, src)
        total = sum(run["seconds"] for run in runs)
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
                title,
                f'<p class="runs-meta">{len(runs)} runs · {round(total / 60)} min</p>',
                *rows,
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
        return self.shell("Guide", content)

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
                    f'<p><span class="step-t">{step[1]}:{step[2]}</span> {inline(step[3], ctx)}</p></li>'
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
        video = (
            '<div class="flow-video"><video controls muted playsinline preload="metadata" '
            f'poster="{run["poster"]}" src="{run["video"]}" '
            f'aria-label="{esc(run["alt"], True)}"></video></div>'
        )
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
        """A guide picture or video, which git must hold (the site serves only what it does)."""
        if path not in self.tracked:
            raise SystemExit(f"{src}: {path} is missing or not added to git (see guide-media.py)")
        return path

    def examples(self) -> str:
        parts = [
            '<h1 id="examples">Examples</h1>',
            '<p class="lede">Each tool run for real, with what it printed: the frame tools on '
            "frames of <code>samples/fox-girl.mp4</code>, prompt-forge and comfy-batch as dry runs "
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
STEP = re.compile(r"^\d+\.\s+`(\d+):(\d\d)`\s+(.*)$")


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


def map_body() -> str:
    """The places as a flow: what a person starts with, make, kept and plan, what comes out."""
    around = next(group for group in GROUPS if group[0] == AROUND)
    stages = [
        (title, [section for section in sections if section[0] not in INSIDE])
        for title, sections in GROUPS
        if title != AROUND
    ]

    def box(key: str, label: str, blurb: str) -> str:
        return (
            f'<a class="map-box" href="app-{key}.html">{esc(label)}<small>{esc(blurb)}</small></a>'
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


def index_body() -> str:
    groups = []
    for title, sections in GROUPS:
        cards = "".join(
            f'<a class="card open" href="app-{key}.html"><span class="pixel">{esc(label)}</span>'
            f"<span>{esc(blurb)}</span></a>"
            for key, label, blurb in sections
        )
        groups.append(f'<h2>{esc(title)}</h2>\n<div class="cards">{cards}</div>')
    rows = "".join(
        f'<tr><td class="cmd"><a href="tool-{tool}.html">{tool}</a></td>'
        f"<td><code>{command}</code></td><td>{esc(what)}</td></tr>"
        for tool, command, what in TOOLS
    )
    return f"""<h1 id="docs">Docs</h1>
<p class="lede">How to use Smidja Studio. The app is a local web page; each game is a folder you
add to it. Make pictures, clips and music, then build them into sprite sheets, animations and
levels.</p>
<div class="cards"><a class="card open" href="guide.html"><span class="pixel">guide</span>
<span>Start a game, step by step, with a video of each run.</span></a></div>
<h2>How it connects</h2>
<p>Click a box for its page.</p>
{map_body()}
<h2>Install</h2>
<p>Bring <a href="https://docs.astral.sh/uv/">uv</a>, <a href="https://nodejs.org/">Node.js</a> (the page is built on its first start), a running ComfyUI and an LLM that speaks the OpenAI API. Then set ComfyUI and the LLM up in settings, as the <a href="guide.html#before-you-start">guide's first run</a> shows.</p>
<pre class="terminal"><span class="p">&gt;</span> git clone {GITHUB}
<span class="p">&gt;</span> cd smidja-studio/apps/asset-workbench
<span class="p">&gt;</span> uv sync
<span class="p">&gt;</span> uv run asset-workbench       <span class="c"># add a game folder from the page</span></pre>
{chr(10).join(groups)}
<h2>Tools</h2>
<p>Nine command-line tools. Each works without the app, from a script or as a Python library.</p>
<div class="table-box"><table><tbody>{rows}</tbody></table></div>
<h2>Examples</h2>
<div class="cards"><a class="card open" href="examples.html"><span class="pixel">examples</span>
<span>Every tool run for real, with what it printed.</span></a></div>
"""


PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · Smidja Studio docs</title>
  <meta name="theme-color" content="#2A2226">
  <link rel="icon" href="../assets/logo.svg" type="image/svg+xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="{fonts}">
  <link rel="stylesheet" href="../style.css">
  <link rel="stylesheet" href="docs.css">
</head>
<body>
<!-- Written by site/build-docs.py; edit the markdown it is made from, then run it. -->

<header class="bar">
  <nav class="wrap" aria-label="Site">
    <a class="brand" href="../index.html"><img src="../assets/logo.svg" alt="">smidja studio</a>
    <div class="links">
      <a href="index.html">Docs</a>
      <a href="guide.html">Guide</a>
      <a href="examples.html">Examples</a>
    </div>
    <div class="spacer"></div>
    <a class="btn small primary" href="{github}">github ↗</a>
  </nav>
</header>

{content}

<footer class="foot">
  <div class="wrap">
    <span>Smidja Studio · MIT · © 2026 ppincak</span>
    <div class="spacer"></div>
    <a href="../index.html">Home</a>
    <a href="{github}">GitHub</a>
    <a href="{github}/blob/main/CHANGELOG.md">Changelog</a>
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
  <main class="doc">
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
    stale = sorted(
        p
        for p in [*OUT.glob("*.html"), *(ASSETS.glob("*") if ASSETS.is_dir() else [])]
        if p not in files
    )

    def same(path: Path, data: bytes) -> bool:
        """A page checked out with CRLF (core.autocrlf) is still the same page."""
        if not path.is_file():
            return False
        held = path.read_bytes()
        return held == data or (path.suffix == ".html" and held.replace(b"\r\n", b"\n") == data)

    changed = sorted(p for p, data in files.items() if not same(p, data))
    for path in changed + stale:
        print(
            ("stale: " if check else "wrote: " if path in files else "removed: ")
            + str(path.relative_to(REPO))
        )
    if check:
        return 1 if changed or stale else 0
    OUT.mkdir(exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for path in changed:
        with open(path, "wb") as f:  # bytes, so newlines stay "\n"
            f.write(files[path])
    for path in stale:
        path.unlink()
    if ASSETS.is_dir() and not any(ASSETS.iterdir()):
        shutil.rmtree(ASSETS)
    return 0


if __name__ == "__main__":
    sys.exit(main())

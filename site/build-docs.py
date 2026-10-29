"""Write the user docs under site/docs/ from markdown the repository already has.

    python site/build-docs.py           write site/docs/*.html and site/assets/docs/*
    python site/build-docs.py --check   write nothing; exit 1 when a page is stale

Stdlib only, run from anywhere. The pages are committed, since the site has no build step
when it is served. What each page is made from:

- index.html: written here (GROUPS, TOOLS).
- app-<section>.html: docs/spec/sections/<section>.md, the parts a user needs. A spec's
  `##` sections are kept unless their heading starts with one of DROP_SECTION (state,
  routes, code map, decisions...: the parts written for whoever changes the code); a `###`
  goes with its `##`, and the lead under the title (how the code is split) goes too.
  Inside a kept part, a parenthesis loses the code names in it (source files, routes,
  preference keys, component and function names; see `internal`) and goes when nothing
  else is left in it, and a table loses its DROP_COLUMNS (file, component...).
- tool-<tool>.html: tools/<tool>/README.md, without its DROP_TOOL sections.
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
>>> strip_internal("Saved (`pick.knobs`) and asked (`ReplaceAsk`: keep / replace).")
'Saved and asked (keep / replace).'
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

SITE = Path(__file__).resolve().parent
REPO = SITE.parent
OUT = SITE / "docs"
ASSETS = SITE / "assets" / "docs"
GITHUB = "https://github.com/ppincak/smidja-studio"

# The app's sections, in the order a person meets them; the words are for users.
GROUPS = [
    (
        "Around the app",
        [
            (
                "shell",
                "Shell",
                "the title bar, game tabs, places rail, steps, activity and settings",
            ),
            ("game", "Game", "a game's folder: disk, pipelines, footage sources, about"),
            ("disk", "Disk", "what a game takes on disk, and what can be cleared and remade"),
            ("framesets", "Frame sets", "every set of frames in a game: size, used by, remove"),
            ("pickers", "Pickers", "the one way a picture is chosen, everywhere"),
            ("log", "Log", "what was changed, when, in the dock at the bottom"),
        ],
    ),
    (
        "Make",
        [
            ("board", "Idea board", "pictures, notes, groups and links for a game"),
            ("prompts", "Prompts", "a batch written by an LLM, the prompt library, refine"),
            ("generate", "Generate", "pipelines and the render line: images, clips, music"),
            ("gallery", "Gallery", "keep, compare and group renders; the library; history"),
        ],
    ),
    (
        "Build",
        [
            ("build", "Build", "frame sets and the bar above every build step"),
            ("pick", "Pick", "choose the frames worth keeping"),
            ("edit", "Edit", "paint, remove the background, resize, anchors"),
            ("pack", "Sheet", "a sprite sheet, its atlas and engine files"),
            ("animate", "Animate", "the sheet's named animations and their timing"),
            ("compose", "Compose", "layers riding one of the sheet's animations"),
        ],
    ),
    (
        "Game",
        [
            ("catalog", "Catalog", "what the game needs, and exporting it to the game"),
            ("level", "Levels", "each area as a level, exported as a Godot scene"),
        ],
    ),
]

# The command-line tools in pipeline order: project folder, command, what it does.
TOOLS = [
    ("prompt-forge", "forge-prompts", "one prompt in, a batch of model-tuned variations out"),
    ("comfy-batch", "batch-comfy", "render a batch through ComfyUI, with a manifest of seeds"),
    ("contact-sheet", "contact-sheet", "one page of renders with their prompts and seeds"),
    ("frame-extractor", "extract-frames", "the frames of an mp4 as PNGs"),
    ("frame-picker", "pick-frames", "drop the near-duplicates"),
    ("background-remover", "remove-background", "key a flat background out"),
    ("sprite-packer", "pack-sprites", "a folder of images into a sheet plus an atlas"),
    ("animation-builder", "build-animation", "gif, apng or animated webp"),
]

DROP_SECTION = (
    "state",
    "routes",
    "code map",
    "events",
    "kinds",
    "decisions",
    "open",
    "adding ",
    "document",
    "what is recorded",
    "prune rules",
    "rules that are not obvious",
    "export",  # board.md's export is the file format, for code
)
DROP_TOOL = ("tests",)
DROP_COLUMNS = {"file", "files", "code", "component", "route", "routes"}  # of a spec's tables
RENAME = {"purpose": "What it is for", "what the person sees": "What you see"}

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
        self.drop_columns: set[str] = set()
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
    drop = ctx.drop_columns if ctx else set()
    keep = [k for k, name in enumerate(head) if name.lower() not in drop]

    def pick(values: list[str]) -> list[str]:
        return [values[k] for k in keep if k < len(values)]

    head, aligns = pick(head), pick(aligns)

    def row_html(tag: str, values: list[str]) -> str:
        tds = []
        for k, value in enumerate(values):
            align = aligns[k] if k < len(aligns) else ""
            style = f' style="text-align:{align}"' if align else ""
            tds.append(f"<{tag}{style}>{inline(value, ctx)}</{tag}>")
        return "<tr>" + "".join(tds) + "</tr>"

    body = "\n".join(row_html("td", pick(cells(r))) for r in rows[2:])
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


# --- what is kept of a spec ------------------------------------------------------------------

PREF = re.compile(r",?\s*\bprefs?\s+`[^`]+`(?:\s*(?:,|and)\s*`[^`]+`)*")
# A code span inside may hold its own parentheses (`frame()`).
PAREN = re.compile(r"(?:[ ]|\n[ \t]*)?\(((?:[^()`]|`[^`]*`)*)\)")
SPAN = re.compile(r"`([^`]+)`")
FILLER = {"via", "in", "by", "see", "and", "or", "from", "the", "on", "with"}
NOT_KEYS = {"png", "gif", "webp", "jpg", "json", "tres", "meta", "mp4", "md", "txt", "svg", "yaml"}


def internal(code: str) -> bool:
    """A code name a user does not need: a source file, route, pref key, component or function."""
    code = code.strip()
    return bool(
        re.search(r"\.(js|py|css|ts)$", code)
        or re.match(r"(GET|POST|PUT|PATCH|DELETE)\s", code)
        or code.startswith(("/", "@"))
        or (re.fullmatch(r"[A-Za-z_]+\.[a-z_]+", code) and code.rsplit(".", 1)[1] not in NOT_KEYS)
        or re.fullmatch(r"[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+", code)
        or re.fullmatch(r"[a-z]+(?:[A-Z][a-z0-9]*)+", code)
        or re.fullmatch(r"[\w.]+\(\)", code)
    )


def tidy(content: str) -> str:
    """What is left in a parenthesis once its code names are out."""
    parts = re.split(r"(\s*[,;]\s*)", content)
    words = [p for k, p in enumerate(parts) if k % 2 == 0]
    seps = [p.strip() for k, p in enumerate(parts) if k % 2 == 1]
    kept: list[str] = []
    for k, word in enumerate(words):
        word = re.sub(r"\s+", " ", word).strip(" :")
        while word.split() and word.split()[-1].lower() in FILLER:
            word = " ".join(word.split()[:-1])
        if word and word.lower() not in FILLER:
            if kept:
                kept.append(seps[k - 1] + " ")
            kept.append(word)
    return "".join(kept)


def strip_internal(text: str) -> str:
    """Code names out of parentheses; a parenthesis that held only those goes too."""

    def paren(m: re.Match) -> str:
        content = m[1]
        if not any(internal(s) for s in SPAN.findall(content)) and not PREF.search(content):
            return m[0]
        content = PREF.sub("", content)
        content = SPAN.sub(lambda s: "" if internal(s[1]) else s[0], content)
        left = tidy(content)
        return f" ({left})" if left else ""

    return PAREN.sub(paren, text)


def keep_sections(text: str, drop: tuple[str, ...], lead: bool = True) -> list[str]:
    """The markdown's lines, without the `##` sections whose heading starts with `drop` (and,
    with `lead` false, without what stands between the title and the first `##`)."""
    kept, skipping, fenced = [], False, False
    for line in text.splitlines():
        if line.startswith("# ") and not lead:
            kept.append(line)
            skipping = True
            continue
        if FENCE.match(line):
            fenced = not fenced
        if not fenced and (m := re.match(r"^##\s+(.*)", line)):
            title = re.sub(r"[`*]", "", m[1]).strip().lower()
            skipping = title.startswith(drop)
            if not skipping and title in RENAME:
                line = f"## {RENAME[title]}"
        if not skipping:
            kept.append(line)
    return kept


def without_code_names(lines: list[str]) -> list[str]:
    """strip_internal over every stretch of prose, never inside fenced code."""
    out, prose, fenced = [], [], False
    for line in [*lines, "```"]:
        if FENCE.match(line):
            if not fenced:
                out.extend(strip_internal("\n".join(prose)).split("\n") if prose else [])
                prose = []
            fenced = not fenced
            out.append(line)
        elif fenced:
            out.append(line)
        else:
            prose.append(line)
    return out[:-1]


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
        for tool, _, _ in TOOLS:
            self.pages[f"tools/{tool}/README.md"] = f"tool-{tool}.html"
            self.pages[f"tools/{tool}"] = f"tool-{tool}.html"
            self.pages[f"tools/{tool}/examples/README.md"] = f"examples.html#ex-{tool}"
            self.pages[f"tools/{tool}/examples"] = f"examples.html#ex-{tool}"
        self.copies: dict[str, str] = {}  # site/assets/docs/<name> -> repo path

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

        parts = ['<ul class="side-list">', link("index.html", "Overview"), "</ul>"]
        for title, sections in GROUPS:
            parts.append(f'<p class="side-head">{esc(title)}</p><ul class="side-list">')
            parts += [link(f"app-{key}.html", label) for key, label, _ in sections]
            parts.append("</ul>")
        parts.append('<p class="side-head">Tools</p><ul class="side-list">')
        parts += [link(f"tool-{tool}.html", tool) for tool, _, _ in TOOLS]
        parts.append("</ul>")
        parts.append('<p class="side-head">Runs</p><ul class="side-list">')
        parts.append(link("examples.html", "Examples", "on the fox clip"))
        parts.append("</ul>")
        return "\n".join(parts)

    def page(self, name: str, title: str, body: str, toc: list, source: str = "") -> str:
        foot = ""
        if source:
            foot = (
                f'<p class="source">Made from <a href="{GITHUB}/blob/main/{source}">'
                f"<code>{esc(source)}</code></a>.</p>"
            )
        return PAGE.format(
            title=esc(title),
            fonts=esc(FONTS, True),
            github=GITHUB,
            nav=self.nav(name, toc),
            body=body,
            foot=foot,
        )

    def build(self) -> dict[Path, bytes]:
        files: dict[Path, bytes] = {}

        def put(name: str, text: str) -> None:
            files[OUT / name] = text.encode("utf-8")

        put("index.html", self.page("index.html", "Docs", index_body(), []))
        for _, sections in GROUPS:
            for key, label, _ in sections:
                src = f"docs/spec/sections/{key}.md"
                ctx = Ctx(src, self)
                ctx.drop_columns = DROP_COLUMNS
                text = self.read(src)
                lines = without_code_names(keep_sections(text, DROP_SECTION, lead=False))
                spec = f"{GITHUB}/blob/main/{src}"
                note = (
                    f'<p class="note">This page is the user\'s part of the <a href="{spec}">section\'s '
                    "spec</a>; how it is built and why is left there.</p>"
                )
                body = render(lines, ctx)
                body = body.replace("</h1>", "</h1>\n" + note, 1)
                put(f"app-{key}.html", self.page(f"app-{key}.html", label, body, ctx.toc, src))
        for tool, command, _ in TOOLS:
            src = f"tools/{tool}/README.md"
            ctx = Ctx(src, self)
            body = render(keep_sections(self.read(src), DROP_TOOL), ctx)
            body = body.replace(
                "</h1>", f'</h1>\n<p class="note">Command: <code>{command}</code></p>', 1
            )
            put(f"tool-{tool}.html", self.page(f"tool-{tool}.html", tool, body, ctx.toc, src))
        put("examples.html", self.examples())
        for name, path in sorted(self.copies.items()):
            files[ASSETS / name] = (REPO / path).read_bytes()
        return files

    def examples(self) -> str:
        parts = [
            '<h1 id="examples">Examples</h1>',
            '<p class="lede">Every tool has an <code>examples/</code> folder with real runs on '
            "frames of <code>samples/fox-girl.mp4</code>. What each command printed is pasted as "
            "it came out, and rerun whenever a flag changes. To run them yourself, clone the "
            "repository and, in a tool's folder, <code>pwsh examples/run.ps1</code> or "
            "<code>bash examples/run.sh</code>.</p>",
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
<p class="lede">How to use Smidja Studio: each section of the app, each command-line tool, and
real runs on the sample clip. The app is one page on 127.0.0.1; a game is a folder you add from
it. The top half makes pictures, clips and music; the build half turns them into sheets,
animations and levels.</p>
<pre class="terminal"><span class="p">&gt;</span> git clone {GITHUB}
<span class="p">&gt;</span> cd smidja-studio/apps/asset-workbench
<span class="p">&gt;</span> uv sync
<span class="p">&gt;</span> uv run asset-workbench       <span class="c"># add a game folder from the page</span></pre>
{chr(10).join(groups)}
<h2>Tools</h2>
<p>Eight command-line tools, each usable without the app, from a script or as a Python library.</p>
<div class="table-box"><table><tbody>{rows}</tbody></table></div>
<h2>Examples</h2>
<div class="cards"><a class="card open" href="examples.html"><span class="pixel">examples</span>
<span>Every tool run on frames of the fox clip, with what it printed.</span></a></div>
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
      <a href="examples.html">Examples</a>
    </div>
    <div class="spacer"></div>
    <a class="btn small primary" href="{github}">github ↗</a>
  </nav>
</header>

<div class="wrap docs">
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
</div>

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
  if (window.matchMedia("(min-width: 900px)").matches) document.getElementById("side").open = true;
</script>
</body>
</html>
"""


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
